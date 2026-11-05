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
