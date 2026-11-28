plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "org.hearvis.mobile"
    compileSdk = 35
    defaultConfig { applicationId = "org.hearvis.mobile"; minSdk = 26; targetSdk = 35; versionCode = 1; versionName = "0.1-demo" }
    buildFeatures { buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    sourceSets.getByName("test").resources.srcDir("../../contracts")
}
dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}

// Compile the actual notification parsing block in a JVM fixture, without
// loading Android Bluetooth/Handler classes or changing production behavior.
val ackFixtureDir = layout.buildDirectory.dir("generated/ack-regression")
val generateAckFixture by tasks.registering {
    val source = file("src/main/java/org/hearvis/mobile/BleHud.kt")
    inputs.file(source)
    outputs.dir(ackFixtureDir)
    doLast {
        val text = source.readText().replace("\r\n", "\n")
        val start = text.indexOf("val text=String(value,Charsets.UTF_8)")
        val end = text.indexOf("if(pendingAck.size>32)", start)
        require(start >= 0 && end > start)
        val body = text.substring(start, end)
        val target = ackFixtureDir.get().file("org/hearvis/mobile/AckCallbackFixture.kt").asFile
        target.parentFile.mkdirs()
        target.writeText("""
            package org.hearvis.mobile
            class AckCallbackFixture {
                val pendingAck=mutableMapOf<Int,Long>()
                val rendered=mutableListOf<Int>()
                val states=mutableListOf<String>()
                var failed=false
                private object SystemClock { fun elapsedRealtime()=1000L }
                private fun trace(text:String) {}
                private fun ack(id:Int,ms:Long) { rendered.add(id) }
                private fun status(text:String) { states.add(text) }
                private fun fail(text:String) { failed=true }
                fun receive(value:ByteArray) {
                    $body
                }
            }
        """.trimIndent())
    }
}
android.sourceSets.getByName("test").java.srcDir(ackFixtureDir)
tasks.matching { it.name.contains("UnitTest") || it.name.contains("lint", ignoreCase=true) }.configureEach {
    dependsOn(generateAckFixture)
}
