package com.blenjoy.pad.presentation.controller

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import com.blenjoy.pad.domain.model.AppSettings
import com.blenjoy.pad.domain.model.BlenderHudState
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.ControllerInputState
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.domain.model.PairedBluetoothDevice
import com.blenjoy.pad.domain.model.TransportKind

@Immutable
data class ControllerUiState(
    val input: ControllerInputState = ControllerInputState(),
    val connection: ConnectionState = ConnectionState.Disconnected,
    val selectedTransport: TransportKind = TransportKind.BLUETOOTH_RFCOMM,
    val pairedDevices: List<PairedBluetoothDevice> = emptyList(),
    val isBluetoothAvailable: Boolean = true,
    val isBluetoothEnabled: Boolean = true,
    val hasBluetoothPermission: Boolean = false,
    val hud: BlenderHudState = BlenderHudState(),
    val lightbarColor: Color = Color(0xFF00B8FF),
    val settings: AppSettings = AppSettings(),
    val showConnectionSheet: Boolean = false,
    val showSettingsSheet: Boolean = false,
    val packetsSent: Long = 0L,
    val lastHapticFlashMs: Long = 0L,
)

sealed interface ControllerIntent {
    data class SetButton(val button: DualSenseButton, val pressed: Boolean) : ControllerIntent
    data class SetDpadMask(val dpadMask: Int) : ControllerIntent
    data class SetLeftStick(val x: Float, val y: Float) : ControllerIntent
    data class SetRightStick(val x: Float, val y: Float) : ControllerIntent
    data class SetL2(val value: Float) : ControllerIntent
    data class SetR2(val value: Float) : ControllerIntent
    data class SetTouchpad(val x: Float, val y: Float, val fingers: Int) : ControllerIntent
    data object ToggleGyro : ControllerIntent
    data object RecenterGyro : ControllerIntent

    data class SelectTransport(val kind: TransportKind) : ControllerIntent
    data class OnBluetoothPermissionChanged(val granted: Boolean) : ControllerIntent
    data object RefreshPairedDevices : ControllerIntent
    data class ConnectBluetooth(val device: PairedBluetoothDevice) : ControllerIntent
    data class ConnectTcp(val host: String, val port: Int) : ControllerIntent
    data object Disconnect : ControllerIntent

    data class SetConnectionSheetVisible(val visible: Boolean) : ControllerIntent
    data class SetSettingsSheetVisible(val visible: Boolean) : ControllerIntent
    data class UpdateSettings(val transform: (AppSettings) -> AppSettings) : ControllerIntent
}

sealed interface ControllerEffect {
    data class Toast(val message: String) : ControllerEffect
}
