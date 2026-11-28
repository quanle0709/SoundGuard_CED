package org.hearvis.mobile

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.pm.PackageManager
import android.media.*
import android.os.Handler
import android.os.Looper
import android.widget.*
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.TimeUnit

class EnrollmentDialog(private val activity:Activity,client:LiveClient,private val base:String,private val token:String,private val beforeRecord:()->Unit) {
    private val http=client.http.newBuilder().readTimeout(120,TimeUnit.SECONDS).callTimeout(120,TimeUnit.SECONDS).build()
    private val handler=Handler(Looper.getMainLooper())
    private lateinit var status:TextView
    private lateinit var kind:Spinner
    private lateinit var name:EditText
    private lateinit var consent:CheckBox
    private var id:String?=null
    private var wav:ByteArray?=null
    @Volatile private var recording=false
    @Volatile private var recorder:AudioRecord?=null
    private var player:MediaPlayer?=null
    private var call:Call?=null
    private var closed=false
    fun show(){
        val box=LinearLayout(activity).apply{orientation=LinearLayout.VERTICAL;setPadding(20,12,20,12)}
        kind=Spinner(activity).apply{adapter=ArrayAdapter(activity,android.R.layout.simple_spinner_dropdown_item,listOf("sound","voice"))};box.addView(kind)
        name=EditText(activity).apply{hint="Tên âm thanh hoặc người nói"};box.addView(name)
        consent=CheckBox(activity).apply{text="Tôi có sự đồng ý để ghi và xử lý mẫu này trên server"};box.addView(consent)
        status=TextView(activity).apply{text="Âm: ít nhất 2 mẫu. Giọng: ít nhất 3 mẫu. Ghi 5 giây, nghe lại trước khi gửi. Test bằng lần ghi khác. Gate giữ nguyên; chưa chứng minh độ chính xác thực địa."};box.addView(status)
        fun button(label:String,action:()->Unit){box.addView(Button(activity).apply{text=label;setOnClickListener{try{action()}catch(_:Exception){status.text="Thao tác không thành công"}}})}
        button("Danh sách / chọn / kiểm tra worker"){request(null,null){r->
            val values=r.getJSONArray("profiles");status.text="Worker: ${r.optBoolean("available")} · "+r.optJSONObject("model")?.optString("status")
            AlertDialog.Builder(activity).setTitle("Chọn hồ sơ").setItems(Array(values.length()){i->values.getJSONObject(i).getString("display_name")+" · "+values.getJSONObject(i).optInt("sample_count")+" mẫu"}){_,i->val p=values.getJSONObject(i);id=p.getString("id");name.setText(p.getString("display_name"));status.text="Đã chọn $id · enabled=${p.optBoolean("enabled")}"}.show()
        }}
        button("Tạo hồ sơ mới"){if(!consent.isChecked){status.text="Cần xác nhận đồng ý trước khi tạo"}else request("create",JSONObject().put("display_name",name.text.toString()).put("consent_acknowledged",true).put("priority",3).toString().toByteArray()){r->id=r.getJSONObject("result").getString("id");status.text="Đã tạo; ghi các mẫu khác nhau"}}
        button("Ghi mẫu 5 giây"){record()}
        button("Dừng ghi"){stopRecording()}
        button("Nghe lại"){val bytes=wav?:return@button;val f=File(activity.cacheDir,"enrollment-preview.wav");f.writeBytes(bytes);player?.release();player=MediaPlayer().apply{setDataSource(f.path);prepare();start()}}
        button("Gửi mẫu đã nghe"){if(!consent.isChecked || id==null || wav==null){status.text="Chọn hồ sơ, đồng ý và ghi mẫu trước"}else request("sample",wav){r->status.text="Chất lượng: "+r.getJSONObject("result").optString("quality")+"; ghi tiếp mẫu khác hoặc Build"}}
        button("Build prototype"){if(id!=null)request("build",byteArrayOf()){r->status.text="Build đạt; snapshot revision "+r.getJSONObject("result").optInt("active_revision")+". Bật Familiar trong Ngữ cảnh và ưu tiên."}}
        button("Test / unknown bằng mẫu khác"){if(wav!=null && consent.isChecked)request("test",wav){r->val v=r.getJSONObject("result");status.text="${v.optString("label")} · ${v.optString("reason")} · score ${v.optDouble("score")}"}}
        button("Bật hồ sơ"){update(true)};button("Tắt hồ sơ"){update(false)}
        button("Xóa hồ sơ và audio"){if(id!=null)AlertDialog.Builder(activity).setMessage("Xóa hồ sơ đang chọn và các mẫu trên server?").setNegativeButton("Hủy",null).setPositiveButton("Xóa"){_,_->request("delete",byteArrayOf()){id=null;status.text="Đã xóa; live snapshot sẽ được gỡ"}}.show()}
        AlertDialog.Builder(activity).setTitle("Familiar Voices / Sounds").setView(ScrollView(activity).apply{addView(box)}).setNegativeButton("Đóng",null).create().apply{setOnDismissListener{close()};show()}
    }
    private fun update(enabled:Boolean){if(id!=null)request("update",JSONObject().put("enabled",enabled).toString().toByteArray()){status.text="Đã đổi trạng thái; chờ snapshot live"}}
    private fun request(op:String?,body:ByteArray?,done:(JSONObject)->Unit){
        if(call!=null){status.text="Đang xử lý yêu cầu trước";return}
        if(!base.startsWith("https://") && !(BuildConfig.DEBUG && base.startsWith("http://"))){status.text="Cần HTTPS";return}
        val url=base+"/enrollment/default/"+kind.selectedItem.toString()+(if(op==null)"" else "?op=$op"+(id?.let{"&id=$it"}?:""))
        val b=Request.Builder().url(url).header("Authorization","Bearer $token")
        if(op!=null)b.post((body?:byteArrayOf()).toRequestBody((if(op in listOf("sample","test"))"audio/wav" else "application/json").toMediaType()))
        status.text="Đang xử lý…";call=http.newCall(b.build())
        call!!.enqueue(object:Callback{
            override fun onFailure(c:Call,e:java.io.IOException){handler.post{call=null;if(!closed)status.text="Mạng/worker chưa sẵn sàng"}}
            override fun onResponse(c:Call,response:Response){response.use{val ok=it.isSuccessful;val text=it.body?.string();handler.post{call=null;if(!closed){try{val r=JSONObject(text?:"{}");if(ok)done(r)else status.text="Không thực hiện: "+r.optString("error")}catch(_:Exception){status.text="Phản hồi không hợp lệ"}}}}}
        })
    }
    @android.annotation.SuppressLint("MissingPermission") private fun record(){
        if(recording)return
        if(!consent.isChecked){status.text="Cần xác nhận đồng ý";return}
        if(activity.checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){activity.requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),1);return}
        beforeRecord()
        val n=AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
        val rec=AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,maxOf(4096,n*2))
        if(rec.state!=AudioRecord.STATE_INITIALIZED || rec.sampleRate!=16000){rec.release();status.text="Mic không hỗ trợ 16 kHz";return}
        recorder=rec;recording=true;wav=null;status.text="Đang ghi có chủ đích, tối đa 5 giây"
        Thread {
            val bytes=ByteArrayOutputStream();val chunk=ByteArray(1024)
            try {rec.startRecording();while(recording && bytes.size()<160000){val count=rec.read(chunk,0,minOf(chunk.size,160000-bytes.size()));if(count<=0)break;bytes.write(chunk,0,count)}}catch(_:Exception){}
            finally{try{rec.stop()}catch(_:Exception){};rec.release();recorder=null;recording=false}
            val pcm=bytes.toByteArray()
            val header=ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).put("RIFF".toByteArray()).putInt(36+pcm.size).put("WAVEfmt ".toByteArray()).putInt(16).putShort(1).putShort(1).putInt(16000).putInt(32000).putShort(2).putShort(16).put("data".toByteArray()).putInt(pcm.size).array()
            handler.post{if(!closed){wav=header+pcm;status.text="Đã ghi ${pcm.size/32000.0} giây. Nghe lại, rồi Gửi hoặc Test."}}
        }.start()
    }
    private fun stopRecording(){recording=false;try{recorder?.stop()}catch(_:Exception){}}
    fun close(){closed=true;stopRecording();player?.release();player=null;call?.cancel();wav=null;File(activity.cacheDir,"enrollment-preview.wav").delete()}
}
