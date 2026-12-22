package com.blenjoy.pad.data.haptic

import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import com.blenjoy.pad.domain.model.HapticCommand
import com.blenjoy.pad.domain.model.HapticPattern

/**
 * DualSense-inspired haptic feedback engine built on Android VibratorManager / VibrationEffect.
 */
class DualSenseHapticEngine(context: Context) {

    private val vibrator: Vibrator? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        context.getSystemService(VibratorManager::class.java)?.defaultVibrator
    } else {
        @Suppress("DEPRECATION")
        context.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
    }

    fun playButtonClick(heavy: Boolean = false) {
        val vib = vibrator ?: return
        if (!vib.hasVibrator()) return
        val effect = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            VibrationEffect.createPredefined(
                if (heavy) VibrationEffect.EFFECT_HEAVY_CLICK else VibrationEffect.EFFECT_CLICK
            )
        } else {
            VibrationEffect.createOneShot(if (heavy) 18L else 10L, if (heavy) 160 else 95)
        }
        runCatching { vib.vibrate(effect) }
    }

    fun playBlenderHaptic(cmd: HapticCommand) {
        val vib = vibrator ?: return
        if (!vib.hasVibrator()) return

        val amp = maxOf(cmd.leftMotor, cmd.rightMotor).coerceIn(1, 255)
        val dur = cmd.durationMs.toLong().coerceIn(15L, 2500L)

        val effect = when (cmd.pattern) {
            HapticPattern.CLICK -> {
                VibrationEffect.createOneShot(dur.coerceAtMost(90L), amp)
            }
            HapticPattern.DOUBLE_PULSE -> {
                val pulse = (dur / 3L).coerceIn(20L, 120L)
                val gap = (dur / 4L).coerceIn(25L, 100L)
                VibrationEffect.createWaveform(
                    longArrayOf(0L, pulse, gap, pulse),
                    intArrayOf(0, amp, 0, (amp * 0.85f).toInt().coerceIn(1, 255)),
                    -1,
                )
            }
            HapticPattern.RAMP_DOWN -> {
                val step = (dur / 4L).coerceAtLeast(15L)
                VibrationEffect.createWaveform(
                    longArrayOf(step, step, step, step),
                    intArrayOf(
                        amp,
                        (amp * 0.7f).toInt().coerceAtLeast(1),
                        (amp * 0.4f).toInt().coerceAtLeast(1),
                        (amp * 0.15f).toInt().coerceAtLeast(1),
                    ),
                    -1,
                )
            }
            HapticPattern.STEADY -> {
                VibrationEffect.createOneShot(dur, amp)
            }
        }
        runCatching { vib.vibrate(effect) }
    }
}
