package com.blenjoy.pad.domain.model

import androidx.compose.runtime.Immutable
import kotlinx.serialization.Serializable

/**
 * Exact 19 PS5 DualSense button bit positions matching native/include/blenjoy_protocol.h.
 */
enum class DualSenseButton(val bit: Int, val protocolKey: String, val symbol: String) {
    CROSS(0, "CROSS", "×"),
    CIRCLE(1, "CIRCLE", "○"),
    SQUARE(2, "SQUARE", "□"),
    TRIANGLE(3, "TRIANGLE", "△"),
    DPAD_UP(4, "DPAD_UP", "▲"),
    DPAD_DOWN(5, "DPAD_DOWN", "▼"),
    DPAD_LEFT(6, "DPAD_LEFT", "◀"),
    DPAD_RIGHT(7, "DPAD_RIGHT", "▶"),
    L1(8, "L1", "L1"),
    R1(9, "R1", "R1"),
    L2_CLICK(10, "L2_CLICK", "L2"),
    R2_CLICK(11, "R2_CLICK", "R2"),
    L3(12, "L3", "L3"),
    R3(13, "R3", "R3"),
    CREATE(14, "CREATE", "CREATE"),
    OPTIONS(15, "OPTIONS", "OPTIONS"),
    PS_HOME(16, "PS_HOME", "PS"),
    TOUCHPAD_CLICK(17, "TOUCHPAD_CLICK", "TOUCH"),
    MUTE(18, "MUTE", "MUTE");

    val mask: Int get() = 1 shl bit
}

@Immutable
data class ControllerInputState(
    val buttonsMask: Int = 0,
    val lx: Float = 0f,
    val ly: Float = 0f,
    val rx: Float = 0f,
    val ry: Float = 0f,
    val l2: Float = 0f,
    val r2: Float = 0f,
    val touchX: Float = 0f,
    val touchY: Float = 0f,
    val touchActive: Int = 0,
    val gyroEnabled: Boolean = false,
    val gyroX: Float = 0f,
    val gyroY: Float = 0f,
    val gyroZ: Float = 0f,
    val accelX: Float = 0f,
    val accelY: Float = 0f,
    val accelZ: Float = 1f,
    val orientPitch: Float = 0f,
    val orientYaw: Float = 0f,
    val orientRoll: Float = 0f,
    val batteryPct: Int = 100,
) {
    fun isPressed(button: DualSenseButton): Boolean = (buttonsMask and button.mask) != 0
}

enum class TransportKind {
    BLUETOOTH_RFCOMM,
    TCP_WIFI,
}

@Immutable
data class PairedBluetoothDevice(
    val name: String,
    val address: String,
    val isComputerLikely: Boolean = false,
)

@Immutable
sealed interface ConnectionState {
    data object Disconnected : ConnectionState
    data class Connecting(val targetLabel: String, val kind: TransportKind) : ConnectionState
    data class Connected(
        val targetLabel: String,
        val address: String,
        val kind: TransportKind,
        val rttMs: Int = 0,
    ) : ConnectionState
    data class Error(val message: String) : ConnectionState
}

enum class HapticPattern(val code: Int) {
    STEADY(0),
    CLICK(1),
    DOUBLE_PULSE(2),
    RAMP_DOWN(3);

    companion object {
        fun fromCode(code: Int): HapticPattern =
            entries.firstOrNull { it.code == code } ?: STEADY
    }
}

@Immutable
data class HapticCommand(
    val leftMotor: Int,
    val rightMotor: Int,
    val durationMs: Int,
    val ledR: Int,
    val ledG: Int,
    val ledB: Int,
    val pattern: HapticPattern,
)

@Immutable
@Serializable
data class BlenderHudState(
    val `object`: String = "Not Connected",
    val scene: String = "",
    val recording: Boolean = false,
    val led: List<Int> = listOf(0, 184, 255),
    val hints: Map<String, String> = emptyMap(),
) {
    val activeObjectName: String get() = `object`
    val ledR: Int get() = led.getOrElse(0) { 0 }.coerceIn(0, 255)
    val ledG: Int get() = led.getOrElse(1) { 184 }.coerceIn(0, 255)
    val ledB: Int get() = led.getOrElse(2) { 255 }.coerceIn(0, 255)
}

@Immutable
data class AppSettings(
    val language: String = "zh",
    val sendRateHz: Int = 60,
    val stickDeadzone: Float = 0.06f,
    val gyroSensitivity: Float = 1.0f,
    val localTactileHaptics: Boolean = true,
    val remoteBlenderHaptics: Boolean = true,
    val lastBtAddress: String = "",
    val lastBtName: String = "",
    val lastTcpHost: String = "127.0.0.1",
    val lastTcpPort: Int = 19555,
)
