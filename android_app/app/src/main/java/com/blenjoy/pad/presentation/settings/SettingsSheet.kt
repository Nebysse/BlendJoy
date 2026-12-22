package com.blenjoy.pad.presentation.settings

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.blenjoy.pad.presentation.controller.ControllerIntent
import com.blenjoy.pad.presentation.controller.ControllerUiState
import com.blenjoy.pad.presentation.theme.DualSenseColors
import com.blenjoy.pad.presentation.theme.LocalAppStrings
import java.util.Locale

@Composable
fun SettingsDialog(
    state: ControllerUiState,
    onIntent: (ControllerIntent) -> Unit,
) {
    val s = LocalAppStrings.current
    val cfg = state.settings
    val inp = state.input

    Dialog(
        onDismissRequest = { onIntent(ControllerIntent.SetSettingsSheetVisible(false)) },
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            color = DualSenseColors.ChassisDark,
            shape = RoundedCornerShape(22.dp),
            modifier = Modifier
                .fillMaxWidth(0.74f)
                .border(1.dp, DualSenseColors.BorderSubtle, RoundedCornerShape(22.dp)),
        ) {
            Column(
                modifier = Modifier
                    .padding(18.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = s.settingsTitle,
                        color = DualSenseColors.TextPrimary,
                        fontSize = 17.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    IconButton(onClick = { onIntent(ControllerIntent.SetSettingsSheetVisible(false)) }) {
                        Icon(Icons.Rounded.Close, "Close", tint = DualSenseColors.TextSecondary)
                    }
                }

                // Language switcher
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(s.languageLabel, color = DualSenseColors.TextPrimary, fontSize = 13.sp)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(
                            selected = cfg.language != "en",
                            onClick = { onIntent(ControllerIntent.UpdateSettings { it.copy(language = "zh") }) },
                            label = { Text("简体中文", fontSize = 11.sp) },
                        )
                        FilterChip(
                            selected = cfg.language == "en",
                            onClick = { onIntent(ControllerIntent.UpdateSettings { it.copy(language = "en") }) },
                            label = { Text("English", fontSize = 11.sp) },
                        )
                    }
                }

                // Send rate selector
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(s.sendRateLabel, color = DualSenseColors.TextPrimary, fontSize = 13.sp)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(60, 90, 120).forEach { hz ->
                            FilterChip(
                                selected = cfg.sendRateHz == hz,
                                onClick = { onIntent(ControllerIntent.UpdateSettings { it.copy(sendRateHz = hz) }) },
                                label = { Text("$hz Hz", fontSize = 11.sp) },
                            )
                        }
                    }
                }

                // Stick deadzone
                Column {
                    Text(
                        text = "${s.deadzoneLabel}: ${(cfg.stickDeadzone * 100).toInt()}%",
                        color = DualSenseColors.TextPrimary,
                        fontSize = 13.sp,
                    )
                    Slider(
                        value = cfg.stickDeadzone,
                        onValueChange = { v -> onIntent(ControllerIntent.UpdateSettings { it.copy(stickDeadzone = v) }) },
                        valueRange = 0f..0.25f,
                    )
                }

                // Gyro sensitivity
                Column {
                    Text(
                        text = String.format(Locale.US, "%s: %.2fx", s.gyroSensLabel, cfg.gyroSensitivity),
                        color = DualSenseColors.TextPrimary,
                        fontSize = 13.sp,
                    )
                    Slider(
                        value = cfg.gyroSensitivity,
                        onValueChange = { v -> onIntent(ControllerIntent.UpdateSettings { it.copy(gyroSensitivity = v) }) },
                        valueRange = 0.25f..3.0f,
                    )
                }

                // Haptics toggles
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(s.localHapticsLabel, color = DualSenseColors.TextPrimary, fontSize = 13.sp)
                    Switch(
                        checked = cfg.localTactileHaptics,
                        onCheckedChange = { on -> onIntent(ControllerIntent.UpdateSettings { it.copy(localTactileHaptics = on) }) },
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(s.remoteHapticsLabel, color = DualSenseColors.TextPrimary, fontSize = 13.sp)
                    Switch(
                        checked = cfg.remoteBlenderHaptics,
                        onCheckedChange = { on -> onIntent(ControllerIntent.UpdateSettings { it.copy(remoteBlenderHaptics = on) }) },
                    )
                }

                HorizontalDivider(color = DualSenseColors.BorderSubtle)

                Text(
                    text = if (inp.gyroEnabled) {
                        String.format(
                            Locale.US,
                            "%s: P:%+.1f° Y:%+.1f° R:%+.1f° | ω:(%+.2f,%+.2f,%+.2f)",
                            s.gyroZeroHint,
                            inp.orientPitch, inp.orientYaw, inp.orientRoll,
                            inp.gyroX, inp.gyroY, inp.gyroZ,
                        )
                    } else {
                        s.gyroStatusOff
                    },
                    color = DualSenseColors.PsBlue,
                    fontSize = 11.sp,
                    fontFamily = FontFamily.Monospace,
                )

                Text(
                    text = String.format(
                        Locale.US,
                        "%s: %d | LS(%.2f,%.2f) RS(%.2f,%.2f) L2:%.2f R2:%.2f Mask:0x%05X",
                        s.txFramesLabel, state.packetsSent, inp.lx, inp.ly, inp.rx, inp.ry, inp.l2, inp.r2, inp.buttonsMask,
                    ),
                    color = DualSenseColors.TextSecondary,
                    fontSize = 10.sp,
                    fontFamily = FontFamily.Monospace,
                )
            }
        }
    }
}
