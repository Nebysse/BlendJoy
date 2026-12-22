package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.blenjoy.pad.presentation.theme.DualSenseColors
import kotlin.math.roundToInt

/**
 * DualSense shoulder cluster: L2/R2 analog pressure-slide trigger (0..100%) + L1/R1 bumper.
 * Slide horizontally or vertically while pressing L2/R2 to smoothly modulate analog trigger pressure!
 */
@Composable
fun ShoulderTriggerCluster(
    triggerLabel: String,
    bumperLabel: String,
    triggerValue: Float,
    bumperPressed: Boolean,
    accentColor: Color,
    triggerHint: String?,
    bumperHint: String?,
    isRightSide: Boolean,
    onTriggerChanged: (Float) -> Unit,
    onBumperChanged: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
        modifier = modifier,
    ) {
        val triggerComposable: @Composable () -> Unit = {
            AnalogTriggerBar(
                label = triggerLabel,
                value = triggerValue,
                hint = triggerHint,
                accentColor = accentColor,
                onValueChanged = onTriggerChanged,
            )
        }
        val bumperComposable: @Composable () -> Unit = {
            ShoulderBumperButton(
                label = bumperLabel,
                pressed = bumperPressed,
                hint = bumperHint,
                accentColor = accentColor,
                onPressedChanged = onBumperChanged,
            )
        }

        if (isRightSide) {
            bumperComposable()
            triggerComposable()
        } else {
            triggerComposable()
            bumperComposable()
        }
    }
}

@Composable
private fun AnalogTriggerBar(
    label: String,
    value: Float,
    hint: String?,
    accentColor: Color,
    onValueChanged: (Float) -> Unit,
) {
    val active = value > 0.01f
    val shape = RoundedCornerShape(14.dp)

    Box(
        modifier = Modifier
            .width(126.dp)
            .height(46.dp)
            .clip(shape)
            .background(DualSenseColors.ChassisSurface)
            .border(
                width = if (active) 1.8.dp else 1.dp,
                color = if (active) accentColor else DualSenseColors.BorderSubtle,
                shape = shape,
            )
            .pointerInput(Unit) {
                awaitPointerEventScope {
                    var trackedId: Long? = null
                    while (true) {
                        val event = awaitPointerEvent(PointerEventPass.Main)
                        val pointer = if (trackedId == null) {
                            event.changes.firstOrNull { it.pressed }
                        } else {
                            event.changes.firstOrNull { it.id.value == trackedId }
                        }

                        if (pointer != null && pointer.pressed) {
                            trackedId = pointer.id.value
                            // Smooth analog pull: horizontal position maps 0.15..1.0 so simple tap gives strong pull
                            val ratio = (pointer.position.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
                            val analog = (0.15f + ratio * 0.85f).coerceIn(0f, 1f)
                            onValueChanged(analog)
                            pointer.consume()
                        } else if (trackedId != null) {
                            trackedId = null
                            onValueChanged(0f)
                        }
                    }
                }
            }
    ) {
        // Dynamic analog fill meter
        if (value > 0f) {
            Box(
                modifier = Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(value.coerceIn(0f, 1f))
                    .background(
                        Brush.horizontalGradient(
                            colors = listOf(accentColor.copy(alpha = 0.25f), accentColor.copy(alpha = 0.65f))
                        )
                    )
            )
        }

        Column(
            modifier = Modifier
                .align(Alignment.Center)
                .padding(horizontal = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                Text(
                    text = label,
                    color = if (active) Color.White else DualSenseColors.TextPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.ExtraBold,
                )
                Text(
                    text = "${(value * 100f).roundToInt()}%",
                    color = if (active) accentColor else DualSenseColors.TextSecondary,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Medium,
                )
            }
            if (!hint.isNullOrBlank()) {
                Text(
                    text = hint,
                    color = DualSenseColors.TextSecondary,
                    fontSize = 9.sp,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
private fun ShoulderBumperButton(
    label: String,
    pressed: Boolean,
    hint: String?,
    accentColor: Color,
    onPressedChanged: (Boolean) -> Unit,
) {
    val shape = RoundedCornerShape(12.dp)
    Box(
        contentAlignment = Alignment.Center,
        modifier = Modifier
            .width(74.dp)
            .height(42.dp)
            .clip(shape)
            .background(if (pressed) accentColor.copy(alpha = 0.3f) else DualSenseColors.ChassisSurface)
            .border(
                width = if (pressed) 1.8.dp else 1.dp,
                color = if (pressed) accentColor else DualSenseColors.BorderSubtle,
                shape = shape,
            )
            .pointerInput(Unit) {
                awaitPointerEventScope {
                    while (true) {
                        val ev = awaitPointerEvent(PointerEventPass.Main)
                        val down = ev.changes.any { it.pressed }
                        onPressedChanged(down)
                        ev.changes.forEach { if (it.pressed) it.consume() }
                    }
                }
            }
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(
                text = label,
                color = if (pressed) Color.White else DualSenseColors.TextPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Bold,
            )
            if (!hint.isNullOrBlank()) {
                Text(
                    text = hint,
                    color = DualSenseColors.TextSecondary,
                    fontSize = 8.sp,
                    maxLines = 1,
                )
            }
        }
    }
}
