package com.blenjoy.pad.presentation.controller.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Bluetooth
import androidx.compose.material.icons.rounded.BluetoothConnected
import androidx.compose.material.icons.rounded.CenterFocusStrong
import androidx.compose.material.icons.rounded.ScreenRotation
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.TransportKind
import com.blenjoy.pad.presentation.theme.DualSenseColors
import com.blenjoy.pad.presentation.theme.LocalAppStrings

@Composable
fun TelemetryTopBar(
    connection: ConnectionState,
    gyroEnabled: Boolean,
    accentColor: Color,
    onOpenConnection: () -> Unit,
    onToggleGyro: () -> Unit,
    onRecenterGyro: () -> Unit,
    onOpenSettings: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val s = LocalAppStrings.current
    val pillShape = RoundedCornerShape(22.dp)

    Row(
        horizontalArrangement = Arrangement.spacedBy(7.dp),
        verticalAlignment = Alignment.CenterVertically,
        modifier = modifier
            .clip(pillShape)
            .background(DualSenseColors.ChassisSurface.copy(alpha = 0.92f))
            .border(1.dp, DualSenseColors.BorderSubtle, pillShape)
            .padding(horizontal = 9.dp, vertical = 5.dp),
    ) {
        val (statusColor, statusText, icon) = when (connection) {
            is ConnectionState.Connected -> {
                val ic = if (connection.kind == TransportKind.BLUETOOTH_RFCOMM) {
                    Icons.Rounded.BluetoothConnected
                } else {
                    Icons.Rounded.Wifi
                }
                val rtt = if (connection.rttMs > 0) " ${connection.rttMs}ms" else ""
                Triple(DualSenseColors.ConnectedGreen, "${connection.targetLabel}$rtt", ic)
            }
            is ConnectionState.Connecting -> {
                Triple(DualSenseColors.BlenderOrange, s.connecting, Icons.Rounded.Bluetooth)
            }
            is ConnectionState.Error -> {
                Triple(DualSenseColors.RecordRed, s.retryConnect, Icons.Rounded.Bluetooth)
            }
            ConnectionState.Disconnected -> {
                Triple(DualSenseColors.TextSecondary, s.connectPc, Icons.Rounded.Bluetooth)
            }
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(5.dp),
            modifier = Modifier
                .clip(RoundedCornerShape(16.dp))
                .background(statusColor.copy(alpha = 0.16f))
                .border(1.dp, statusColor.copy(alpha = 0.65f), RoundedCornerShape(16.dp))
                .clickable(onClick = onOpenConnection)
                .padding(horizontal = 9.dp, vertical = 5.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(7.dp)
                    .clip(CircleShape)
                    .background(statusColor)
            )
            Icon(
                imageVector = icon,
                contentDescription = s.connectPc,
                tint = statusColor,
                modifier = Modifier.size(14.dp),
            )
            Text(
                text = statusText,
                color = DualSenseColors.TextPrimary,
                fontSize = 11.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }

        // 6-DoF Gyro Toggle Pill
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier
                .clip(RoundedCornerShape(16.dp))
                .background(if (gyroEnabled) accentColor.copy(alpha = 0.24f) else DualSenseColors.ChassisElevated)
                .border(
                    1.dp,
                    if (gyroEnabled) accentColor else DualSenseColors.BorderSubtle,
                    RoundedCornerShape(16.dp),
                )
                .clickable(onClick = onToggleGyro)
                .padding(horizontal = 9.dp, vertical = 5.dp),
        ) {
            Icon(
                imageVector = Icons.Rounded.ScreenRotation,
                contentDescription = s.gyroOff,
                tint = if (gyroEnabled) accentColor else DualSenseColors.TextSecondary,
                modifier = Modifier.size(14.dp),
            )
            Text(
                text = if (gyroEnabled) s.gyroOn else s.gyroOff,
                color = if (gyroEnabled) accentColor else DualSenseColors.TextSecondary,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
            )
        }

        // Instant Gyro Zero / Recenter Pill when Gyro is active
        if (gyroEnabled) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(3.dp),
                modifier = Modifier
                    .clip(RoundedCornerShape(16.dp))
                    .background(DualSenseColors.BlenderOrange.copy(alpha = 0.2f))
                    .border(1.dp, DualSenseColors.BlenderOrange.copy(alpha = 0.75f), RoundedCornerShape(16.dp))
                    .clickable(onClick = onRecenterGyro)
                    .padding(horizontal = 8.dp, vertical = 5.dp),
            ) {
                Icon(
                    imageVector = Icons.Rounded.CenterFocusStrong,
                    contentDescription = s.gyroRecenter,
                    tint = DualSenseColors.BlenderOrange,
                    modifier = Modifier.size(13.dp),
                )
                Text(
                    text = s.gyroRecenter,
                    color = DualSenseColors.BlenderOrange,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
        }

        // Settings Icon Button
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier
                .size(29.dp)
                .clip(CircleShape)
                .background(DualSenseColors.ChassisElevated)
                .clickable(onClick = onOpenSettings),
        ) {
            Icon(
                imageVector = Icons.Rounded.Settings,
                contentDescription = s.settingsTitle,
                tint = DualSenseColors.TextPrimary,
                modifier = Modifier.size(15.dp),
            )
        }
    }
}
