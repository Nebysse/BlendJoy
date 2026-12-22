package com.blenjoy.pad.domain.transport

import com.blenjoy.pad.domain.model.BlenderHudState
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.HapticCommand
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Inbound events pushed by Blender through the native C DLL back to Android.
 */
sealed interface InboundPacket {
    data class Haptic(val command: HapticCommand) : InboundPacket
    data class HudSync(val hud: BlenderHudState) : InboundPacket
    data class Pong(val clientTimeMs: Long) : InboundPacket
}

/**
 * Transport abstraction implemented by Classic Bluetooth RFCOMM and optional TCP/Wi-Fi.
 */
interface ControllerTransport {
    val connectionState: StateFlow<ConnectionState>
    val inboundPackets: SharedFlow<InboundPacket>

    suspend fun connect(targetAddress: String, displayName: String, port: Int = 19555): Result<Unit>
    suspend fun sendFrame(frame: ByteArray): Boolean
    suspend fun disconnect()
}
