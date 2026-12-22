package com.blenjoy.pad.data.bluetooth

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothClass
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Context
import android.os.Build
import com.blenjoy.pad.data.protocol.BlenJoyProtocol
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.PairedBluetoothDevice
import com.blenjoy.pad.domain.model.TransportKind
import com.blenjoy.pad.domain.transport.ControllerTransport
import com.blenjoy.pad.domain.transport.InboundPacket
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.IOException
import java.io.OutputStream

/**
 * Classic Bluetooth RFCOMM transport connecting directly to BlenJoy's Windows C DLL
 * SDP service (UUID: 8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21).
 */
class BluetoothRfcommTransport(
    private val context: Context,
) : ControllerTransport {

    private val bluetoothAdapter: BluetoothAdapter?
        get() = context.getSystemService(BluetoothManager::class.java)?.adapter

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val writeMutex = Mutex()

    private var socket: BluetoothSocket? = null
    private var outputStream: OutputStream? = null
    private var readerJob: Job? = null

    private val _connectionState = MutableStateFlow<ConnectionState>(ConnectionState.Disconnected)
    override val connectionState: StateFlow<ConnectionState> = _connectionState.asStateFlow()

    private val _inboundPackets = MutableSharedFlow<InboundPacket>(extraBufferCapacity = 64)
    override val inboundPackets: SharedFlow<InboundPacket> = _inboundPackets.asSharedFlow()

    fun isBluetoothAvailable(): Boolean = bluetoothAdapter != null

    fun isBluetoothEnabled(): Boolean = bluetoothAdapter?.isEnabled == true

    @SuppressLint("MissingPermission")
    fun listPairedDevices(): List<PairedBluetoothDevice> {
        val adapter = bluetoothAdapter ?: return emptyList()
        return runCatching {
            adapter.bondedDevices.orEmpty().map { dev ->
                val major = dev.bluetoothClass?.majorDeviceClass
                val isComputer = major == BluetoothClass.Device.Major.COMPUTER
                PairedBluetoothDevice(
                    name = dev.name?.takeIf { it.isNotBlank() } ?: "Unknown Device",
                    address = dev.address,
                    isComputerLikely = isComputer,
                )
            }.sortedWith(
                compareByDescending<PairedBluetoothDevice> { it.isComputerLikely }
                    .thenBy { it.name.lowercase() }
            )
        }.getOrDefault(emptyList())
    }

    @SuppressLint("MissingPermission")
    override suspend fun connect(
        targetAddress: String,
        displayName: String,
        port: Int,
    ): Result<Unit> = withContext(Dispatchers.IO) {
        disconnect()

        val adapter = bluetoothAdapter
            ?: return@withContext Result.failure(IllegalStateException("当前设备不支持蓝牙硬件"))
        if (!adapter.isEnabled) {
            _connectionState.value = ConnectionState.Error("请先在手机设置中开启蓝牙")
            return@withContext Result.failure(IllegalStateException("蓝牙未开启"))
        }

        _connectionState.value = ConnectionState.Connecting(displayName, TransportKind.BLUETOOTH_RFCOMM)

        try {
            runCatching { adapter.cancelDiscovery() }
            val device: BluetoothDevice = adapter.getRemoteDevice(targetAddress)

            // Try secure RFCOMM SDP lookup first, then insecure RFCOMM fallback
            val btSocket = tryConnectSocket(device, secure = true)
                ?: tryConnectSocket(device, secure = false)
                ?: throw IOException(
                    "无法打开到 $displayName 的蓝牙 RFCOMM 通道。请确认电脑端 Blender 已启动 BlenJoy 蓝牙服务且已完成系统蓝牙配对。"
                )

            socket = btSocket
            outputStream = btSocket.outputStream

            _connectionState.value = ConnectionState.Connected(
                targetLabel = displayName,
                address = targetAddress,
                kind = TransportKind.BLUETOOTH_RFCOMM,
            )

            // Send immediate HELLO identifying phone model
            val phoneName = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
            sendFrame(BlenJoyProtocol.encodeHello(phoneName, seq = 0))

            startReaderLoop(btSocket)
            Result.success(Unit)
        } catch (t: Throwable) {
            cleanupSocket()
            val msg = t.message ?: "Bluetooth connection failed"
            _connectionState.value = ConnectionState.Error(msg)
            Result.failure(t)
        }
    }

    @SuppressLint("MissingPermission")
    private fun tryConnectSocket(device: BluetoothDevice, secure: Boolean): BluetoothSocket? {
        var candidate: BluetoothSocket? = null
        return try {
            candidate = if (secure) {
                device.createRfcommSocketToServiceRecord(BlenJoyProtocol.SERVICE_UUID)
            } else {
                device.createInsecureRfcommSocketToServiceRecord(BlenJoyProtocol.SERVICE_UUID)
            }
            candidate.connect()
            candidate
        } catch (_: Throwable) {
            runCatching { candidate?.close() }
            null
        }
    }

    private fun startReaderLoop(btSocket: BluetoothSocket) {
        readerJob?.cancel()
        readerJob = scope.launch {
            val decoder = BlenJoyProtocol.StreamDecoder()
            val buf = ByteArray(1024)
            try {
                val input = btSocket.inputStream
                while (isActive && btSocket.isConnected) {
                    val read = input.read(buf)
                    if (read <= 0) break
                    val packets = decoder.feed(buf, read)
                    for (pkt in packets) {
                        _inboundPackets.tryEmit(pkt)
                    }
                }
            } catch (_: IOException) {
                // Socket closed or link dropped
            } finally {
                if (socket === btSocket) {
                    cleanupSocket()
                    _connectionState.value = ConnectionState.Disconnected
                }
            }
        }
    }

    override suspend fun sendFrame(frame: ByteArray): Boolean = withContext(Dispatchers.IO) {
        writeMutex.withLock {
            val out = outputStream ?: return@withLock false
            try {
                out.write(frame)
                out.flush()
                true
            } catch (_: IOException) {
                cleanupSocket()
                _connectionState.value = ConnectionState.Disconnected
                false
            }
        }
    }

    override suspend fun disconnect() {
        readerJob?.cancel()
        readerJob = null
        cleanupSocket()
        _connectionState.value = ConnectionState.Disconnected
    }

    fun updateRtt(rttMs: Int) {
        val curr = _connectionState.value
        if (curr is ConnectionState.Connected) {
            _connectionState.value = curr.copy(rttMs = rttMs)
        }
    }

    private fun cleanupSocket() {
        runCatching { outputStream?.close() }
        runCatching { socket?.close() }
        outputStream = null
        socket = null
    }
}
