package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.blenjoy.pad.domain.model.BlenderHudState
import com.blenjoy.pad.presentation.theme.DualSenseColors
import com.blenjoy.pad.presentation.theme.LocalAppStrings
import java.util.Locale

@Composable
fun TouchpadPanel(
    touchX: Float,
    touchY: Float,
    touchActive: Int,
    clickPressed: Boolean,
    gyroEnabled: Boolean,
    orientPitch: Float,
    orientYaw: Float,
    orientRoll: Float,
    lightbarColor: Color,
    hud: BlenderHudState,
    isConnected: Boolean,
    onTouchChanged: (Float, Float, Int) -> Unit,
    onClickChanged: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    val s = LocalAppStrings.current
    val shape = RoundedCornerShape(18.dp)

    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp),
        modifier = modifier,
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(106.dp)
                .clip(shape)
                .background(
                    Brush.verticalGradient(
                        colors = listOf(Color(0xFF1A2233), Color(0xFF101622))
                    )
                )
                .border(
                    width = if (touchActive > 0 || clickPressed) 2.dp else 1.2.dp,
                    color = if (isConnected) lightbarColor.copy(alpha = 0.8f) else DualSenseColors.BorderSubtle,
                    shape = shape,
                )
                .pointerInput(Unit) {
                    awaitPointerEventScope {
                        while (true) {
                            val event = awaitPointerEvent(PointerEventPass.Main)
                            val activePointers = event.changes.filter { it.pressed }
                            if (activePointers.isNotEmpty()) {
                                val p = activePointers.first()
                                val nx = ((p.position.x / size.width.coerceAtLeast(1)) * 2f - 1f).coerceIn(-1f, 1f)
                                val ny = (1f - (p.position.y / size.height.coerceAtLeast(1)) * 2f).coerceIn(-1f, 1f)
                                onTouchChanged(nx, ny, activePointers.size.coerceAtMost(2))
                                activePointers.forEach { it.consume() }
                            } else {
                                onTouchChanged(0f, 0f, 0)
                            }
                        }
                    }
                }
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val w = size.width
                val h = size.height

                val barColor = if (hud.recording) DualSenseColors.RecordRed else lightbarColor
                val barAlpha = if (isConnected) 0.95f else 0.35f
                drawLine(
                    color = barColor.copy(alpha = barAlpha),
                    start = Offset(4.dp.toPx(), 10.dp.toPx()),
                    end = Offset(10.dp.toPx(), h - 10.dp.toPx()),
                    strokeWidth = 3.5.dp.toPx(),
                    cap = StrokeCap.Round,
                )
                drawLine(
                    color = barColor.copy(alpha = barAlpha),
                    start = Offset(w - 4.dp.toPx(), 10.dp.toPx()),
                    end = Offset(w - 10.dp.toPx(), h - 10.dp.toPx()),
                    strokeWidth = 3.5.dp.toPx(),
                    cap = StrokeCap.Round,
                )

                val cols = 9
                val rows = 4
                for (r in 1..rows) {
                    for (c in 1..cols) {
                        drawCircle(
                            color = DualSenseColors.TextSecondary.copy(alpha = 0.10f),
                            radius = 1.2.dp.toPx(),
                            center = Offset(w * c / (cols + 1f), h * r / (rows + 1f)),
                        )
                    }
                }

                if (touchActive > 0) {
                    val tx = ((touchX + 1f) * 0.5f) * w
                    val ty = ((1f - touchY) * 0.5f) * h
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(lightbarColor.copy(alpha = 0.55f), Color.Transparent),
                            center = Offset(tx, ty),
                            radius = 28.dp.toPx(),
                        ),
                        radius = 28.dp.toPx(),
                        center = Offset(tx, ty),
                    )
                    drawCircle(
                        color = Color.White,
                        radius = 7.dp.toPx(),
                        center = Offset(tx, ty),
                        style = Stroke(width = 2.dp.toPx()),
                    )
                }
            }

            Column(
                modifier = Modifier
                    .align(Alignment.Center)
                    .padding(horizontal = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    if (hud.recording) {
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .clip(CircleShape)
                                .background(DualSenseColors.RecordRed)
                        )
                    }
                    Text(
                        text = if (isConnected) hud.activeObjectName else s.touchpadTitle,
                        color = if (isConnected) DualSenseColors.TextPrimary else DualSenseColors.TextSecondary,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }

                Text(
                    text = if (isConnected) {
                        val recTag = if (hud.recording) s.recTag else ""
                        "${hud.scene.ifBlank { "Blender" }} · ${hud.hints.size} ${s.bindingsSuffix}$recTag"
                    } else {
                        s.touchpadTapHint
                    },
                    color = DualSenseColors.TextSecondary,
                    fontSize = 10.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )

                if (gyroEnabled) {
                    Text(
                        text = String.format(
                            Locale.US,
                            "P:%+.0f°  Y:%+.0f°  R:%+.0f°",
                            orientPitch,
                            orientYaw,
                            orientRoll,
                        ),
                        color = lightbarColor,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                    )
                }
            }
        }

        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .fillMaxWidth(0.72f)
                .height(24.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(if (clickPressed) lightbarColor.copy(alpha = 0.3f) else DualSenseColors.ChassisSurface)
                .border(
                    width = 1.dp,
                    color = if (clickPressed) lightbarColor else DualSenseColors.BorderSubtle,
                    shape = RoundedCornerShape(8.dp),
                )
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
                text = hud.hints["TOUCHPAD_CLICK"] ?: s.touchClick,
                color = if (clickPressed) Color.White else DualSenseColors.TextSecondary,
                fontSize = 9.sp,
                fontWeight = FontWeight.Bold,
                maxLines = 1,
            )
        }
    }
}
