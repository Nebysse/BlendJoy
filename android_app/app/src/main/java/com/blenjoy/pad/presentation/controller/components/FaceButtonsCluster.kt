package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.presentation.theme.DualSenseColors

/**
 * PlayStation 5 face button diamond (△ ○ × □) with glowing vector glyphs
 * and live Blender property-binding hint labels.
 */
@Composable
fun FaceButtonsCluster(
    buttonsMask: Int,
    hints: Map<String, String>,
    onButtonChanged: (DualSenseButton, Boolean) -> Unit,
    modifier: Modifier = Modifier,
    clusterSize: Dp = 154.dp,
) {
    val btnSize = 54.dp
    val offset = 46.dp

    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier.size(clusterSize),
    ) {
        // Top: Triangle
        PlayStationFaceButton(
            button = DualSenseButton.TRIANGLE,
            pressed = (buttonsMask and DualSenseButton.TRIANGLE.mask) != 0,
            glowColor = DualSenseColors.TriangleTeal,
            hint = hints["TRIANGLE"],
            onPressedChanged = { onButtonChanged(DualSenseButton.TRIANGLE, it) },
            size = btnSize,
            modifier = Modifier.offset(y = -offset),
        )
        // Right: Circle
        PlayStationFaceButton(
            button = DualSenseButton.CIRCLE,
            pressed = (buttonsMask and DualSenseButton.CIRCLE.mask) != 0,
            glowColor = DualSenseColors.CircleCoral,
            hint = hints["CIRCLE"],
            onPressedChanged = { onButtonChanged(DualSenseButton.CIRCLE, it) },
            size = btnSize,
            modifier = Modifier.offset(x = offset),
        )
        // Bottom: Cross
        PlayStationFaceButton(
            button = DualSenseButton.CROSS,
            pressed = (buttonsMask and DualSenseButton.CROSS.mask) != 0,
            glowColor = DualSenseColors.CrossBlue,
            hint = hints["CROSS"],
            onPressedChanged = { onButtonChanged(DualSenseButton.CROSS, it) },
            size = btnSize,
            modifier = Modifier.offset(y = offset),
        )
        // Left: Square
        PlayStationFaceButton(
            button = DualSenseButton.SQUARE,
            pressed = (buttonsMask and DualSenseButton.SQUARE.mask) != 0,
            glowColor = DualSenseColors.SquarePink,
            hint = hints["SQUARE"],
            onPressedChanged = { onButtonChanged(DualSenseButton.SQUARE, it) },
            size = btnSize,
            modifier = Modifier.offset(x = -offset),
        )
    }
}

@Composable
private fun PlayStationFaceButton(
    button: DualSenseButton,
    pressed: Boolean,
    glowColor: Color,
    hint: String?,
    onPressedChanged: (Boolean) -> Unit,
    size: Dp,
    modifier: Modifier = Modifier,
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = modifier,
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(size)
                .pointerInput(button) {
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
            Canvas(modifier = Modifier.fillMaxSize()) {
                val center = Offset(this.size.width / 2f, this.size.height / 2f)
                val r = minOf(this.size.width, this.size.height) * 0.45f

                // Outer glow when pressed
                if (pressed) {
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(glowColor.copy(alpha = 0.45f), Color.Transparent),
                            center = center,
                            radius = r * 1.35f,
                        ),
                        radius = r * 1.35f,
                        center = center,
                    )
                }

                // Crystal DualSense button cap
                drawCircle(
                    brush = Brush.verticalGradient(
                        colors = if (pressed) {
                            listOf(glowColor.copy(alpha = 0.42f), Color(0xFF151D2C))
                        } else {
                            listOf(Color(0xFF28344B), Color(0xFF141B28))
                        }
                    ),
                    radius = r,
                    center = center,
                )

                drawCircle(
                    color = if (pressed) glowColor else glowColor.copy(alpha = 0.45f),
                    radius = r,
                    center = center,
                    style = Stroke(width = if (pressed) 2.2.dp.toPx() else 1.2.dp.toPx()),
                )

                val glyphColor = if (pressed) Color.White else glowColor
                val stroke = Stroke(width = 2.6.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
                val g = r * 0.44f

                when (button) {
                    DualSenseButton.TRIANGLE -> {
                        val path = Path().apply {
                            moveTo(center.x, center.y - g * 1.05f)
                            lineTo(center.x + g, center.y + g * 0.85f)
                            lineTo(center.x - g, center.y + g * 0.85f)
                            close()
                        }
                        drawPath(path, color = glyphColor, style = stroke)
                    }
                    DualSenseButton.CIRCLE -> {
                        drawCircle(color = glyphColor, radius = g * 0.95f, center = center, style = stroke)
                    }
                    DualSenseButton.CROSS -> {
                        val d = g * 0.82f
                        drawLine(glyphColor, Offset(center.x - d, center.y - d), Offset(center.x + d, center.y + d), stroke.width, StrokeCap.Round)
                        drawLine(glyphColor, Offset(center.x + d, center.y - d), Offset(center.x - d, center.y + d), stroke.width, StrokeCap.Round)
                    }
                    DualSenseButton.SQUARE -> {
                        val s = g * 1.65f
                        drawRect(
                            color = glyphColor,
                            topLeft = Offset(center.x - s / 2f, center.y - s / 2f),
                            size = Size(s, s),
                            style = stroke,
                        )
                    }
                    else -> Unit
                }
            }
        }

        if (!hint.isNullOrBlank()) {
            Text(
                text = hint,
                color = glowColor.copy(alpha = 0.9f),
                fontSize = 8.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}
