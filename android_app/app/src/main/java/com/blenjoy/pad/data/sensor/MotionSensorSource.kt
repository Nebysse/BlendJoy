package com.blenjoy.pad.data.sensor

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.PI

data class MotionSample(
    val gyroX: Float = 0f,
    val gyroY: Float = 0f,
    val gyroZ: Float = 0f,
    val accelX: Float = 0f,
    val accelY: Float = 0f,
    val accelZ: Float = 1f,
    val orientPitch: Float = 0f,
    val orientYaw: Float = 0f,
    val orientRoll: Float = 0f,
)

/**
 * Streams 6-DoF phone Gyroscope angular velocity (rad/s), Accelerometer (g),
 * and sensor-fused drift-free 3D Orientation Euler angles (Pitch/Yaw/Roll in degrees)
 * with instant one-tap Recenter (Zero) support.
 */
class MotionSensorSource(context: Context) {

    private val sensorManager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val recenterRequested = AtomicBoolean(true)

    fun hasGyroscope(): Boolean =
        sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE) != null ||
            sensorManager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR) != null ||
            sensorManager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR) != null

    fun requestRecenter() {
        recenterRequested.set(true)
    }

    fun observeMotion(): Flow<MotionSample> = callbackFlow {
        recenterRequested.set(true)
        var latest = MotionSample()
        var zeroPitch = 0f
        var zeroYaw = 0f
        var zeroRoll = 0f
        var hasZero = false
        var lastGyroNs = 0L

        val rotMat = FloatArray(9)
        val remappedMat = FloatArray(9)
        val anglesRad = FloatArray(3)

        val gyro = sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
        val accel = sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
        val rotVec = sensorManager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR)
            ?: sensorManager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR)

        val radToDeg = (180.0 / PI).toFloat()

        fun wrap180(deg: Float): Float {
            var d = deg
            while (d > 180f) d -= 360f
            while (d < -180f) d += 360f
            return d
        }

        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                when (event.sensor.type) {
                    Sensor.TYPE_GYROSCOPE -> {
                        // Landscape mapping: pitch = y, yaw = x, roll = -z
                        val gx = event.values[1]
                        val gy = event.values[0]
                        val gz = -event.values[2]

                        if (rotVec == null) {
                            // Software integration fallback when hardware rotation vector is absent
                            val dt = if (lastGyroNs == 0L) 0f else ((event.timestamp - lastGyroNs) / 1e9f).coerceIn(0f, 0.1f)
                            lastGyroNs = event.timestamp
                            if (recenterRequested.getAndSet(false)) {
                                latest = latest.copy(orientPitch = 0f, orientYaw = 0f, orientRoll = 0f)
                            }
                            latest = latest.copy(
                                gyroX = gx,
                                gyroY = gy,
                                gyroZ = gz,
                                orientPitch = wrap180(latest.orientPitch + gx * radToDeg * dt),
                                orientYaw = wrap180(latest.orientYaw + gy * radToDeg * dt),
                                orientRoll = wrap180(latest.orientRoll + gz * radToDeg * dt),
                            )
                        } else {
                            latest = latest.copy(gyroX = gx, gyroY = gy, gyroZ = gz)
                        }
                        trySend(latest)
                    }

                    Sensor.TYPE_GAME_ROTATION_VECTOR,
                    Sensor.TYPE_ROTATION_VECTOR -> {
                        SensorManager.getRotationMatrixFromVector(rotMat, event.values)
                        // Remap for standard landscape holding of phone as a PS5 gamepad
                        SensorManager.remapCoordinateSystem(
                            rotMat,
                            SensorManager.AXIS_Y,
                            SensorManager.AXIS_MINUS_X,
                            remappedMat,
                        )
                        SensorManager.getOrientation(remappedMat, anglesRad)
                        val rawYaw = -anglesRad[0] * radToDeg
                        val rawPitch = -anglesRad[1] * radToDeg
                        val rawRoll = anglesRad[2] * radToDeg

                        if (!hasZero || recenterRequested.getAndSet(false)) {
                            zeroPitch = rawPitch
                            zeroYaw = rawYaw
                            zeroRoll = rawRoll
                            hasZero = true
                        }

                        latest = latest.copy(
                            orientPitch = wrap180(rawPitch - zeroPitch),
                            orientYaw = wrap180(rawYaw - zeroYaw),
                            orientRoll = wrap180(rawRoll - zeroRoll),
                        )
                        trySend(latest)
                    }

                    Sensor.TYPE_ACCELEROMETER -> {
                        val g = 9.80665f
                        latest = latest.copy(
                            accelX = event.values[0] / g,
                            accelY = event.values[1] / g,
                            accelZ = event.values[2] / g,
                        )
                    }
                }
            }

            override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
        }

        gyro?.let { sensorManager.registerListener(listener, it, SensorManager.SENSOR_DELAY_GAME) }
        rotVec?.let { sensorManager.registerListener(listener, it, SensorManager.SENSOR_DELAY_GAME) }
        accel?.let { sensorManager.registerListener(listener, it, SensorManager.SENSOR_DELAY_GAME) }

        awaitClose {
            sensorManager.unregisterListener(listener)
        }
    }
}
