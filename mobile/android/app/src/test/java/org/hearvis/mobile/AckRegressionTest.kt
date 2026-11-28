package org.hearvis.mobile

import org.junit.Assert.*
import org.junit.Test

class AckRegressionTest {
    @Test fun exactThreeByteAckCompletesPendingSequence() {
        val parser=AckCallbackFixture()
        parser.pendingAck[1]=900
        val bytes=byteArrayOf(0x52,0x3a,0x31)
        assertEquals(3,bytes.size)
        parser.receive(bytes)
        assertEquals(listOf(1),parser.rendered)
        assertTrue(parser.pendingAck.isEmpty())
    }
    @Test fun multiDigitAckAndAcceptedAckKeepFullSequence() {
        for(id in listOf(12,123456789,Int.MAX_VALUE)) {
            val parser=AckCallbackFixture()
            parser.pendingAck[id]=900
            parser.receive("R:$id".toByteArray(Charsets.UTF_8))
            assertEquals(listOf(id),parser.rendered)
            assertTrue(parser.pendingAck.isEmpty())
        }
        val parser=AckCallbackFixture()
        parser.pendingAck[42]=900
        parser.receive("A:42".toByteArray(Charsets.UTF_8))
        assertTrue(parser.pendingAck.isEmpty())
        assertTrue(parser.rendered.isEmpty())
        assertEquals(1,parser.states.size)
    }
    @Test fun capturedPointerBytesAndExtraNulDoNotCompleteAck() {
        for(bytes in listOf(byteArrayOf(0xf0.toByte(),0xed.toByte(),0xc9.toByte(),0x3f),
                            byteArrayOf(0x52,0x3a,0x31,0))) {
            val parser=AckCallbackFixture()
            parser.pendingAck[1]=900
            parser.receive(bytes)
            assertTrue(parser.rendered.isEmpty())
            assertTrue(parser.pendingAck.containsKey(1))
        }
    }
}
