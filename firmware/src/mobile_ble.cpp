#ifdef HEARVIS_BLE
#include "mobile_ble.h"
#include <NimBLEDevice.h>
#include <esp_system.h>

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

uint16_t u16(const uint8_t* p) { return p[0] | (uint16_t(p[1])<<8); }
uint32_t u32(const uint8_t* p) { return uint32_t(p[0]) | (uint32_t(p[1])<<8) | (uint32_t(p[2])<<16) | (uint32_t(p[3])<<24); }
uint16_t crc(const uint8_t* p,size_t n) {
  uint16_t value=0xffff;
  while(n--) { value ^= uint16_t(*p++)<<8; for(int i=0;i<8;i++) value=value&0x8000?(value<<1)^0x1021:value<<1; }
  return value;
}
void clearAll() {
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
 void onWrite(NimBLECharacteristic* c) override {
   if(!authenticated)return;
   auto value=c->getValue(); Chunk chunk;
   if(value.size()==0 || value.size()>sizeof(chunk.bytes)) {overflow=true;return;}
   chunk.size=value.size();chunk.arrived=millis();memcpy(chunk.bytes,value.data(),chunk.size);
   if(xQueueSend(chunks,&chunk,0)!=pdTRUE)overflow=true;
 }
};
class Connections: public NimBLEServerCallbacks {
 void onConnect(NimBLEServer*) override {connected=true;authenticated=false;xQueueReset(chunks);resetPending=true;}
 void onConnect(NimBLEServer*, ble_gap_conn_desc* desc) override {
   connectionHandle=desc->conn_handle;
   const bool known=NimBLEDevice::isBonded(NimBLEAddress(desc->peer_id_addr));
   if(!known && (NimBLEDevice::getNumBonds()>0 || millis()-bootAt>60000))server->disconnect(desc->conn_handle);
 }
 void onDisconnect(NimBLEServer*) override {connected=false;authenticated=false;pairingCode=0;xQueueReset(chunks);resetPending=true;NimBLEDevice::startAdvertising();}
 uint32_t onPassKeyRequest() override {
   // Physical possession: first enrollment only during boot window. MITM
   // passkey appears on OLED; no fixed/shared secret is embedded in APK.
   pairingCode=100000+(esp_random()%900000);return pairingCode;
 }
 void onAuthenticationComplete(ble_gap_conn_desc* desc) override {
   if(!desc->sec_state.encrypted || !desc->sec_state.authenticated) {
     server->disconnect(desc->conn_handle);return;
   }
   authenticated=true;pairingCode=0;resetPending=true;
 }
};

void applyRecord() {
  const uint32_t id=u32(buffer+3);const uint16_t ttl=u16(buffer+7),len=u16(buffer+9);
  uint8_t* frame=buffer+11;
  if(id<=lastId || ttl==0 || ttl>12000 || millis()-recordAt>=ttl || len<8 || len>1032 ||
     frame[0]!='S' || frame[1]!='G' || frame[2]!=1 ||
     ((uint16_t(frame[4])<<8)|frame[5])+8!=len ||
     !strchr("SPCEAKT",frame[3]) ||
     crc(frame+2,len-4)!=((uint16_t(frame[len-2])<<8)|frame[len-1])) return;
  // All bytes assembled and CRC validated before the product parser sees any.
  const auto before=displayHud->benchmarkDisplayCommitCount();
  MemoryInput input(frame,len);parser->resetInput();parser->poll(input);
  lastId=id;uint32_t deadline=recordAt+ttl;
  if(frame[3]=='S'||frame[3]=='P')expiryS=deadline;
  if(frame[3]=='C')expiryC=deadline;
  if(frame[3]=='A'||frame[3]=='E')expiryE=deadline;
  // Product setters synchronously return after display(); this is a software
  // render-completion proxy, not optical latency. <=20 bytes at MTU 23.
  String ack=String(displayHud->benchmarkDisplayCommitCount()>before?"R:":"A:")+String(id);status->setValue(ack.c_str());status->notify();
}
}

bool mobileOwnsDisplay(){return connected || pairingShown;}
void mobileBegin(SoundGuardHUD& hud,HUDProtocolParser& productParser){
 displayHud=&hud;parser=&productParser;bootAt=millis();chunks=xQueueCreate(16,sizeof(Chunk));
 pinMode(9,INPUT_PULLUP); // C3 DevKitM BOOT: hold 3 seconds while running to forget bond.
 NimBLEDevice::init("HearVis-C3");NimBLEDevice::setMTU(185);
 NimBLEDevice::setSecurityAuth(true,true,true);NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
 server=NimBLEDevice::createServer();server->setCallbacks(new Connections());
 auto service=server->createService(SERVICE);
 auto write=service->createCharacteristic(WRITE_UUID,NIMBLE_PROPERTY::WRITE|NIMBLE_PROPERTY::WRITE_ENC|NIMBLE_PROPERTY::WRITE_AUTHEN);
 write->setCallbacks(new Writes());
 status=service->createCharacteristic(STATUS_UUID,NIMBLE_PROPERTY::READ|NIMBLE_PROPERTY::NOTIFY);
 status->setValue("HV1 READY");service->start();
 auto advertising=NimBLEDevice::getAdvertising();advertising->addServiceUUID(SERVICE);advertising->start();
}
void mobilePoll(){
 static uint32_t pressedAt=0;static bool handled=false;
 if(digitalRead(9)==LOW){
   if(!pressedAt)pressedAt=millis();
   if(!handled && millis()-pressedAt>=3000){
     handled=true;NimBLEDevice::deleteAllBonds();bootAt=millis();
     if(connected)server->disconnect(connectionHandle);
     resetPending=true;
   }
 }else{pressedAt=0;handled=false;}
 if(resetPending){resetPending=false;clearAll();pairingShown=false;}
 if(pairingCode && !pairingShown){displayHud->setPartialSubtitle("PIN "+String(pairingCode));pairingShown=true;}
 if(overflow){overflow=false;xQueueReset(chunks);clearAll();status->setValue("ERROR overflow");status->notify();}
 if(used && millis()-fragmentAt>1000){used=0;parser->resetInput();}
 Chunk chunk;
 while(xQueueReceive(chunks,&chunk,0)==pdTRUE){
   if(!authenticated)continue;
   for(unsigned i=0;i<chunk.size;i++){
     if(used>=sizeof(buffer)){used=0;break;}
     if(used==0)recordAt=chunk.arrived;
     buffer[used++]=chunk.bytes[i];fragmentAt=millis();
     if((used==1&&buffer[0]!='H')||(used==2&&buffer[1]!='B')||(used==3&&buffer[2]!=1)){used=0;continue;}
     if(used>=11){const size_t len=u16(buffer+9);if(len<8||len>1032){used=0;continue;}
       if(used==11+len){applyRecord();used=0;}}
   }
 }
 const uint32_t now=millis();
 if(expiryE && int32_t(now-expiryE)>=0){expiryE=0;displayHud->setAlertState("");}
 if(expiryS && int32_t(now-expiryS)>=0){expiryS=0;displayHud->setSubtitle("");}
 if(expiryC && int32_t(now-expiryC)>=0){expiryC=0;displayHud->setEnvironmentalSound("");}
}
#endif
