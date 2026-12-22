package com.blenjoy.pad.data.protocol

import com.blenjoy.pad.domain.model.BlenderHudState
import com.blenjoy.pad.domain.model.ControllerInputState
import com.blenjoy.pad.domain.model.HapticCommand
import com.blenjoy.pad.domain.model.HapticPattern
import com.blenjoy.pad.domain.transport.InboundPacket
import kotlinx.serialization.json.Json
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID
import kotlin.math.roundToInt

/**
 * Byte-for-byte mirror of native/include/blenjoy_protocol.h.
 */
object BlenJoyProtocol {
    val SERVICE_UUID: UUID = UUID.fromString("8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21")

    const val MAGIC_0: Byte = 0x42 // 'B'
    const val MAGIC_1: Byte = 0x4A // 'J'
    const val VERSION: Byte = 0x01
    const val HEADER_SIZE: Int = 8
    const val CRC_SIZE: Int = 2
    const val MAX_PAYLOAD_SIZE: Int = 2048
    const val INPUT_PAYLOAD_SIZE: Int = 46

    const val MSG_INPUT_STATE: Byte = 0x01
    const val MSG_HELLO: Byte = 0x02
    const val MSG_PING: Byte = 0x03
    const val MSG_HAPTIC: Byte = 0x81.toByte()
    const val MSG_HUD_SYNC: Byte = 0x82.toByte()
    const val MSG_PONG: Byte = 0x83.toByte()

    private const val FLAG_GYRO_ACTIVE = 0x01

    private val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
    }

    /**
     * CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF).
     */
    fun crc16Ccitt(data: ByteArray, offset: Int = 0, length: Int = data.size - offset): Int {
        var crc = 0xFFFF
        for (i in offset until offset + length) {
            crc = crc xor ((data[i].toInt() and 0xFF) shl 8)
            repeat(8) {
                crc = if ((crc and 0x8000) != 0) {
                    ((crc shl 1) xor 0x1021) and 0xFFFF
                } else {
                    (crc shl 1) and 0xFFFF
                }
            }
        }
        return crc
    }

    fun encodeFrame(msgType: Byte, seq: Int, payload: ByteArray): ByteArray {
        val total = HEADER_SIZE + payload.size + CRC_SIZE
        val out = ByteArray(total)
        out[0] = MAGIC_0
        out[1] = MAGIC_1
        out[2] = VERSION
        out[3] = msgType
        out[4] = (seq and 0xFF).toByte()
        out[5] = ((seq ushr 8) and 0xFF).toByte()
        out[6] = (payload.size and 0xFF).toByte()
        out[7] = ((payload.size ushr 8) and 0xFF).toByte()
        if (payload.isNotEmpty()) {
            System.arraycopy(payload, 0, out, HEADER_SIZE, payload.size)
        }
        val crc = crc16Ccitt(out, 0, HEADER_SIZE + payload.size)
        out[HEADER_SIZE + payload.size] = (crc and 0xFF).toByte()
        out[HEADER_SIZE + payload.size + 1] = ((crc ushr 8) and 0xFF).toByte()
        return out
    }

    fun encodeInputState(state: ControllerInputState, seq: Int, timestampMs: Long): ByteArray {
        val buf = ByteBuffer.allocate(INPUT_PAYLOAD_SIZE).order(ByteOrder.LITTLE_ENDIAN)
        buf.putInt(state.buttonsMask)
        buf.putShort(floatToInt16(state.lx))
        buf.putShort(floatToInt16(state.ly))
        buf.putShort(floatToInt16(state.rx))
        buf.putShort(floatToInt16(state.ry))
        buf.putShort(floatToUint16(state.l2))
        buf.putShort(floatToUint16(state.r2))
        buf.putShort(floatToInt16(state.touchX))
        buf.putShort(floatToInt16(state.touchY))
        buf.put(state.touchActive.coerceIn(0, 2).toByte())
        buf.put((if (state.gyroEnabled) FLAG_GYRO_ACTIVE else 0).toByte())
        // Gyro normalized: +-5.0 rad/s -> +-32767
        buf.putShort(floatToInt16((state.gyroX / 5.0f).coerceIn(-1f, 1f)))
        buf.putShort(floatToInt16((state.gyroY / 5.0f).coerceIn(-1f, 1f)))
        buf.putShort(floatToInt16((state.gyroZ / 5.0f).coerceIn(-1f, 1f)))
        // Accel milli-g
        buf.putShort((state.accelX * 1000f).roundToInt().coerceIn(-32767, 32767).toShort())
        buf.putShort((state.accelY * 1000f).roundToInt().coerceIn(-32767, 32767).toShort())
        buf.putShort((state.accelZ * 1000f).roundToInt().coerceIn(-32767, 32767).toShort())
        // 3D Orientation centi-degrees (-18000..18000 -> -180.00..+180.00 deg)
        buf.putShort((state.orientPitch * 100f).roundToInt().coerceIn(-18000, 18000).toShort())
        buf.putShort((state.orientYaw * 100f).roundToInt().coerceIn(-18000, 18000).toShort())
        buf.putShort((state.orientRoll * 100f).roundToInt().coerceIn(-18000, 18000).toShort())
        buf.put(state.batteryPct.coerceIn(0, 100).toByte())
        buf.put(0.toByte())
        buf.putInt((timestampMs and 0xFFFFFFFFL).toInt())
        return encodeFrame(MSG_INPUT_STATE, seq, buf.array())
    }

    fun encodeHello(deviceName: String, seq: Int): ByteArray {
        val safeName = deviceName.replace("\"", "").take(48)
        val jsonStr = """{"device":"$safeName","app":"BlenJoyPad","protocol":1}"""
        return encodeFrame(MSG_HELLO, seq, jsonStr.toByteArray(Charsets.UTF_8))
    }

    fun encodePing(clientTimeMs: Long, seq: Int): ByteArray {
        val buf = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN)
        buf.putInt((clientTimeMs and 0xFFFFFFFFL).toInt())
        return encodeFrame(MSG_PING, seq, buf.array())
    }

    private fun floatToInt16(v: Float): Short =
        (v.coerceIn(-1f, 1f) * 32767f).roundToInt().coerceIn(-32767, 32767).toShort()

    private fun floatToUint16(v: Float): Short =
        (v.coerceIn(0f, 1f) * 65535f).roundToInt().coerceIn(0, 65535).toShort()

    /**
     * Stateful stream frame decoder handling arbitrary Bluetooth RFCOMM / TCP fragmentation.
     */
    class StreamDecoder {
        private val buffer = ByteArray(8192)
        private var length = 0

        fun feed(chunk: ByteArray, count: Int): List<InboundPacket> {
            if (count <= 0) return emptyList()
            if (length + count > buffer.size) {
                length = 0
            }
            val toCopy = count.coerceAtMost(buffer.size - length)
            System.arraycopy(chunk, 0, buffer, length, toCopy)
            length += toCopy

            val results = mutableListOf<InboundPacket>()
            var offset = 0
            while (length - offset >= HEADER_SIZE) {
                if (buffer[offset] != MAGIC_0 || buffer[offset + 1] != MAGIC_1) {
                    offset++
                    continue
                }
                val ver = buffer[offset + 2]
                val msgType = buffer[offset + 3]
                val payloadLen = (buffer[offset + 6].toInt() and 0xFF) or
                    ((buffer[offset + 7].toInt() and 0xFF) shl 8)

                if (ver != VERSION || payloadLen > MAX_PAYLOAD_SIZE) {
                    offset++
                    continue
                }

                val frameLen = HEADER_SIZE + payloadLen + CRC_SIZE
                if (length - offset < frameLen) {
                    break
                }

                val expectedCrc = crc16Ccitt(buffer, offset, HEADER_SIZE + payloadLen)
                val actualCrc = (buffer[offset + HEADER_SIZE + payloadLen].toInt() and 0xFF) or
                    ((buffer[offset + HEADER_SIZE + payloadLen + 1].toInt() and 0xFF) shl 8)

                if (expectedCrc != actualCrc) {
                    offset++
                    continue
                }

                parsePayload(msgType, buffer, offset + HEADER_SIZE, payloadLen)?.let {
                    results.add(it)
                }
                offset += frameLen
            }

            if (offset > 0) {
                val remaining = length - offset
                if (remaining > 0) {
                    System.arraycopy(buffer, offset, buffer, 0, remaining)
                }
                length = remaining
            }
            return results
        }

        private fun parsePayload(msgType: Byte, data: ByteArray, off: Int, len: Int): InboundPacket? {
            return when (msgType) {
                MSG_HAPTIC -> {
                    if (len < 8) return null
                    val bb = ByteBuffer.wrap(data, off, len).order(ByteOrder.LITTLE_ENDIAN)
                    val left = bb.get().toInt() and 0xFF
                    val right = bb.get().toInt() and 0xFF
                    val dur = bb.short.toInt() and 0xFFFF
                    val r = bb.get().toInt() and 0xFF
                    val g = bb.get().toInt() and 0xFF
                    val b = bb.get().toInt() and 0xFF
                    val pat = HapticPattern.fromCode(bb.get().toInt() and 0xFF)
                    InboundPacket.Haptic(HapticCommand(left, right, dur, r, g, b, pat))
                }
                MSG_HUD_SYNC -> {
                    val str = String(data, off, len, Charsets.UTF_8)
                    runCatching {
                        InboundPacket.HudSync(json.decodeFromString(BlenderHudState.serializer(), str))
                    }.getOrNull()
                }
                MSG_PONG -> {
                    if (len < 4) return null
                    val bb = ByteBuffer.wrap(data, off, 4).order(ByteOrder.LITTLE_ENDIAN)
                    val ts = bb.int.toLong() and 0xFFFFFFFFL
                    InboundPacket.Pong(ts)
                }
                else -> null
            }
        }
    }
}
