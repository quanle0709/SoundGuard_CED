package org.hearvis.mobile

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.SystemClock
import okhttp3.*
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class LiveClient(private val event:(JSONObject,Long)->Unit,private val status:(String,String)->Unit) {
    val http=OkHttpClient.Builder().pingInterval(5,TimeUnit.SECONDS).connectTimeout(10,TimeUnit.SECONDS).readTimeout(15,TimeUnit.SECONDS).build()
    @Volatile private var socket:WebSocket?=null
    @Volatile private var session=""
    private val recording=AtomicBoolean(false)
    private var thread:Thread?=null
    private var recorder:AudioRecord?=null
    private var helloAt=0L
    private var offset=0L
    private var pingAt=0L
    @Volatile private var generation=0
    fun current(id:String)=socket!=null && session==id
    fun connect(url:String,token:String) {
        stop();generation++;val epoch=generation
        require(url.startsWith("wss://") || (BuildConfig.DEBUG && url.startsWith("ws://"))) {"Endpoint phải dùng WSS (debug cho phép WS)"}
        status("server","Đang kết nối");helloAt=SystemClock.elapsedRealtime()
        socket=http.newWebSocket(Request.Builder().url(url.trimEnd('/')+"/live").header("Authorization","Bearer $token").build(),object:WebSocketListener(){
            override fun onOpen(ws:WebSocket,r:Response) {
                if(epoch!=generation){ws.cancel();return}
                ws.send(JSONObject().put("type","hello").put("version",1).put("profile_id","default")
                    .put("format",JSONObject().put("encoding","pcm_s16le").put("rate",16000).put("channels",1)).toString())
            }
            override fun onMessage(ws:WebSocket,text:String) {
                if(epoch!=generation)return
                try {
                    require(text.length<=16384)
                    val message=JSONObject(text)
                    if(message.getString("type")=="ready") {
                        session=message.getString("session_id")
                        // Conservative mapping: subtract entire handshake RTT. Never
                        // extend a server lease by subtracting unrelated monotonic clocks.
                        offset=helloAt-message.getLong("server_ms")
                        pingAt=SystemClock.elapsedRealtime()
                        ws.send(JSONObject().put("type","ping").put("session_id",session).toString())
                        status("server","Sẵn sàng");startMic(epoch)
                    } else if(message.optString("session_id",session)!=session)return
                    if(message.optString("type")=="pong")offset=pingAt-message.getLong("server_ms")
                    if(message.optString("type")=="error"){status("server","Lỗi: "+message.optString("code"));stop();return}
                    event(message,offset)
                }catch(_:Exception){status("server","Gói phản hồi hoặc mic không hợp lệ");stop()}
            }
            override fun onFailure(ws:WebSocket,t:Throwable,r:Response?) {if(epoch==generation){stop();status("server","Mất mạng/không xác thực; bấm Bắt đầu để thử lại")}}
            override fun onClosed(ws:WebSocket,code:Int,reason:String){if(epoch==generation){stop();status("server","Phiên đã đóng ($code)")}}
        })
    }
    @SuppressLint("MissingPermission") @Synchronized private fun startMic(epoch:Int) {
        if(epoch!=generation)return
        val size=AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
        require(size>0){"Thiết bị không hỗ trợ PCM16 mono 16 kHz"}
        val rec=AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,maxOf(size*2,4096))
        if(rec.state!=AudioRecord.STATE_INITIALIZED || rec.sampleRate!=16000){rec.release();error("Mic không cấp 16 kHz")}
        recorder=rec;recording.set(true)
        thread=Thread({
            var seq=0;var sample=0L;val data=ShortArray(512)
            try {
                rec.startRecording();status("mic","Đang thu 16 kHz; ra nền sẽ dừng")
                while(recording.get() && epoch==generation) {
                    val n=rec.read(data,0,data.size,AudioRecord.READ_BLOCKING)
                    if(n<=0)error("Mic bị ngắt/thu hồi quyền")
                    if(!recording.get() || epoch!=generation)break
                    val pcm=ByteArray(n*2)
                    for(i in 0 until n){pcm[i*2]=data[i].toByte();pcm[i*2+1]=(data[i].toInt() shr 8).toByte()}
                    val ws=socket?:break
                    if(ws.queueSize()>32000 || !ws.send(Wire.audio(session,seq++,sample,pcm).toByteString()))error("Mạng quá tải; cần phiên mới")
                    sample+=n
                }
            }catch(_:Exception){if(epoch==generation){status("mic","Mic/mạng bị ngắt; cần Bắt đầu lại");stop()}}
            finally {try{rec.stop()}catch(_:Exception){};rec.release();if(recorder===rec)recorder=null}
        },"HearVis-microphone").apply{start()}
    }
    @Synchronized fun stop() {
        generation++;recording.set(false)
        try{recorder?.stop()}catch(_:Exception){}
        val ws=socket;socket=null
        if(session.isNotEmpty())ws?.send(JSONObject().put("type","stop").put("session_id",session).toString())
        ws?.cancel();session="";status("mic","Đã dừng");status("server","Chưa có phiên live")
    }
    fun dismiss(alertId:Int){if(session.isNotEmpty())socket?.send(JSONObject().put("type","dismiss").put("session_id",session).put("alert_id",alertId).toString())}
    fun request(url:String,token:String,body:RequestBody?=null,callback:(JSONObject?)->Unit) {
        require(url.startsWith("https://") || (BuildConfig.DEBUG && url.startsWith("http://")))
        val builder=Request.Builder().url(url).header("Authorization","Bearer $token")
        if(body!=null)builder.put(body)
        http.newCall(builder.build()).enqueue(object:Callback{
            override fun onFailure(call:Call,e:java.io.IOException){callback(null)}
            override fun onResponse(call:Call,response:Response){response.use{callback(if(it.isSuccessful) try{JSONObject(it.body!!.string())}catch(_:Exception){null}else null)}}
        })
    }
}
