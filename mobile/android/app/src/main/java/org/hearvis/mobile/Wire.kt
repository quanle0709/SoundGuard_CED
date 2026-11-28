package org.hearvis.mobile

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID

object Wire {
    fun audio(session: String, seq: Int, sample: Long, pcm: ByteArray): ByteArray {
        require(pcm.isNotEmpty() && pcm.size <= 8192 && pcm.size % 2 == 0)
        val id = UUID.fromString(session)
        val uuid = ByteBuffer.allocate(16).putLong(id.mostSignificantBits).putLong(id.leastSignificantBits).array()
        return ByteBuffer.allocate(31 + pcm.size).order(ByteOrder.LITTLE_ENDIAN)
            .put('H'.code.toByte()).put('V'.code.toByte()).put(1).put(uuid).putInt(seq).putLong(sample).put(pcm).array()
    }
    fun validateSG(frame: ByteArray): Boolean {
        if (frame.size < 8 || frame.size > 1032 || frame[0] != 83.toByte() || frame[1] != 71.toByte() || frame[2] != 1.toByte()) return false
        fun u(i: Int) = frame[i].toInt() and 255
        if (u(3).toChar() !in "SPCEAKT" || (u(4) * 256 + u(5) + 8) != frame.size) return false
        var crc = 0xffff
        for (i in 2 until frame.size - 2) {
            crc = crc xor (u(i) shl 8)
            repeat(8) { crc = if (crc and 0x8000 != 0) ((crc shl 1) xor 0x1021) and 65535 else (crc shl 1) and 65535 }
        }
        return crc == u(frame.size-2)*256+u(frame.size-1)
    }
    // Encapsulate the original SG bytes; SG is encoded only by Python.
    fun envelope(id: Int, ttl: Int, sg: ByteArray): ByteArray {
        require(id > 0 && ttl in 1..12000 && validateSG(sg))
        return ByteBuffer.allocate(11+sg.size).order(ByteOrder.LITTLE_ENDIAN)
            .put('H'.code.toByte()).put('B'.code.toByte()).put(1).putInt(id).putShort(ttl.toShort()).putShort(sg.size.toShort()).put(sg).array()
    }
    fun chunks(bytes: ByteArray, mtu: Int): List<ByteArray> {
        require(mtu >= 23)
        return bytes.toList().chunked(minOf(mtu-3,244)).map { it.toByteArray() }
    }
}
