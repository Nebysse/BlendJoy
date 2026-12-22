package com.blenjoy.pad.presentation.controller

import android.content.Context
import android.os.BatteryManager
import android.os.SystemClock
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.blenjoy.pad.data.bluetooth.BluetoothRfcommTransport
import com.blenjoy.pad.data.haptic.DualSenseHapticEngine
import com.blenjoy.pad.data.network.TcpSocketTransport
import com.blenjoy.pad.data.protocol.BlenJoyProtocol
import com.blenjoy.pad.data.sensor.MotionSensorSource
import com.blenjoy.pad.data.settings.SettingsRepository
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.domain.model.PairedBluetoothDevice
import com.blenjoy.pad.domain.model.TransportKind
import com.blenjoy.pad.domain.transport.ControllerTransport
import com.blenjoy.pad.domain.transport.InboundPacket
import com.blenjoy.pad.presentation.theme.AppStrings
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.merge
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.util.concurrent.atomic.AtomicInteger
import kotlin.math.hypot

class ControllerViewModel(
    private val context: Context,
    private val btTransport: BluetoothRfcommTransport,
    private val tcpTransport: TcpSocketTransport,
    private val motionSource: MotionSensorSource,
    private val hapticEngine: DualSenseHapticEngine,
    private val settingsRepo: SettingsRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        ControllerUiState(
            isBluetoothAvailable = btTransport.isBluetoothAvailable(),
            isBluetoothEnabled = btTransport.isBluetoothEnabled(),
        )
    )
    val uiState: StateFlow<ControllerUiState> = _uiState.asStateFlow()

    private val _effects = MutableSharedFlow<ControllerEffect>(extraBufferCapacity = 16)
    val effects: SharedFlow<ControllerEffect> = _effects.asSharedFlow()

    private val seqCounter = AtomicInteger(0)
    private var activeTransport: ControllerTransport = btTransport
    private var sendLoopJob: Job? = null
    private var pingLoopJob: Job? = null
    private var gyroJob: Job? = null

    private val dpadFullMask =
        DualSenseButton.DPAD_UP.mask or
            DualSenseButton.DPAD_DOWN.mask or
            DualSenseButton.DPAD_LEFT.mask or
            DualSenseButton.DPAD_RIGHT.mask

    init {
        observeSettings()
        observeTransports()
        observeInboundPackets()
        refreshBattery()
    }

    fun onIntent(intent: ControllerIntent) {
        when (intent) {
            is ControllerIntent.SetButton -> updateButton(intent.button, intent.pressed)
            is ControllerIntent.SetDpadMask -> updateDpad(intent.dpadMask)
            is ControllerIntent.SetLeftStick -> updateStick(isLeft = true, x = intent.x, y = intent.y)
            is ControllerIntent.SetRightStick -> updateStick(isLeft = false, x = intent.x, y = intent.y)
            is ControllerIntent.SetL2 -> updateTrigger(isLeft = true, value = intent.value)
            is ControllerIntent.SetR2 -> updateTrigger(isLeft = false, value = intent.value)
            is ControllerIntent.SetTouchpad -> updateTouchpad(intent.x, intent.y, intent.fingers)
            ControllerIntent.ToggleGyro -> toggleGyro()
            ControllerIntent.RecenterGyro -> recenterGyro()

            is ControllerIntent.SelectTransport -> _uiState.update { it.copy(selectedTransport = intent.kind) }
            is ControllerIntent.OnBluetoothPermissionChanged -> {
                _uiState.update { it.copy(hasBluetoothPermission = intent.granted) }
                if (intent.granted) refreshPairedDevices()
            }
            ControllerIntent.RefreshPairedDevices -> refreshPairedDevices()
            is ControllerIntent.ConnectBluetooth -> connectBluetooth(intent.device)
            is ControllerIntent.ConnectTcp -> connectTcp(intent.host, intent.port)
            ControllerIntent.Disconnect -> disconnectActive()

            is ControllerIntent.SetConnectionSheetVisible -> {
                if (intent.visible) refreshPairedDevices()
                _uiState.update { it.copy(showConnectionSheet = intent.visible) }
            }
            is ControllerIntent.SetSettingsSheetVisible -> {
                _uiState.update { it.copy(showSettingsSheet = intent.visible) }
            }
            is ControllerIntent.UpdateSettings -> {
                viewModelScope.launch { settingsRepo.update(intent.transform) }
            }
        }
    }

    private fun observeSettings() {
        viewModelScope.launch {
            settingsRepo.settings.collect { cfg ->
                _uiState.update { it.copy(settings = cfg) }
            }
        }
    }

    private fun observeTransports() {
        viewModelScope.launch {
            merge(btTransport.connectionState, tcpTransport.connectionState).collect { state ->
                // Ignore Disconnected emitted by the inactive transport
                val btState = btTransport.connectionState.value
                val tcpState = tcpTransport.connectionState.value
                val effective = when {
                    btState is ConnectionState.Connected -> btState
                    tcpState is ConnectionState.Connected -> tcpState
                    btState is ConnectionState.Connecting -> btState
                    tcpState is ConnectionState.Connecting -> tcpState
                    state is ConnectionState.Error -> state
                    else -> ConnectionState.Disconnected
                }

                _uiState.update { it.copy(connection = effective) }

                if (effective is ConnectionState.Connected) {
                    startStreamingLoops()
                } else if (effective is ConnectionState.Disconnected || effective is ConnectionState.Error) {
                    stopStreamingLoops()
                }
            }
        }
    }

    private fun observeInboundPackets() {
        viewModelScope.launch {
            merge(btTransport.inboundPackets, tcpTransport.inboundPackets).collect { pkt ->
                when (pkt) {
                    is InboundPacket.Haptic -> {
                        val cmd = pkt.command
                        if (_uiState.value.settings.remoteBlenderHaptics) {
                            hapticEngine.playBlenderHaptic(cmd)
                        }
                        _uiState.update {
                            it.copy(
                                lightbarColor = Color(cmd.ledR, cmd.ledG, cmd.ledB),
                                lastHapticFlashMs = SystemClock.elapsedRealtime(),
                            )
                        }
                    }
                    is InboundPacket.HudSync -> {
                        val hud = pkt.hud
                        _uiState.update {
                            it.copy(
                                hud = hud,
                                lightbarColor = Color(hud.ledR, hud.ledG, hud.ledB),
                            )
                        }
                    }
                    is InboundPacket.Pong -> {
                        val now = SystemClock.elapsedRealtime() and 0xFFFFFFFFL
                        val rtt = (now - pkt.clientTimeMs).toInt().coerceIn(0, 999)
                        if (activeTransport === btTransport) {
                            btTransport.updateRtt(rtt)
                        } else {
                            tcpTransport.updateRtt(rtt)
                        }
                    }
                }
            }
        }
    }

    private fun refreshPairedDevices() {
        val enabled = btTransport.isBluetoothEnabled()
        val list = if (_uiState.value.hasBluetoothPermission && enabled) {
            btTransport.listPairedDevices()
        } else {
            emptyList()
        }
        _uiState.update {
            it.copy(
                isBluetoothAvailable = btTransport.isBluetoothAvailable(),
                isBluetoothEnabled = enabled,
                pairedDevices = list,
            )
        }
    }

    private fun connectBluetooth(device: PairedBluetoothDevice) {
        viewModelScope.launch {
            tcpTransport.disconnect()
            activeTransport = btTransport
            settingsRepo.update { it.copy(lastBtAddress = device.address, lastBtName = device.name) }
            val result = btTransport.connect(device.address, device.name)
            val str = AppStrings.forCode(_uiState.value.settings.language)
            result.onSuccess {
                _uiState.update { it.copy(showConnectionSheet = false) }
                _effects.tryEmit(ControllerEffect.Toast(str.connectedBtToast(device.name)))
            }.onFailure { err ->
                _effects.tryEmit(ControllerEffect.Toast(err.message ?: "蓝牙连接失败"))
            }
        }
    }

    private fun connectTcp(host: String, port: Int) {
        viewModelScope.launch {
            btTransport.disconnect()
            activeTransport = tcpTransport
            settingsRepo.update { it.copy(lastTcpHost = host, lastTcpPort = port) }
            val result = tcpTransport.connect(host, "$host:$port", port)
            val str = AppStrings.forCode(_uiState.value.settings.language)
            result.onSuccess {
                _uiState.update { it.copy(showConnectionSheet = false) }
                _effects.tryEmit(ControllerEffect.Toast(str.connectedTcpToast(host, port)))
            }.onFailure { err ->
                _effects.tryEmit(ControllerEffect.Toast(err.message ?: "TCP 连接失败"))
            }
        }
    }

    private fun disconnectActive() {
        viewModelScope.launch {
            stopStreamingLoops()
            btTransport.disconnect()
            tcpTransport.disconnect()
        }
    }

    private fun startStreamingLoops() {
        if (sendLoopJob?.isActive == true) return
        sendLoopJob = viewModelScope.launch {
            while (isActive && _uiState.value.connection is ConnectionState.Connected) {
                val hz = _uiState.value.settings.sendRateHz.coerceIn(30, 120)
                val intervalMs = (1000L / hz).coerceAtLeast(8L)
                val frame = BlenJoyProtocol.encodeInputState(
                    state = _uiState.value.input,
                    seq = seqCounter.incrementAndGet(),
                    timestampMs = SystemClock.elapsedRealtime(),
                )
                if (activeTransport.sendFrame(frame)) {
                    _uiState.update { it.copy(packetsSent = it.packetsSent + 1L) }
                }
                delay(intervalMs)
            }
        }

        pingLoopJob?.cancel()
        pingLoopJob = viewModelScope.launch {
            while (isActive && _uiState.value.connection is ConnectionState.Connected) {
                refreshBattery()
                val ping = BlenJoyProtocol.encodePing(
                    clientTimeMs = SystemClock.elapsedRealtime(),
                    seq = seqCounter.incrementAndGet(),
                )
                activeTransport.sendFrame(ping)
                delay(1500L)
            }
        }
    }

    private fun stopStreamingLoops() {
        sendLoopJob?.cancel()
        sendLoopJob = null
        pingLoopJob?.cancel()
        pingLoopJob = null
    }

    private fun updateButton(button: DualSenseButton, pressed: Boolean) {
        val currentMask = _uiState.value.input.buttonsMask
        val nextMask = if (pressed) currentMask or button.mask else currentMask and button.mask.inv()
        if (nextMask == currentMask) return

        if (pressed && _uiState.value.settings.localTactileHaptics) {
            hapticEngine.playButtonClick(
                heavy = button == DualSenseButton.L3 || button == DualSenseButton.R3 || button == DualSenseButton.PS_HOME
            )
        }
        _uiState.update { it.copy(input = it.input.copy(buttonsMask = nextMask)) }
        pushImmediateIfConnected()
    }

    private fun updateDpad(dpadMask: Int) {
        val prev = _uiState.value.input.buttonsMask
        val next = (prev and dpadFullMask.inv()) or (dpadMask and dpadFullMask)
        if (next == prev) return
        if ((next and dpadFullMask) != 0 && (prev and dpadFullMask) != (next and dpadFullMask)) {
            if (_uiState.value.settings.localTactileHaptics) {
                hapticEngine.playButtonClick(heavy = false)
            }
        }
        _uiState.update { it.copy(input = it.input.copy(buttonsMask = next)) }
        pushImmediateIfConnected()
    }

    private fun updateStick(isLeft: Boolean, x: Float, y: Float) {
        val dz = _uiState.value.settings.stickDeadzone.coerceIn(0f, 0.4f)
        val mag = hypot(x.toDouble(), y.toDouble()).toFloat()
        val (outX, outY) = if (mag <= dz || mag < 1e-5f) {
            0f to 0f
        } else {
            val clamped = mag.coerceAtMost(1f)
            val scaled = (clamped - dz) / (1f - dz)
            val f = scaled / mag
            (x * f) to (y * f)
        }
        _uiState.update {
            val inp = it.input
            it.copy(
                input = if (isLeft) inp.copy(lx = outX, ly = outY) else inp.copy(rx = outX, ry = outY)
            )
        }
    }

    private fun updateTrigger(isLeft: Boolean, value: Float) {
        val v = value.coerceIn(0f, 1f)
        val clickBtn = if (isLeft) DualSenseButton.L2_CLICK else DualSenseButton.R2_CLICK
        val clicked = v >= 0.72f
        _uiState.update { state ->
            val prevMask = state.input.buttonsMask
            val nextMask = if (clicked) prevMask or clickBtn.mask else prevMask and clickBtn.mask.inv()
            if (clicked && (prevMask and clickBtn.mask) == 0 && state.settings.localTactileHaptics) {
                hapticEngine.playButtonClick(heavy = true)
            }
            state.copy(
                input = if (isLeft) {
                    state.input.copy(l2 = v, buttonsMask = nextMask)
                } else {
                    state.input.copy(r2 = v, buttonsMask = nextMask)
                }
            )
        }
    }

    private fun updateTouchpad(x: Float, y: Float, fingers: Int) {
        _uiState.update {
            it.copy(
                input = it.input.copy(
                    touchX = x.coerceIn(-1f, 1f),
                    touchY = y.coerceIn(-1f, 1f),
                    touchActive = fingers.coerceIn(0, 2),
                )
            )
        }
    }

    private fun toggleGyro() {
        val enable = !_uiState.value.input.gyroEnabled
        val str = AppStrings.forCode(_uiState.value.settings.language)
        if (enable) {
            if (!motionSource.hasGyroscope()) {
                _effects.tryEmit(ControllerEffect.Toast(str.gyroNoSensorToast))
                return
            }
            gyroJob?.cancel()
            _uiState.update { it.copy(input = it.input.copy(gyroEnabled = true)) }
            gyroJob = viewModelScope.launch {
                motionSource.observeMotion().collect { sample ->
                    val sens = _uiState.value.settings.gyroSensitivity
                    _uiState.update {
                        it.copy(
                            input = it.input.copy(
                                gyroX = sample.gyroX * sens,
                                gyroY = sample.gyroY * sens,
                                gyroZ = sample.gyroZ * sens,
                                accelX = sample.accelX,
                                accelY = sample.accelY,
                                accelZ = sample.accelZ,
                                orientPitch = (sample.orientPitch * sens).coerceIn(-180f, 180f),
                                orientYaw = (sample.orientYaw * sens).coerceIn(-180f, 180f),
                                orientRoll = (sample.orientRoll * sens).coerceIn(-180f, 180f),
                            )
                        )
                    }
                }
            }
        } else {
            gyroJob?.cancel()
            gyroJob = null
            _uiState.update {
                it.copy(
                    input = it.input.copy(
                        gyroEnabled = false,
                        gyroX = 0f,
                        gyroY = 0f,
                        gyroZ = 0f,
                        orientPitch = 0f,
                        orientYaw = 0f,
                        orientRoll = 0f,
                    )
                )
            }
        }
    }

    private fun recenterGyro() {
        motionSource.requestRecenter()
        if (_uiState.value.settings.localTactileHaptics) {
            hapticEngine.playButtonClick(heavy = false)
        }
        val str = AppStrings.forCode(_uiState.value.settings.language)
        _effects.tryEmit(ControllerEffect.Toast(str.gyroRecenteredToast))
    }

    private fun pushImmediateIfConnected() {
        if (_uiState.value.connection !is ConnectionState.Connected) return
        viewModelScope.launch {
            val frame = BlenJoyProtocol.encodeInputState(
                state = _uiState.value.input,
                seq = seqCounter.incrementAndGet(),
                timestampMs = SystemClock.elapsedRealtime(),
            )
            activeTransport.sendFrame(frame)
        }
    }

    private fun refreshBattery() {
        val bm = context.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager ?: return
        val pct = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        if (pct in 1..100) {
            _uiState.update { it.copy(input = it.input.copy(batteryPct = pct)) }
        }
    }

    override fun onCleared() {
        super.onCleared()
        stopStreamingLoops()
        gyroJob?.cancel()
    }
}
