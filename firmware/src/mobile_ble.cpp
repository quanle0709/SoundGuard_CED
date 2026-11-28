#ifdef HEARVIS_BLE
#include "mobile_ble.h"
#include <NimBLEDevice.h>
#include <esp_system.h>
#include <stdarg.h>

namespace {
constexpr char SERVICE[] = "8f730001-9d3a-4d79-8bc4-6f1d4556a001";
constexpr char WRITE_UUID[] = "8f730002-9d3a-4d79-8bc4-6f1d4556a001";
constexpr char STATUS_UUID[] = "8f730003-9d3a-4d79-8bc4-6f1d4556a001";
struct Chunk { uint16_t size; uint32_t arrived; uint8_t bytes[244]; };
QueueHandle_t chunks;
SoundGuardHUD* displayHud;
HUDProtocolParser* parser;
NimBLECharacteristic* status;
NimBLEServer* server;
volatile bool connected=false, authenticated=false, resetPending=false, overflow=false;
volatile uint32_t pairingCode=0;
uint16_t connectionHandle=0xffff;
uint32_t bootAt, fragmentAt=0, recordAt=0, lastId=0, expiryS=0, expiryC=0, expiryE=0;
uint8_t buffer[1043]; size_t used=0;
bool pairingShown=false;

// Bounded, non-blocking transport trace. No passkeys, tokens or HTTP data.
struct TraceLine { char text[128]; };
QueueHandle_t traceQueue;
uint32_t traceDropped=0;
void trace(const char* format, ...) {
  if(!traceQueue)return;
  TraceLine line;
  int offset=snprintf(line.text,sizeof(line.text),"HVBLE t=%lu ",millis());
  va_list args;va_start(args,format);
  vsnprintf(line.text+offset,sizeof(line.text)-offset,format,args);va_end(args);
  if(xQueueSend(traceQueue,&line,0)!=pdTRUE)__atomic_fetch_add(&traceDropped,1,__ATOMIC_RELAXED);
}
void traceBytes(const uint8_t* bytes,size_t length) {
  for(size_t offset=0;offset<length;offset+=16) {
    char hex[33];size_t count=length-offset<16?length-offset:16;
    for(size_t i=0;i<count;i++)snprintf(hex+i*2,3,"%02x",bytes[offset+i]);
    trace("RX offset=%u len=%u hex=%s",unsigned(offset),unsigned(length),hex);
  }
}
void drainTrace() {
  if(!traceQueue || !Serial)return;
  TraceLine line;
  for(int i=0;i<4 && xQueuePeek(traceQueue,&line,0)==pdTRUE;i++) {
    size_t n=strlen(line.text);
    if(Serial.availableForWrite()<int(n+1))return;
    xQueueReceive(traceQueue,&line,0);Serial.write((const uint8_t*)line.text,n);Serial.write('\n');
  }
  uint32_t dropped=__atomic_exchange_n(&traceDropped,0,__ATOMIC_RELAXED);
  if(dropped)trace("TRACE_DROPPED=%lu; missing logs are not proof of missing callbacks",dropped);
}

uint16_t u16(const uint8_t* p) { return p[0] | (uint16_t(p[1])<<8); }
uint32_t u32(const uint8_t* p) { return uint32_t(p[0]) | (uint32_t(p[1])<<8) | (uint32_t(p[2])<<16) | (uint32_t(p[3])<<24); }
uint16_t crc(const uint8_t* p,size_t n) {
  uint16_t value=0xffff;
  while(n--) { value ^= uint16_t(*p++)<<8; for(int i=0;i<8;i++) value=value&0x8000?(value<<1)^0x1021:value<<1; }
  return value;
}
void clearAll() {
  displayHud->setPairingPin(0);
  parser->resetInput(); used=0; lastId=0;
  expiryS=expiryC=expiryE=0;
  displayHud->setAlertState(""); displayHud->setSubtitle(""); displayHud->setEnvironmentalSound("");
}
class MemoryInput: public Stream {
 public:
  MemoryInput(uint8_t* p,size_t n):p_(p),n_(n){}
  int available() override {return n_;}
  int read() override {if(!n_)return -1;--n_;return *p_++;}
  int peek() override {return n_?*p_:-1;}
  void flush() override {}
  size_t write(uint8_t) override {return 0;}
 private:uint8_t* p_;size_t n_;
};
class Writes: public NimBLECharacteristicCallbacks {
 void onWrite(NimBLECharacteristic* c, ble_gap_conn_desc* desc) override {
   trace("onWrite len=%u authenticated=%u",unsigned(c->getValue().size()),authenticated);
   auto value=c->getValue(); Chunk chunk;
   traceBytes((const uint8_t*)value.data(),value.size());
   // Validate this write's live link security, including restored bonds. The
   // cached callback flag alone is not evidence of the current link's security.
   if(desc==nullptr || desc->conn_handle!=connectionHandle ||
      !desc->sec_state.encrypted || !desc->sec_state.authenticated) {
     trace("DROP write without authenticated encrypted current link");return;
   }
   if(!authenticated) {
     trace("security restored on authenticated write");
     authenticated=true;resetPending=true;
   }
   if(value.size()==0 || value.size()>sizeof(chunk.bytes)) {overflow=true;trace("DROP chunk_length=%u",unsigned(value.size()));return;}
   chunk.size=value.size();chunk.arrived=millis();memcpy(chunk.bytes,value.data(),chunk.size);
   if(xQueueSend(chunks,&chunk,0)!=pdTRUE){overflow=true;trace("DROP queue_full");}
   else trace("queued len=%u",chunk.size);
 }
};
class Connections: public NimBLEServerCallbacks {
 void onConnect(NimBLEServer*) override {trace("connect");connected=true;authenticated=false;xQueueReset(chunks);resetPending=true;}
 void onConnect(NimBLEServer*, ble_gap_conn_desc* desc) override {
   connectionHandle=desc->conn_handle;
   const bool known=NimBLEDevice::isBonded(NimBLEAddress(desc->peer_id_addr));
   if(!known && (NimBLEDevice::getNumBonds()>0 || millis()-bootAt>60000))server->disconnect(desc->conn_handle);
 }
 void onDisconnect(NimBLEServer*) override {trace("disconnect");connected=false;authenticated=false;pairingCode=0;xQueueReset(chunks);resetPending=true;NimBLEDevice::startAdvertising();}
 uint32_t onPassKeyRequest() override {
   // Physical possession: first enrollment only during boot window. MITM
   // passkey appears on OLED; no fixed/shared secret is embedded in APK.
   // User-requested four visible digits; still passed as a numeric BLE passkey.
   pairingCode=1000+(esp_random()%9000);return pairingCode;
 }
 void onAuthenticationComplete(ble_gap_conn_desc* desc) override {
   trace("security encrypted=%u authenticated=%u bonded=%u",desc->sec_state.encrypted,desc->sec_state.authenticated,desc->sec_state.bonded);
   if(!desc->sec_state.encrypted || !desc->sec_state.authenticated) {
     server->disconnect(desc->conn_handle);return;
   }
   authenticated=true;pairingCode=0;resetPending=true;
 }
};

class AckTrace: public NimBLECharacteristicCallbacks {
 void onSubscribe(NimBLECharacteristic*,ble_gap_conn_desc* desc,uint16_t value) override {
   trace("CCCD conn=%u value=%u",desc->conn_handle,value);
 }
 void onStatus(NimBLECharacteristic*,Status result,int code) override {
   trace("notify_tx result=%d code=%d",int(result),code);
 }
};

void applyRecord() {
  const uint32_t id=u32(buffer+3);const uint16_t ttl=u16(buffer+7),len=u16(buffer+9);
  uint8_t* frame=buffer+11;
  trace("record id=%lu ttl=%u len=%u age=%lu last=%lu",id,ttl,len,millis()-recordAt,lastId);
  if(len>=8)trace("SG version=%u type=%02x payload_len=%u crc_calc=%04x crc_wire=%04x",frame[2],frame[3],unsigned((uint16_t(frame[4])<<8)|frame[5]),crc(frame+2,len-4),unsigned((uint16_t(frame[len-2])<<8)|frame[len-1]));
  if(id<=lastId || ttl==0 || ttl>12000 || millis()-recordAt>=ttl || len<8 || len>1032 ||
     frame[0]!='S' || frame[1]!='G' || frame[2]!=1 ||
     ((uint16_t(frame[4])<<8)|frame[5])+8!=len ||
     !strchr("SPCEAKT",frame[3]) ||
     crc(frame+2,len-4)!=((uint16_t(frame[len-2])<<8)|frame[len-1])) {
    trace("REJECT seq=%u ttl=%u expired=%u length=%u magic=%u version=%u sglen=%u type=%u crc=%u",id<=lastId,ttl==0||ttl>12000,millis()-recordAt>=ttl,len<8||len>1032,frame[0]!='S'||frame[1]!='G',frame[2]!=1,((uint16_t(frame[4])<<8)|frame[5])+8!=len,!strchr("SPCEAKT",frame[3]),crc(frame+2,len-4)!=((uint16_t(frame[len-2])<<8)|frame[len-1]));return;
  }
  // All bytes assembled and CRC validated before the product parser sees any.
  const auto before=displayHud->benchmarkDisplayCommitCount();
  MemoryInput input(frame,len);parser->resetInput();parser->poll(input);
  trace("parser returned id=%lu display_commits=%lu->%lu",id,before,displayHud->benchmarkDisplayCommitCount());
  trace("HUD subtitle_bytes=%u",displayHud->state().subtitle.length());
  lastId=id;uint32_t deadline=recordAt+ttl;
  if(frame[3]=='S'||frame[3]=='P')expiryS=deadline;
  if(frame[3]=='C')expiryC=deadline;
  if(frame[3]=='A'||frame[3]=='E')expiryE=deadline;
  // Product setters synchronously return after display(); this is a software
  // render-completion proxy, not optical latency. <=20 bytes at MTU 23.
  String ack=String(displayHud->benchmarkDisplayCommitCount()>before?"R:":"A:")+String(id);
  status->setValue(reinterpret_cast<const uint8_t*>(ack.c_str()), ack.length());
  trace("ACK id=%lu value=%s subscribers=%u",id,ack.c_str(),unsigned(status->getSubscribedCount()));status->notify();
}
}

bool mobileOwnsDisplay(){return connected || pairingShown;}
void mobileBegin(SoundGuardHUD& hud,HUDProtocolParser& productParser){
 traceQueue=xQueueCreate(32,sizeof(TraceLine));Serial.setTxTimeoutMs(0);
 displayHud=&hud;parser=&productParser;bootAt=millis();chunks=xQueueCreate(16,sizeof(Chunk));
 pinMode(9,INPUT_PULLUP); // C3 DevKitM BOOT: hold 3 seconds while running to forget bond.
 NimBLEDevice::init("HearVis-C3");NimBLEDevice::setMTU(185);
 NimBLEDevice::setSecurityAuth(true,true,true);NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
 server=NimBLEDevice::createServer();server->setCallbacks(new Connections());
 auto service=server->createService(SERVICE);
 auto write=service->createCharacteristic(WRITE_UUID,NIMBLE_PROPERTY::WRITE|NIMBLE_PROPERTY::WRITE_ENC|NIMBLE_PROPERTY::WRITE_AUTHEN);
 write->setCallbacks(new Writes());
 status=service->createCharacteristic(STATUS_UUID,NIMBLE_PROPERTY::READ|NIMBLE_PROPERTY::NOTIFY);
 status->setCallbacks(new AckTrace());
 status->setValue("HV1 READY");service->start();
 auto advertising=NimBLEDevice::getAdvertising();advertising->addServiceUUID(SERVICE);advertising->start();
}
void mobilePoll(){
 drainTrace();
 static uint32_t pressedAt=0;static bool handled=false;
 if(digitalRead(9)==LOW){
   if(!pressedAt)pressedAt=millis();
   if(!handled && millis()-pressedAt>=3000){
     handled=true;NimBLEDevice::deleteAllBonds();bootAt=millis();
     if(connected)server->disconnect(connectionHandle);
     resetPending=true;
   }
 }else{pressedAt=0;handled=false;}
 if(resetPending){trace("reset state authenticated=%u",authenticated);resetPending=false;clearAll();pairingShown=false;}
 if(pairingCode && !pairingShown){displayHud->setPairingPin(pairingCode);pairingShown=true;}
 if(overflow){overflow=false;xQueueReset(chunks);clearAll();status->setValue("ERROR overflow");status->notify();}
 if(used && millis()-fragmentAt>1000){trace("DROP fragment_timeout used=%u",unsigned(used));used=0;parser->resetInput();}
 Chunk chunk;
 while(xQueueReceive(chunks,&chunk,0)==pdTRUE){
   if(!authenticated){trace("DROP dequeued unauthenticated");continue;}
   for(unsigned i=0;i<chunk.size;i++){
     if(used>=sizeof(buffer)){trace("DROP buffer_full");used=0;break;}
     if(used==0)recordAt=chunk.arrived;
     buffer[used++]=chunk.bytes[i];fragmentAt=millis();
     if((used==1&&buffer[0]!='H')||(used==2&&buffer[1]!='B')||(used==3&&buffer[2]!=1)){trace("DROP HB magic/version offset=%u byte=%02x",unsigned(used-1),buffer[used-1]);used=0;continue;}
     if(used>=11){const size_t len=u16(buffer+9);if(len<8||len>1032){trace("DROP HB length=%u",unsigned(len));used=0;continue;}
       if(used==11+len){applyRecord();used=0;}}
   }
 }
 const uint32_t now=millis();
 if(expiryE && int32_t(now-expiryE)>=0){expiryE=0;displayHud->setAlertState("");}
 if(expiryS && int32_t(now-expiryS)>=0){expiryS=0;displayHud->setSubtitle("");}
 if(expiryC && int32_t(now-expiryC)>=0){expiryC=0;displayHud->setEnvironmentalSound("");}
}
#endif
