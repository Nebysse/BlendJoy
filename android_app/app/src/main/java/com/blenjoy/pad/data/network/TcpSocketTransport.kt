package com.blenjoy.pad.data.network

import android.os.Build
import com.blenjoy.pad.data.protocol.BlenJoyProtocol
import com.blenjoy.pad.domain.model.ConnectionState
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
import java.net.InetSocketAddress
import java.net.Socket

/**
 * Optional low-latency TCP transport (Wi-Fi LAN or `adb reverse tcp:19555 tcp:19555`)
 * speaking the exact same binary protocol to BlenJoy's native C DLL.
 */
class TcpSocketTransport : ControllerTransport {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val writeMutex = Mutex()

    private var socket: Socket? = null
    private var outputStream: OutputStream? = null
    private var readerJob: Job? = null

    private val _connectionState = MutableStateFlow<ConnectionState>(ConnectionState.Disconnected)
    override val connectionState: StateFlow<ConnectionState> = _connectionState.asStateFlow()

    private val _inboundPackets = MutableSharedFlow<InboundPacket>(extraBufferCapacity = 64)
    override val inboundPackets: SharedFlow<InboundPacket> = _inboundPackets.asSharedFlow()

    override suspend fun connect(
        targetAddress: String,
        displayName: String,
        port: Int,
    ): Result<Unit> = withContext(Dispatchers.IO) {
        disconnect()
        val label = displayName.ifBlank { "$targetAddress:$port" }
        _connectionState.value = ConnectionState.Connecting(label, TransportKind.TCP_WIFI)

        try {
            val s = Socket()
            s.tcpNoDelay = true
            s.connect(InetSocketAddress(targetAddress.trim(), port), 3500)

            socket = s
            outputStream = s.getOutputStream()

            _connectionState.value = ConnectionState.Connected(
                targetLabel = label,
                address = "$targetAddress:$port",
                kind = TransportKind.TCP_WIFI,
            )

            val phoneName = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
            sendFrame(BlenJoyProtocol.encodeHello(phoneName, seq = 0))
            startReaderLoop(s)
            Result.success(Unit)
        } catch (t: Throwable) {
            cleanupSocket()
            _connectionState.value = ConnectionState.Error(t.message ?: "TCP 连接失败")
            Result.failure(t)
        }
    }

    private fun startReaderLoop(tcpSocket: Socket) {
        readerJob?.cancel()
        readerJob = scope.launch {
            val decoder = BlenJoyProtocol.StreamDecoder()
            val buf = ByteArray(1024)
            try {
                val input = tcpSocket.getInputStream()
                while (isActive && !tcpSocket.isClosed) {
                    val read = input.read(buf)
                    if (read <= 0) break
                    decoder.feed(buf, read).forEach { _inboundPackets.tryEmit(it) }
                }
            } catch (_: IOException) {
                // Disconnected
            } finally {
                if (socket === tcpSocket) {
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
