package com.blenjoy.pad.protocol

import com.blenjoy.pad.data.protocol.BlenJoyProtocol
import com.blenjoy.pad.domain.model.ControllerInputState
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.domain.model.HapticPattern
import com.blenjoy.pad.domain.transport.InboundPacket
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer
import java.nio.ByteOrder

class BlenJoyProtocolTest {

    @Test
    fun crc16_matchesStandardCcittFalseVector() {
        val vec = "123456789".toByteArray(Charsets.US_ASCII)
        val crc = BlenJoyProtocol.crc16Ccitt(vec)
        assertEquals(0x29B1, crc)
    }

    @Test
    fun encodeInputState_matchesNativeWireLayoutAndCrc() {
        val state = ControllerInputState(
            buttonsMask = DualSenseButton.CROSS.mask or DualSenseButton.R1.mask,
            lx = 0.5f,
            ly = -1.0f,
            rx = 0.0f,
            ry = 0.25f,
            l2 = 0.5f,
            r2 = 1.0f,
            touchX = 0.5f,
            touchY = -0.5f,
            touchActive = 1,
            gyroEnabled = true,
            gyroX = 2.5f,
            orientPitch = 30.5f,
            orientYaw = -90.25f,
            orientRoll = 12.0f,
            batteryPct = 88,
        )

        val frame = BlenJoyProtocol.encodeInputState(state, seq = 42, timestampMs = 987654L)

        // Header (8) + Payload (46) + CRC16 (2) = 56 bytes exact match with C DLL!
        assertEquals(56, frame.size)
        assertEquals(BlenJoyProtocol.MAGIC_0, frame[0])
        assertEquals(BlenJoyProtocol.MAGIC_1, frame[1])
        assertEquals(BlenJoyProtocol.VERSION, frame[2])
        assertEquals(BlenJoyProtocol.MSG_INPUT_STATE, frame[3])

        val bb = ByteBuffer.wrap(frame).order(ByteOrder.LITTLE_ENDIAN)
        bb.position(4)
        assertEquals(42, bb.short.toInt() and 0xFFFF)
        assertEquals(46, bb.short.toInt() and 0xFFFF)

        val buttons = bb.int
        assertEquals(DualSenseButton.CROSS.mask or DualSenseButton.R1.mask, buttons)
        assertTrue(bb.short in 16380..16386) // lx = 0.5
        assertEquals((-32767).toShort(), bb.short) // ly = -1.0

        // Check orientation centi-degrees at payload offset 34 (frame offset 42)
        bb.position(8 + 34)
        assertEquals(3050.toShort(), bb.short)
        assertEquals((-9025).toShort(), bb.short)
        assertEquals(1200.toShort(), bb.short)

        val expectedCrc = BlenJoyProtocol.crc16Ccitt(frame, 0, 54)
        val actualCrc = (frame[54].toInt() and 0xFF) or ((frame[55].toInt() and 0xFF) shl 8)
        assertEquals(expectedCrc, actualCrc)
    }

    @Test
    fun streamDecoder_parsesFragmentedHapticHudAndPongFrames() {
        val hapticPayload = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).apply {
            put(200.toByte())
            put(150.toByte())
            putShort(120)
            put(10.toByte())
            put(220.toByte())
            put(255.toByte())
            put(HapticPattern.DOUBLE_PULSE.code.toByte())
        }.array()
        val f1 = BlenJoyProtocol.encodeFrame(BlenJoyProtocol.MSG_HAPTIC, 1, hapticPayload)

        val hudJson = """{"object":"HeroCar","scene":"Main","recording":true,"led":[255,120,0],"hints":{"CROSS":"Boost"}}"""
        val f2 = BlenJoyProtocol.encodeFrame(BlenJoyProtocol.MSG_HUD_SYNC, 2, hudJson.toByteArray(Charsets.UTF_8))

        val pongPayload = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(123456).array()
        val f3 = BlenJoyProtocol.encodeFrame(BlenJoyProtocol.MSG_PONG, 3, pongPayload)

        val combined = ByteArray(2 + f1.size + f2.size + f3.size)
        combined[0] = 0x00 // leading noise byte to test resync
        combined[1] = 0xFF.toByte()
        System.arraycopy(f1, 0, combined, 2, f1.size)
        System.arraycopy(f2, 0, combined, 2 + f1.size, f2.size)
        System.arraycopy(f3, 0, combined, 2 + f1.size + f2.size, f3.size)

        val decoder = BlenJoyProtocol.StreamDecoder()
        val packets = mutableListOf<InboundPacket>()
        // Feed 7 bytes at a time to simulate Bluetooth RFCOMM fragmentation
        var idx = 0
        while (idx < combined.size) {
            val end = (idx + 7).coerceAtMost(combined.size)
            val slice = combined.copyOfRange(idx, end)
            packets.addAll(decoder.feed(slice, slice.size))
            idx = end
        }

        assertEquals(3, packets.size)
        val haptic = packets[0] as InboundPacket.Haptic
        assertEquals(200, haptic.command.leftMotor)
        assertEquals(120, haptic.command.durationMs)
        assertEquals(HapticPattern.DOUBLE_PULSE, haptic.command.pattern)

        val hud = packets[1] as InboundPacket.HudSync
        assertEquals("HeroCar", hud.hud.activeObjectName)
        assertTrue(hud.hud.recording)
        assertEquals("Boost", hud.hud.hints["CROSS"])

        val pong = packets[2] as InboundPacket.Pong
        assertEquals(123456L, pong.clientTimeMs)
    }
}
