package org.hearvis.mobile

import android.annotation.SuppressLint
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.os.ParcelUuid
import android.os.SystemClock
import android.util.Log
import java.util.UUID

@SuppressLint("MissingPermission")
class BleHud(private val context: Context, private val status: (String)->Unit, private val ack: (Int,Long)->Unit) {
    companion object {
        val SERVICE: UUID = UUID.fromString("8f730001-9d3a-4d79-8bc4-6f1d4556a001")
        val WRITE: UUID = UUID.fromString("8f730002-9d3a-4d79-8bc4-6f1d4556a001")
        val STATUS: UUID = UUID.fromString("8f730003-9d3a-4d79-8bc4-6f1d4556a001")
        val CCC: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    }
    private val handler=Handler(Looper.getMainLooper())
    private val adapter=context.getSystemService(BluetoothManager::class.java)?.adapter
    private var gatt: BluetoothGatt?=null
    private var writer: BluetoothGattCharacteristic?=null
    private var scan: ScanCallback?=null
    private var mtu=23
    private var ready=false
    private var busy=false
    private var serial=0
    private var bytesQueued=0
    private var active: Record?=null
    private var chunks=ArrayDeque<ByteArray>()
    private val records=ArrayDeque<Record>()
    private val pendingAck=mutableMapOf<Int,Long>()
    // Debug transport only: never log HTTP headers, tokens or pairing passkeys.
    private fun trace(event:String) { if(BuildConfig.DEBUG) Log.d("HearVisBLE", "t=${SystemClock.elapsedRealtime()} $event") }
    private fun traceBytes(event:String, bytes:ByteArray) {
        if(BuildConfig.DEBUG) trace("$event len=${bytes.size} hex="+bytes.joinToString(""){"%02x".format(it.toInt() and 255)})
    }
    private data class Record(val id:Int,val sg:ByteArray,val deadline:Long,val partial:Boolean)
    private val watchdog=Runnable { if(busy || !ready) fail("Hết thời gian BLE; hãy kết nối lại") }
    fun scan(found:(BluetoothDevice)->Unit) {
        stopScan()
        if(adapter?.isEnabled != true) {status("Bluetooth đang tắt");return}
        val seen=mutableSetOf<String>()
        scan=object:ScanCallback(){
            override fun onScanResult(type:Int,result:ScanResult) { handler.post {if(seen.add(result.device.address))found(result.device)} }
            override fun onScanFailed(code:Int) {status("Scan lỗi $code")}
        }
        adapter.bluetoothLeScanner.startScan(listOf(ScanFilter.Builder().setServiceUuid(ParcelUuid(SERVICE)).build()),ScanSettings.Builder().build(),scan)
        status("Đang tìm kính trong 10 giây")
        handler.postDelayed({stopScan()},10000)
    }
    private fun stopScan(){ scan?.let { adapter?.bluetoothLeScanner?.stopScan(it) };scan=null }
    fun connect(device:BluetoothDevice) {
        disconnect();status("Đang nối ${device.address}; nhập PIN trên OLED nếu được hỏi")
        gatt=device.connectGatt(context,false,callback,BluetoothDevice.TRANSPORT_LE)
        handler.postDelayed(watchdog,30000)
    }
    fun disconnect() {
        stopScan();handler.removeCallbacks(watchdog)
        val old=gatt;gatt=null;old?.disconnect();old?.close()
        writer=null;ready=false;busy=false;records.clear();chunks.clear();active=null;bytesQueued=0;pendingAck.clear();serial=0;mtu=23
        status("Kính chưa kết nối; OLED tự hết hạn trạng thái")
    }
    private fun fail(message:String){disconnect();status(message)}
    fun send(sg:ByteArray,deadline:Long,partial:Boolean=false) {
        trace("send ready=$ready validSG=${Wire.validateSG(sg)} remaining=${deadline-SystemClock.elapsedRealtime()}")
        traceBytes("SG",sg)
        if(!ready || !Wire.validateSG(sg) || deadline<=SystemClock.elapsedRealtime())return
        if(partial && records.lastOrNull()?.partial==true)bytesQueued-=records.removeLast().sg.size
        if(bytesQueued+sg.size>8192 || records.size>=16){fail("BLE quá tải; cần nối lại");return}
        serial++;records.add(Record(serial,sg,deadline,partial));bytesQueued+=sg.size;pump()
    }
    private fun pump() {
        if(busy || !ready)return
        if(active==null) {
            while(records.isNotEmpty()) {
                val next=records.removeFirst();bytesQueued-=next.sg.size
                val ttl=(next.deadline-SystemClock.elapsedRealtime()).coerceAtMost(12000).toInt()
                if(ttl<=0)continue
                active=next;chunks=ArrayDeque(Wire.chunks(Wire.envelope(next.id,ttl,next.sg),mtu));pendingAck[next.id]=SystemClock.elapsedRealtime()
                traceBytes("HB id=${next.id} ttl=$ttl mtu=$mtu chunks=${chunks.size}",Wire.envelope(next.id,ttl,next.sg))
                val connection=gatt
                handler.postDelayed({if(connection===gatt && pendingAck.containsKey(next.id))fail("Không nhận ACK từ kính; cần nối lại")},3000)
                break
            }
        }
        val record=active?:return
        if(record.deadline<=SystemClock.elapsedRealtime()){fail("Gói BLE hết hạn khi truyền; kết nối lại");return}
        val data=chunks.removeFirstOrNull()
        if(data==null){active=null;pump();return}
        val w=writer?:return;val g=gatt?:return
        w.writeType=BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT;w.value=data
        traceBytes("write id=${record.id} uuid=${w.uuid} type=${w.writeType}",data)
        busy=true;handler.removeCallbacks(watchdog);handler.postDelayed(watchdog,3000)
        val accepted=g.writeCharacteristic(w);trace("write submitted=$accepted id=${record.id}")
        if(!accepted)fail("Không thể gửi BLE")
    }
    private val callback=object:BluetoothGattCallback(){
        override fun onConnectionStateChange(g:BluetoothGatt,s:Int,newState:Int){handler.post{
            if(g!==gatt)return@post
            if(s!=BluetoothGatt.GATT_SUCCESS || newState==BluetoothProfile.STATE_DISCONNECTED){fail("Mất kết nối kính ($s)");return@post}
            if(newState==BluetoothProfile.STATE_CONNECTED && !g.discoverServices())fail("Không đọc được dịch vụ BLE")
        }}
        override fun onServicesDiscovered(g:BluetoothGatt,s:Int){handler.post{
            if(g!==gatt)return@post
            val service=g.getService(SERVICE);writer=service?.getCharacteristic(WRITE)
            val notify=service?.getCharacteristic(STATUS);val descriptor=notify?.getDescriptor(CCC)
            trace("services status=$s write=${writer?.uuid} properties=${writer?.properties} notify=${notify?.uuid} properties=${notify?.properties} cccd=${descriptor?.uuid}")
            if(s!=0 || writer==null || descriptor==null || !g.setCharacteristicNotification(notify,true)){fail("Kính không hỗ trợ HearVis v1");return@post}
            descriptor.value=BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            if(!g.writeDescriptor(descriptor))fail("Không bật được ACK")
        }}
        override fun onDescriptorWrite(g:BluetoothGatt,d:BluetoothGattDescriptor,s:Int){handler.post{
            trace("CCCD status=$s uuid=${d.uuid} current=${g===gatt}")
            if(g!==gatt)return@post
            if(s!=0){fail("Không đăng ký được ACK");return@post}
            if(!g.requestMtu(185))becomeReady()
        }}
        override fun onMtuChanged(g:BluetoothGatt,value:Int,s:Int){handler.post{
            if(g===gatt){if(s==0)mtu=value.coerceAtLeast(23);becomeReady()}
        }}
        override fun onCharacteristicWrite(g:BluetoothGatt,c:BluetoothGattCharacteristic,s:Int){handler.post{
            trace("write callback status=$s uuid=${c.uuid} id=${active?.id} current=${g===gatt}")
            if(g!==gatt)return@post
            if(s!=0){fail("Ghi BLE thất bại ($s); ghép đôi rồi nối lại");return@post}
            busy=false;handler.removeCallbacks(watchdog);pump()
        }}
        override fun onCharacteristicChanged(g:BluetoothGatt,c:BluetoothGattCharacteristic){
            val value=c.value?.copyOf()?:return
            traceBytes("notify uuid=${c.uuid} current=${g===gatt}",value)
            handler.post {
                if(g!==gatt)return@post
                val text=String(value,Charsets.UTF_8)
                trace("notify pending=${pendingAck.keys}")
                if(text.startsWith("R:") || text.startsWith("A:"))text.substring(2).toIntOrNull()?.let { id -> pendingAck.remove(id)?.let {
                    if(text.startsWith("R:"))ack(id,SystemClock.elapsedRealtime()-it) else status("Đã nhận #$id; đang chờ màn hình ưu tiên cao hơn")
                } }
                else if(text.startsWith("ERROR"))fail("Kính báo lỗi; cần nối lại")
                if(pendingAck.size>32)fail("Thiếu ACK từ kính")
            }
        }
    }
    private fun becomeReady(){
        val connection=gatt?:return
        if(connection.device.bondState!=BluetoothDevice.BOND_BONDED){
            if(connection.device.bondState==BluetoothDevice.BOND_NONE && !connection.device.createBond()){fail("Không bắt đầu được pairing");return}
            status("Nhập PIN hiện trên OLED vào hộp thoại ghép đôi Android")
            val deadline=SystemClock.elapsedRealtime()+30000
            handler.removeCallbacks(watchdog)
            handler.post(object:Runnable{override fun run(){
                if(connection!==gatt)return
                if(connection.device.bondState==BluetoothDevice.BOND_BONDED){becomeReady();return}
                if(SystemClock.elapsedRealtime()>=deadline){fail("Pairing hết thời gian; khởi động kính và thử lại");return}
                handler.postDelayed(this,250)
            }})
            return
        }
        trace("ready bond=${connection.device.bondState} mtu=$mtu")
        ready=true;handler.removeCallbacks(watchdog);status("BLE đã bond, MTU $mtu; chờ gửi và ACK");pump()
    }
}
