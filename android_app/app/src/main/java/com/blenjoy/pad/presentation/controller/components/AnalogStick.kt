package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.blenjoy.pad.presentation.theme.DualSenseColors
import kotlin.math.hypot

/**
 * Multi-touch DualSense analog thumbstick with radial clamping, glowing lightbar ring,
 * and integrated L3/R3 stick-click pill.
 */
@Composable
fun AnalogStick(
    label: String,
    clickLabel: String,
    x: Float,
    y: Float,
    clickPressed: Boolean,
    accentColor: Color,
    hint: String?,
    onMove: (Float, Float) -> Unit,
    onClickChanged: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    size: Dp = 136.dp,
) {
    var active by remember { mutableStateOf(false) }

    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = modifier,
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(size)
                .pointerInput(Unit) {
                    awaitPointerEventScope {
                        var trackedId: Long? = null
                        while (true) {
                            val event = awaitPointerEvent(PointerEventPass.Main)
                            val cx = this.size.width / 2f
                            val cy = this.size.height / 2f
                            val maxRadius = (minOf(this.size.width, this.size.height) * 0.36f).coerceAtLeast(1f)

                            val pointer = if (trackedId == null) {
                                event.changes.firstOrNull { it.pressed }
                            } else {
                                event.changes.firstOrNull { it.id.value == trackedId }
                            }

                            if (pointer != null && pointer.pressed) {
                                trackedId = pointer.id.value
                                active = true
                                val dx = pointer.position.x - cx
                                val dy = -(pointer.position.y - cy) // Up = +1
                                val dist = hypot(dx.toDouble(), dy.toDouble()).toFloat()
                                val clampedDist = dist.coerceAtMost(maxRadius)
                                val nx = if (dist > 0.001f) (dx / dist) * (clampedDist / maxRadius) else 0f
                                val ny = if (dist > 0.001f) (dy / dist) * (clampedDist / maxRadius) else 0f
                                onMove(nx, ny)
                                pointer.consume()
                            } else if (trackedId != null) {
                                trackedId = null
                                active = false
                                onMove(0f, 0f)
                            }
                        }
                    }
                }
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val center = Offset(this.size.width / 2f, this.size.height / 2f)
                val outerR = minOf(this.size.width, this.size.height) * 0.46f
                val maxTravel = outerR * 0.65f
                val knobR = outerR * 0.46f

                // Recessed DualSense stick well
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(Color(0xFF0A0E17), Color(0xFF1A2233)),
                        center = center,
                        radius = outerR,
                    ),
                    radius = outerR,
                    center = center,
                )

                // Outer ring with lightbar glow when active
                drawCircle(
                    color = if (active || clickPressed) accentColor.copy(alpha = 0.85f) else DualSenseColors.BorderSubtle,
                    radius = outerR,
                    center = center,
                    style = Stroke(width = if (active) 3.dp.toPx() else 1.5.dp.toPx()),
                )

                // Subtle crosshair guides
                val tick = outerR * 0.14f
                val guideColor = DualSenseColors.TextSecondary.copy(alpha = 0.25f)
                drawLine(guideColor, Offset(center.x - outerR + 6f, center.y), Offset(center.x - outerR + 6f + tick, center.y), 1.5f)
                drawLine(guideColor, Offset(center.x + outerR - 6f - tick, center.y), Offset(center.x + outerR - 6f, center.y), 1.5f)
                drawLine(guideColor, Offset(center.x, center.y - outerR + 6f), Offset(center.x, center.y - outerR + 6f + tick), 1.5f)
                drawLine(guideColor, Offset(center.x, center.y + outerR - 6f - tick), Offset(center.x, center.y + outerR - 6f), 1.5f)

                // Thumbstick knob position
                val knobCenter = Offset(
                    center.x + x * maxTravel,
                    center.y - y * maxTravel,
                )

                // Soft glow under active knob
                if (active || clickPressed) {
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(accentColor.copy(alpha = 0.35f), Color.Transparent),
                            center = knobCenter,
                            radius = knobR * 1.45f,
                        ),
                        radius = knobR * 1.45f,
                        center = knobCenter,
                    )
                }

                // DualSense concave rubberized cap
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(Color(0xFF232C3F), Color(0xFF33405A), Color(0xFF151C29)),
                        center = Offset(knobCenter.x - knobR * 0.2f, knobCenter.y - knobR * 0.2f),
                        radius = knobR * 1.2f,
                    ),
                    radius = knobR,
                    center = knobCenter,
                )
                drawCircle(
                    color = if (active) accentColor else Color(0xFF475776),
                    radius = knobR * 0.72f,
                    center = knobCenter,
                    style = Stroke(width = 1.5.dp.toPx()),
                )
            }

            Text(
                text = label,
                color = if (active) accentColor else DualSenseColors.TextSecondary.copy(alpha = 0.7f),
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
            )
        }

        // Dedicated tactile L3 / R3 click pill + optional Blender binding hint
        Surface(
            color = if (clickPressed) accentColor.copy(alpha = 0.28f) else DualSenseColors.ChassisSurface,
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
                .padding(top = 2.dp)
                .pointerInput(Unit) {
                    awaitPointerEventScope {
                        while (true) {
                            val ev = awaitPointerEvent(PointerEventPass.Main)
                            val down = ev.changes.any { it.pressed }
                            onClickChanged(down)
                            ev.changes.forEach { if (it.pressed) it.consume() }
                        }
                    }
                }
        ) {
            Text(
                text = if (!hint.isNullOrBlank()) "$clickLabel · $hint" else clickLabel,
                color = if (clickPressed) accentColor else DualSenseColors.TextSecondary,
                fontSize = 10.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 3.dp),
            )
        }
    }
}
