package org.hearvis.mobile

import org.junit.Assert.*
import org.junit.Test
import java.util.Properties
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import okhttp3.*
import okhttp3.mockwebserver.*
import okio.ByteString
import okio.ByteString.Companion.toByteString

class WireTest {
    private val fixtures=Properties().apply{load(WireTest::class.java.classLoader!!.getResourceAsStream("golden.properties"))}
    private fun hex(value:String)=value.chunked(2).map{it.toInt(16).toByte()}.toByteArray()
    @Test fun pythonAudioGoldenByteOrderAndPartialRead(){
        assertArrayEquals(hex(fixtures.getProperty("audio")),Wire.audio(fixtures.getProperty("session"),7,12345,hex("0080ff7f0000")))
    }
    @Test fun utf8LongerThanMtu23RemainsExact(){
        val sg=hex(fixtures.getProperty("sg"));assertTrue(Wire.validateSG(sg));assertTrue(sg.size>20)
        val envelope=Wire.envelope(17,8000,sg);assertArrayEquals(hex(fixtures.getProperty("ble")),envelope)
        for(mtu in listOf(23,64,185,517)){
            val chunks=Wire.chunks(envelope,mtu)
            assertTrue(chunks.all{it.size<=minOf(mtu-3,244)})
            assertArrayEquals(envelope,chunks.fold(byteArrayOf()){a,b->a+b})
        }
    }
    @Test fun crcAndTruncatedFrameRejected(){val sg=hex(fixtures.getProperty("sg"));assertFalse(Wire.validateSG(sg.dropLast(1).toByteArray()));sg[8]=(sg[8].toInt() xor 1).toByte();assertFalse(Wire.validateSG(sg))}
    @Test fun malformedPcmRejected(){assertThrows(IllegalArgumentException::class.java){Wire.audio(fixtures.getProperty("session"),0,0,byteArrayOf(1))}}
    @Test fun okhttpSendsExactBinaryAndHeader(){
        val server=MockWebServer();val done=CountDownLatch(1)
        val bytes=hex(fixtures.getProperty("audio"))
        server.enqueue(MockResponse().withWebSocketUpgrade(object:WebSocketListener(){override fun onMessage(ws:WebSocket,data:ByteString){if(data.toByteArray().contentEquals(bytes))done.countDown();ws.close(1000,"done")}}))
        server.start();val client=OkHttpClient()
        val socket=client.newWebSocket(Request.Builder().url(server.url("/live")).header("Authorization","Bearer unit-test-only").build(),object:WebSocketListener(){override fun onOpen(ws:WebSocket,response:Response){ws.send(bytes.toByteString())}})
        assertTrue(done.await(5,TimeUnit.SECONDS));assertEquals("Bearer unit-test-only",server.takeRequest().getHeader("Authorization"))
        socket.cancel();client.dispatcher.executorService.shutdown();client.connectionPool.evictAll();server.shutdown()
    }
}
