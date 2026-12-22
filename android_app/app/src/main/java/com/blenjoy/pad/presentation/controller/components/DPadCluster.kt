package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.presentation.theme.DualSenseColors
import kotlin.math.abs

/**
 * PlayStation 5 sculpted directional pad with smooth slide & diagonal detection.
 */
@Composable
fun DPadCluster(
    buttonsMask: Int,
    accentColor: Color,
    onDpadMaskChanged: (Int) -> Unit,
    modifier: Modifier = Modifier,
    size: Dp = 134.dp,
) {
    val up = (buttonsMask and DualSenseButton.DPAD_UP.mask) != 0
    val down = (buttonsMask and DualSenseButton.DPAD_DOWN.mask) != 0
    val left = (buttonsMask and DualSenseButton.DPAD_LEFT.mask) != 0
    val right = (buttonsMask and DualSenseButton.DPAD_RIGHT.mask) != 0

    Box(
        modifier = modifier
            .size(size)
            .pointerInput(Unit) {
                awaitPointerEventScope {
                    while (true) {
                        val event = awaitPointerEvent(PointerEventPass.Main)
                        val cx = this.size.width / 2f
                        val cy = this.size.height / 2f
                        val dead = minOf(this.size.width, this.size.height) * 0.12f

                        var mask = 0
                        for (ch in event.changes) {
                            if (!ch.pressed) continue
                            val dx = ch.position.x - cx
                            val dy = ch.position.y - cy
                            if (abs(dx) > dead || abs(dy) > dead) {
                                // Allow diagonals when finger sits in a corner sector
                                if (dy < -dead && abs(dy) >= abs(dx) * 0.45f) mask = mask or DualSenseButton.DPAD_UP.mask
                                if (dy > dead && abs(dy) >= abs(dx) * 0.45f) mask = mask or DualSenseButton.DPAD_DOWN.mask
                                if (dx < -dead && abs(dx) >= abs(dy) * 0.45f) mask = mask or DualSenseButton.DPAD_LEFT.mask
                                if (dx > dead && abs(dx) >= abs(dy) * 0.45f) mask = mask or DualSenseButton.DPAD_RIGHT.mask
                            }
                            ch.consume()
                        }
                        onDpadMaskChanged(mask)
                    }
                }
            }
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val w = this.size.width
            val h = this.size.height
            val cx = w / 2f
            val cy = h / 2f
            val armW = w * 0.30f
            val armL = w * 0.33f
            val gap = w * 0.08f
            val cr = CornerRadius(10.dp.toPx(), 10.dp.toPx())

            fun drawArm(x: Float, y: Float, rw: Float, rh: Float, active: Boolean) {
                drawRoundRect(
                    color = if (active) accentColor.copy(alpha = 0.35f) else DualSenseColors.ChassisSurface,
                    topLeft = Offset(x, y),
                    size = Size(rw, rh),
                    cornerRadius = cr,
                )
                drawRoundRect(
                    color = if (active) accentColor else DualSenseColors.BorderSubtle,
                    topLeft = Offset(x, y),
                    size = Size(rw, rh),
                    cornerRadius = cr,
                    style = Stroke(width = if (active) 2.dp.toPx() else 1.2.dp.toPx()),
                )
            }

            // Up, Down, Left, Right sculpted DualSense pads
            drawArm(cx - armW / 2f, cy - gap - armL, armW, armL, up)
            drawArm(cx - armW / 2f, cy + gap, armW, armL, down)
            drawArm(cx - gap - armL, cy - armW / 2f, armL, armW, left)
            drawArm(cx + gap, cy - armW / 2f, armL, armW, right)

            // Center pivot dimple
            drawCircle(
                color = DualSenseColors.ChassisDark,
                radius = w * 0.07f,
                center = Offset(cx, cy),
            )

            // Subtle directional chevrons
            val tri = w * 0.055f
            fun drawArrow(ax: Float, ay: Float, dx: Float, dy: Float, active: Boolean) {
                val p = Path().apply {
                    moveTo(ax + dx * tri, ay + dy * tri)
                    lineTo(ax - dy * tri - dx * tri * 0.6f, ay + dx * tri - dy * tri * 0.6f)
                    lineTo(ax + dy * tri - dx * tri * 0.6f, ay - dx * tri - dy * tri * 0.6f)
                    close()
                }
                drawPath(p, color = if (active) Color.White else DualSenseColors.TextSecondary)
            }

            drawArrow(cx, cy - gap - armL * 0.52f, 0f, -1f, up)
            drawArrow(cx, cy + gap + armL * 0.52f, 0f, 1f, down)
            drawArrow(cx - gap - armL * 0.52f, cy, -1f, 0f, left)
            drawArrow(cx + gap + armL * 0.52f, cy, 1f, 0f, right)
        }
    }
}
