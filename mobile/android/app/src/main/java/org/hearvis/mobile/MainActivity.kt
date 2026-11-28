package org.hearvis.mobile

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothDevice
import android.content.pm.PackageManager
import android.os.*
import android.text.InputType
import android.util.Base64
import android.view.WindowManager
import android.widget.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

class MainActivity:Activity() {
    private lateinit var endpoint:EditText
    private lateinit var token:EditText
    private lateinit var output:TextView
    private lateinit var statuses:TextView
    private lateinit var client:LiveClient
    private lateinit var ble:BleHud
    private lateinit var store:TokenStore
    private lateinit var layout:LinearLayout
    private val handler=Handler(Looper.getMainLooper())
    private val states=linkedMapOf("mic" to "Đã dừng","server" to "Chưa kết nối","BLE" to "Chưa nối kính")
    private val visible=mutableMapOf<String,Pair<String,Long>>()
    private var lastId=0
    private var session=""
    private var alertId=0
    private var profile:JSONObject?=null
    private var enrollmentDialog:EnrollmentDialog?=null
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        layout=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(24,32,24,24)}
        setContentView(ScrollView(this).apply{addView(layout)})
        window.decorView.setOnApplyWindowInsetsListener { _,insets ->
            val pad=(16*resources.displayMetrics.density).toInt()
            layout.setPadding(pad,insets.systemWindowInsetTop+pad,pad,insets.systemWindowInsetBottom+pad);insets
        }
        layout.addView(TextView(this).apply{text="HearVis · Android demo";textSize=26f})
        layout.addView(TextView(this).apply{text="Thu mic khi ứng dụng đang hiển thị. Ra nền/khóa máy sẽ dừng. CED dùng cửa sổ 5 giây, voting 2/3."})
        store=TokenStore(this)
        endpoint=EditText(this).apply{hint="wss://hearvis.example.org";inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setText(getPreferences(MODE_PRIVATE).getString("endpoint",""))};layout.addView(endpoint)
        token=EditText(this).apply{hint="Token demo";inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD;setText(store.read())};layout.addView(token)
        statuses=TextView(this);layout.addView(statuses)
        output=TextView(this).apply{textSize=22f};layout.addView(output)
        client=LiveClient({event,offset->runOnUiThread{onEvent(event,offset)}},{kind,text->runOnUiThread{state(kind,text);if(kind=="server" && text!="Sẵn sàng" && text!="Đang kết nối"){visible.clear();render()}}})
        ble=BleHud(this,{state("BLE",it)},{id,ms->state("BLE","ACK phần mềm #$id: $ms ms; cần quan sát OLED")})
        button("Kiểm tra kết nối") { credentials();client.request(httpBase()+"/health",token.text.toString()){r->runOnUiThread{state("server",if(r==null)"Không truy cập được / token sai" else if(r.optBoolean("ready"))"Model sẵn sàng" else "Model đang nạp hoặc lỗi")}} }
        button("Chọn / nối kính") { if(permissions(false))chooseGlasses() }
        button("Ngắt kính / dùng USB") {ble.disconnect()}
        button("Thử câu tiếng Việt trên kính") {
            credentials();client.request(httpBase()+"/hud-test",token.text.toString()){r->runOnUiThread{
                if(r==null)state("server","Không lấy được câu thử") else {
                    val sg=Base64.decode(r.getString("hud"),Base64.NO_WRAP)
                    if(Wire.validateSG(sg))ble.send(sg,SystemClock.elapsedRealtime()+8000)
                }
            }}
        }
        button("Bắt đầu") {
            if(permissions(true)){credentials();visible.clear();lastId=0;session="";client.connect(endpoint.text.toString().trim(),token.text.toString())}
        }
        button("Dừng") {client.stop();ble.disconnect();visible.clear();render()}
        button("Xác nhận / tắt cảnh báo hiện tại") {client.dismiss(alertId)}
        button("Ngữ cảnh và ưu tiên") {loadProfile()}
        button("Cá nhân hóa") { enrollment() }
        render();state("mic","Đã dừng")
        handler.post(object:Runnable {override fun run(){render();handler.postDelayed(this,250)}})
    }
    private fun button(label:String,action:()->Unit){layout.addView(Button(this).apply{text=label;setOnClickListener{try{action()}catch(e:Exception){Toast.makeText(this@MainActivity,e.message?:"Thao tác thất bại",Toast.LENGTH_LONG).show()}}})}
    private fun state(kind:String,value:String){states[kind]=value;statuses.text=states.entries.joinToString("\n"){it.key+": "+it.value}}
    private fun credentials(){store.save(token.text.toString());getPreferences(MODE_PRIVATE).edit().putString("endpoint",endpoint.text.toString().trim()).apply()}
    private fun httpBase()=endpoint.text.toString().trim().trimEnd('/').replaceFirst("wss://","https://").replaceFirst("ws://","http://")
    private fun permissions(mic:Boolean):Boolean {
        val needed=if(mic)listOf(Manifest.permission.RECORD_AUDIO) else if(Build.VERSION.SDK_INT>=31)listOf(Manifest.permission.BLUETOOTH_SCAN,Manifest.permission.BLUETOOTH_CONNECT)else listOf(Manifest.permission.ACCESS_FINE_LOCATION)
        val missing=needed.filter{checkSelfPermission(it)!=PackageManager.PERMISSION_GRANTED}
        if(missing.isNotEmpty()){requestPermissions(missing.toTypedArray(),1);return false};return true
    }
    override fun onRequestPermissionsResult(request:Int,permissions:Array<out String>,results:IntArray){super.onRequestPermissionsResult(request,permissions,results);Toast.makeText(this,if(results.all{it==PackageManager.PERMISSION_GRANTED})"Đã cấp quyền; bấm thao tác lần nữa" else "Quyền bị từ chối; chưa bắt đầu",Toast.LENGTH_LONG).show()}
    private fun chooseGlasses(){
        val devices=mutableListOf<BluetoothDevice>();val names=ArrayAdapter<String>(this,android.R.layout.simple_list_item_1)
        val dialog=AlertDialog.Builder(this).setTitle("Chọn kính HearVis").setAdapter(names){_,i->ble.connect(devices[i])}.setNegativeButton("Hủy",null).create()
        dialog.show();ble.scan{devices.add(it);names.add((it.name?:"HearVis")+" · "+it.address)}
    }
    private fun onEvent(event:JSONObject,offset:Long){
        if(!client.current(event.optString("session_id",session)))return
        when(event.optString("type")) {
            "ready"->{session=event.getString("session_id");lastId=0;profile=event.getJSONObject("profile")}
            "profile_active","active"->state("profile","Đang dùng revision "+event.optInt("revision",event.optInt("profile_revision")))
            "enrollment_active"->state("enrollment","Snapshot đang dùng: "+event.optInt("revision"))
            "metrics"->{val optional=event.optJSONObject("optional");if(optional!=null)state("familiar","Âm: ${optional.optBoolean("sound_enabled")} / ${optional.optString("familiar_sound_model_status")} · Giọng: ${optional.optBoolean("voice_enabled")} / ${optional.optString("familiar_voice_model_status")}. Cần prototype và bật tính năng.")}
            "status"->if(event.optString("stt")=="temporarily_unavailable")state("STT","Phụ đề tạm gián đoạn; CED vẫn chạy")
            "hud"->{
                if(event.getString("session_id")!=session || event.getInt("id")<=lastId)return
                lastId=event.getInt("id")
                val deadline=event.getLong("expires_ms")+offset
                if(deadline<=SystemClock.elapsedRealtime())return
                val sg=Base64.decode(event.getString("hud"),Base64.NO_WRAP);if(!Wire.validateSG(sg))return
                val kind=event.getString("kind");val key=if(kind=="partial_subtitle")"subtitle" else kind
                if(kind!="clock")visible[key]=event.optString("text") to deadline
                if(kind=="alert_state")alertId=event.optInt("alert_id",lastId)
                ble.send(sg,deadline,kind=="partial_subtitle");render()
            }
        }
    }
    private fun render(){val now=SystemClock.elapsedRealtime();visible.entries.removeAll{it.value.second<=now};output.text=visible.values.map{it.first}.filter{it.isNotBlank() && it!="0|"}.joinToString("\n").ifEmpty{"Chờ âm thanh…"}}
    private fun loadProfile(){credentials();client.request(httpBase()+"/profiles/default",token.text.toString()){r->runOnUiThread{if(r==null)state("profile","Không đọc được profile")else{profile=r;editProfile(r)}}}}
    private fun editProfile(p:JSONObject){
        val box=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(24,16,24,16)}
        val context=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("neutral","indoor","outdoor"));setSelection(listOf("neutral","indoor","outdoor").indexOf(p.getString("context")))};box.addView(context)
        val changePriority=CheckBox(this).apply{text="Đổi ưu tiên cho âm được chọn"};box.addView(changePriority)
        val labels=p.getJSONObject("legacy").getJSONObject("priority_profile").keys().asSequence().toList().sorted()
        val label=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,labels);setSelection(labels.indexOf("dog_barking").coerceAtLeast(0))};box.addView(label)
        val scope=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("Ngữ cảnh đang chọn","Ưu tiên chung"))};box.addView(scope)
        box.addView(TextView(this).apply{text="Ưu tiên 1–5; giữ ngưỡng nhận dạng, voting và mức tối thiểu của âm critical."})
        val priority=EditText(this).apply{inputType=InputType.TYPE_CLASS_NUMBER;setText("3")};box.addView(priority)
        val sounds=CheckBox(this).apply{text="Bật Familiar Sounds";isChecked=p.optBoolean("familiar_sounds")};box.addView(sounds)
        val voices=CheckBox(this).apply{text="Bật Familiar Voices";isChecked=p.optBoolean("familiar_voices")};box.addView(voices)
        AlertDialog.Builder(this).setTitle("Apply profile · revision ${p.getInt("revision")}").setView(box).setNegativeButton("Hủy",null).setPositiveButton("Apply"){_,_->
            val level=priority.text.toString().toIntOrNull()
            if(level !in 1..5){state("profile","Ưu tiên phải từ 1 đến 5");return@setPositiveButton}
            val selected=context.selectedItem.toString();p.put("context",selected)
            p.put("familiar_sounds",sounds.isChecked);p.put("familiar_voices",voices.isChecked)
            if(changePriority.isChecked){
                val sound=label.selectedItem.toString()
                if(scope.selectedItemPosition==0){val overrides=p.getJSONObject("context_priorities");val values=overrides.optJSONObject(selected)?:JSONObject();values.put(sound,level);overrides.put(selected,values)}
                else p.getJSONObject("legacy").getJSONObject("priority_profile").put(sound,level)
            }
            client.request(httpBase()+"/profiles/default",token.text.toString(),p.toString().toRequestBody("application/json".toMediaType())){r->runOnUiThread{if(r==null)state("profile_saved","Apply thất bại/xung đột; nạp lại profile")else {profile=r.getJSONObject("profile");state("profile_saved","Đã lưu revision ${profile!!.getInt("revision")}; xem revision đang dùng ở dòng profile")}}}
        }.show()
    }
    private fun enrollment(){
        credentials();enrollmentDialog=EnrollmentDialog(this,client,httpBase(),token.text.toString()){client.stop()}.also{it.show()}
    }
    override fun onStop(){super.onStop();if(::client.isInitialized)client.stop();enrollmentDialog?.close();visible.clear()}
    override fun onDestroy(){handler.removeCallbacksAndMessages(null);if(::ble.isInitialized)ble.disconnect();super.onDestroy()}
}
