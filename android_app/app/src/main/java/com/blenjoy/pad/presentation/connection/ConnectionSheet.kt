package com.blenjoy.pad.presentation.connection

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Bluetooth
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Computer
import androidx.compose.material.icons.rounded.LinkOff
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.TransportKind
import com.blenjoy.pad.presentation.controller.ControllerIntent
import com.blenjoy.pad.presentation.controller.ControllerUiState
import com.blenjoy.pad.presentation.theme.DualSenseColors
import com.blenjoy.pad.presentation.theme.LocalAppStrings

@Composable
fun ConnectionDialog(
    state: ControllerUiState,
    onIntent: (ControllerIntent) -> Unit,
    onRequestBluetoothPermissions: () -> Unit,
) {
    val s = LocalAppStrings.current
    var tcpHost by remember(state.settings.lastTcpHost) { mutableStateOf(state.settings.lastTcpHost) }
    var tcpPortText by remember(state.settings.lastTcpPort) { mutableStateOf(state.settings.lastTcpPort.toString()) }

    Dialog(
        onDismissRequest = { onIntent(ControllerIntent.SetConnectionSheetVisible(false)) },
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            color = DualSenseColors.ChassisDark,
            shape = RoundedCornerShape(22.dp),
            tonalElevation = 8.dp,
            modifier = Modifier
                .fillMaxWidth(0.76f)
                .border(1.dp, DualSenseColors.BorderSubtle, RoundedCornerShape(22.dp)),
        ) {
            Column(
                modifier = Modifier.padding(18.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column {
                        Text(
                            text = s.connectDialogTitle,
                            color = DualSenseColors.TextPrimary,
                            fontSize = 17.sp,
                            fontWeight = FontWeight.Bold,
                        )
                        Text(
                            text = s.connectDialogSub,
                            color = DualSenseColors.TextSecondary,
                            fontSize = 11.sp,
                        )
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (state.connection is ConnectionState.Connected) {
                            OutlinedButton(
                                onClick = { onIntent(ControllerIntent.Disconnect) },
                                modifier = Modifier.padding(end = 6.dp),
                            ) {
                                Icon(Icons.Rounded.LinkOff, null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text(s.disconnect, fontSize = 12.sp)
                            }
                        }
                        IconButton(onClick = { onIntent(ControllerIntent.SetConnectionSheetVisible(false)) }) {
                            Icon(Icons.Rounded.Close, "Close", tint = DualSenseColors.TextSecondary)
                        }
                    }
                }

                when (val conn = state.connection) {
                    is ConnectionState.Error -> {
                        Text(
                            text = conn.message,
                            color = DualSenseColors.RecordRed,
                            fontSize = 12.sp,
                        )
                    }
                    is ConnectionState.Connecting -> {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                            Text(
                                text = "${s.connecting} ${conn.targetLabel}",
                                color = DualSenseColors.PsBlue,
                                fontSize = 12.sp,
                            )
                        }
                    }
                    else -> Unit
                }

                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    FilterChip(
                        selected = state.selectedTransport == TransportKind.BLUETOOTH_RFCOMM,
                        onClick = { onIntent(ControllerIntent.SelectTransport(TransportKind.BLUETOOTH_RFCOMM)) },
                        label = { Text(s.btTab, fontSize = 12.sp) },
                        leadingIcon = { Icon(Icons.Rounded.Bluetooth, null, modifier = Modifier.size(16.dp)) },
                    )
                    FilterChip(
                        selected = state.selectedTransport == TransportKind.TCP_WIFI,
                        onClick = { onIntent(ControllerIntent.SelectTransport(TransportKind.TCP_WIFI)) },
                        label = { Text(s.tcpTab, fontSize = 12.sp) },
                        leadingIcon = { Icon(Icons.Rounded.Wifi, null, modifier = Modifier.size(16.dp)) },
                    )
                }

                if (state.selectedTransport == TransportKind.BLUETOOTH_RFCOMM) {
                    if (!state.hasBluetoothPermission) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(14.dp))
                                .background(DualSenseColors.ChassisSurface)
                                .padding(14.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = s.btPermNeeded,
                                    color = DualSenseColors.TextPrimary,
                                    fontSize = 12.sp,
                                    modifier = Modifier.weight(1f),
                                )
                                Button(onClick = onRequestBluetoothPermissions) {
                                    Text(s.grantPerm, fontSize = 12.sp)
                                }
                            }
                        }
                    } else if (!state.isBluetoothEnabled) {
                        Text(
                            text = s.btOffHint,
                            color = DualSenseColors.BlenderOrange,
                            fontSize = 12.sp,
                        )
                    } else {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = s.pairedDevicesHint,
                                color = DualSenseColors.TextSecondary,
                                fontSize = 11.sp,
                            )
                            IconButton(
                                onClick = { onIntent(ControllerIntent.RefreshPairedDevices) },
                                modifier = Modifier.size(28.dp),
                            ) {
                                Icon(Icons.Rounded.Refresh, "Refresh", tint = DualSenseColors.PsBlue)
                            }
                        }

                        if (state.pairedDevices.isEmpty()) {
                            Text(
                                text = s.noPairedDevices,
                                color = DualSenseColors.TextSecondary,
                                fontSize = 12.sp,
                            )
                        } else {
                            LazyColumn(
                                verticalArrangement = Arrangement.spacedBy(6.dp),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(max = 170.dp),
                            ) {
                                items(state.pairedDevices, key = { it.address }) { dev ->
                                    val isLast = dev.address == state.settings.lastBtAddress
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(12.dp))
                                            .background(DualSenseColors.ChassisSurface)
                                            .border(
                                                1.dp,
                                                if (dev.isComputerLikely || isLast) DualSenseColors.PsBlue.copy(alpha = 0.6f)
                                                else DualSenseColors.BorderSubtle,
                                                RoundedCornerShape(12.dp),
                                            )
                                            .clickable { onIntent(ControllerIntent.ConnectBluetooth(dev)) }
                                            .padding(horizontal = 12.dp, vertical = 10.dp),
                                    ) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                                        ) {
                                            Icon(
                                                imageVector = if (dev.isComputerLikely) Icons.Rounded.Computer else Icons.Rounded.Bluetooth,
                                                contentDescription = null,
                                                tint = if (dev.isComputerLikely) DualSenseColors.PsBlue else DualSenseColors.TextSecondary,
                                            )
                                            Column {
                                                Text(
                                                    text = dev.name + if (dev.isComputerLikely) s.pcBadge else "",
                                                    color = DualSenseColors.TextPrimary,
                                                    fontSize = 13.sp,
                                                    fontWeight = FontWeight.SemiBold,
                                                )
                                                Text(
                                                    text = dev.address,
                                                    color = DualSenseColors.TextSecondary,
                                                    fontSize = 10.sp,
                                                )
                                            }
                                        }
                                        Text(
                                            text = s.connectAction,
                                            color = DualSenseColors.PsBlue,
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.Bold,
                                        )
                                    }
                                }
                            }
                        }
                    }
                } else {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        OutlinedTextField(
                            value = tcpHost,
                            onValueChange = { tcpHost = it },
                            label = { Text(s.tcpHostLabel) },
                            singleLine = true,
                            modifier = Modifier.weight(1.8f),
                        )
                        OutlinedTextField(
                            value = tcpPortText,
                            onValueChange = { tcpPortText = it.filter(Char::isDigit).take(5) },
                            label = { Text(s.tcpPortLabel) },
                            singleLine = true,
                            modifier = Modifier.weight(0.7f),
                        )
                        Button(
                            onClick = {
                                val port = tcpPortText.toIntOrNull() ?: 19555
                                onIntent(ControllerIntent.ConnectTcp(tcpHost, port))
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = DualSenseColors.PsBlue),
                            modifier = Modifier.height(52.dp),
                        ) {
                            Text(s.connectAction, fontWeight = FontWeight.Bold)
                        }
                    }
                    Text(
                        text = s.tcpUsbTip,
                        color = DualSenseColors.TextSecondary,
                        fontSize = 10.sp,
                    )
                }
            }
        }
    }
}
