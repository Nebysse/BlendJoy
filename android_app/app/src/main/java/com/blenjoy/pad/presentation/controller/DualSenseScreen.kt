package com.blenjoy.pad.presentation.controller

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.blenjoy.pad.domain.model.ConnectionState
import com.blenjoy.pad.domain.model.DualSenseButton
import com.blenjoy.pad.presentation.connection.ConnectionDialog
import com.blenjoy.pad.presentation.controller.components.AnalogStick
import com.blenjoy.pad.presentation.controller.components.DPadCluster
import com.blenjoy.pad.presentation.controller.components.FaceButtonsCluster
import com.blenjoy.pad.presentation.controller.components.ShoulderTriggerCluster
import com.blenjoy.pad.presentation.controller.components.TelemetryTopBar
import com.blenjoy.pad.presentation.controller.components.TouchpadPanel
import com.blenjoy.pad.presentation.settings.SettingsDialog
import com.blenjoy.pad.presentation.theme.AppStrings
import com.blenjoy.pad.presentation.theme.DualSenseColors
import com.blenjoy.pad.presentation.theme.LocalAppStrings
import org.koin.androidx.compose.koinViewModel

@Composable
fun DualSenseScreen(
    viewModel: ControllerViewModel = koinViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    val btPermissions = rememberBluetoothPermissions()

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val allGranted = grants.values.all { it }
        viewModel.onIntent(ControllerIntent.OnBluetoothPermissionChanged(allGranted))
    }

    LaunchedEffect(Unit) {
        val granted = btPermissions.all { perm ->
            ContextCompat.checkSelfPermission(context, perm) == PackageManager.PERMISSION_GRANTED
        }
        viewModel.onIntent(ControllerIntent.OnBluetoothPermissionChanged(granted))
    }

    LaunchedEffect(Unit) {
        viewModel.effects.collect { eff ->
            when (eff) {
                is ControllerEffect.Toast -> {
                    Toast.makeText(context, eff.message, Toast.LENGTH_SHORT).show()
                }
            }
        }
    }

    val appStrings = AppStrings.forCode(state.settings.language)
    val accent = state.lightbarColor
    val input = state.input
    val hints = state.hud.hints
    val isConnected = state.connection is ConnectionState.Connected

    CompositionLocalProvider(LocalAppStrings provides appStrings) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.radialGradient(
                        colors = listOf(
                            accent.copy(alpha = 0.14f),
                            DualSenseColors.ChassisDark,
                            DualSenseColors.DeepVoid,
                        ),
                        radius = 1200f,
                    )
                )
                .padding(horizontal = 16.dp, vertical = 10.dp)
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.SpaceBetween,
            ) {
                // 1. Top Row: L2/L1 Shoulders | Telemetry, Gyro & Connect Bar | R1/R2 Shoulders
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    ShoulderTriggerCluster(
                        triggerLabel = "L2",
                        bumperLabel = "L1",
                        triggerValue = input.l2,
                        bumperPressed = input.isPressed(DualSenseButton.L1),
                        accentColor = accent,
                        triggerHint = hints["L2"] ?: hints["L2_CLICK"],
                        bumperHint = hints["L1"],
                        isRightSide = false,
                        onTriggerChanged = { viewModel.onIntent(ControllerIntent.SetL2(it)) },
                        onBumperChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.L1, it)) },
                    )

                    TelemetryTopBar(
                        connection = state.connection,
                        gyroEnabled = input.gyroEnabled,
                        accentColor = accent,
                        onOpenConnection = { viewModel.onIntent(ControllerIntent.SetConnectionSheetVisible(true)) },
                        onToggleGyro = { viewModel.onIntent(ControllerIntent.ToggleGyro) },
                        onRecenterGyro = { viewModel.onIntent(ControllerIntent.RecenterGyro) },
                        onOpenSettings = { viewModel.onIntent(ControllerIntent.SetSettingsSheetVisible(true)) },
                    )

                    ShoulderTriggerCluster(
                        triggerLabel = "R2",
                        bumperLabel = "R1",
                        triggerValue = input.r2,
                        bumperPressed = input.isPressed(DualSenseButton.R1),
                        accentColor = accent,
                        triggerHint = hints["R2"] ?: hints["R2_CLICK"],
                        bumperHint = hints["R1"],
                        isRightSide = true,
                        onTriggerChanged = { viewModel.onIntent(ControllerIntent.SetR2(it)) },
                        onBumperChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.R1, it)) },
                    )
                }

                // 2. Main DualSense Body: Left Zone | Center Touchpad & Deck | Right Zone
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                        .padding(top = 6.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        DPadCluster(
                            buttonsMask = input.buttonsMask,
                            accentColor = accent,
                            onDpadMaskChanged = { viewModel.onIntent(ControllerIntent.SetDpadMask(it)) },
                            modifier = Modifier.padding(bottom = 26.dp),
                        )
                        AnalogStick(
                            label = "LS",
                            clickLabel = "L3",
                            x = input.lx,
                            y = input.ly,
                            clickPressed = input.isPressed(DualSenseButton.L3),
                            accentColor = accent,
                            hint = hints["LX"] ?: hints["LY"] ?: hints["L3"],
                            onMove = { x, y -> viewModel.onIntent(ControllerIntent.SetLeftStick(x, y)) },
                            onClickChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.L3, it)) },
                            modifier = Modifier.padding(top = 34.dp),
                        )
                    }

                    Column(
                        modifier = Modifier
                            .width(230.dp)
                            .fillMaxHeight()
                            .padding(horizontal = 6.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.SpaceEvenly,
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            SystemPillButton(
                                label = appStrings.createBtn,
                                pressed = input.isPressed(DualSenseButton.CREATE),
                                accentColor = accent,
                                onPressedChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.CREATE, it)) },
                            )
                            SystemPillButton(
                                label = appStrings.optionsBtn,
                                pressed = input.isPressed(DualSenseButton.OPTIONS),
                                accentColor = accent,
                                onPressedChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.OPTIONS, it)) },
                            )
                        }

                        TouchpadPanel(
                            touchX = input.touchX,
                            touchY = input.touchY,
                            touchActive = input.touchActive,
                            clickPressed = input.isPressed(DualSenseButton.TOUCHPAD_CLICK),
                            gyroEnabled = input.gyroEnabled,
                            orientPitch = input.orientPitch,
                            orientYaw = input.orientYaw,
                            orientRoll = input.orientRoll,
                            lightbarColor = accent,
                            hud = state.hud,
                            isConnected = isConnected,
                            onTouchChanged = { tx, ty, fingers ->
                                viewModel.onIntent(ControllerIntent.SetTouchpad(tx, ty, fingers))
                            },
                            onClickChanged = {
                                viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.TOUCHPAD_CLICK, it))
                            },
                        )

                        Row(
                            horizontalArrangement = Arrangement.spacedBy(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(
                                contentAlignment = Alignment.Center,
                                modifier = Modifier
                                    .size(44.dp)
                                    .clip(CircleShape)
                                    .background(
                                        if (input.isPressed(DualSenseButton.PS_HOME)) accent.copy(alpha = 0.35f)
                                        else DualSenseColors.ChassisSurface
                                    )
                                    .border(
                                        1.5.dp,
                                        if (input.isPressed(DualSenseButton.PS_HOME)) accent else accent.copy(alpha = 0.55f),
                                        CircleShape,
                                    )
                                    .pointerInput(Unit) {
                                        awaitPointerEventScope {
                                            while (true) {
                                                val ev = awaitPointerEvent(PointerEventPass.Main)
                                                val down = ev.changes.any { it.pressed }
                                                viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.PS_HOME, down))
                                                ev.changes.forEach { if (it.pressed) it.consume() }
                                            }
                                        }
                                    }
                            ) {
                                Text(
                                    text = "PS",
                                    color = if (input.isPressed(DualSenseButton.PS_HOME)) Color.White else accent,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.Black,
                                )
                            }

                            SystemPillButton(
                                label = appStrings.muteBtn,
                                pressed = input.isPressed(DualSenseButton.MUTE),
                                accentColor = DualSenseColors.BlenderOrange,
                                onPressedChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.MUTE, it)) },
                            )
                        }
                    }

                    Row(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        AnalogStick(
                            label = "RS",
                            clickLabel = "R3",
                            x = input.rx,
                            y = input.ry,
                            clickPressed = input.isPressed(DualSenseButton.R3),
                            accentColor = accent,
                            hint = hints["RX"] ?: hints["RY"] ?: hints["R3"],
                            onMove = { x, y -> viewModel.onIntent(ControllerIntent.SetRightStick(x, y)) },
                            onClickChanged = { viewModel.onIntent(ControllerIntent.SetButton(DualSenseButton.R3, it)) },
                            modifier = Modifier.padding(top = 34.dp),
                        )
                        FaceButtonsCluster(
                            buttonsMask = input.buttonsMask,
                            hints = hints,
                            onButtonChanged = { btn, down ->
                                viewModel.onIntent(ControllerIntent.SetButton(btn, down))
                            },
                            modifier = Modifier.padding(bottom = 18.dp),
                        )
                    }
                }

                Spacer(modifier = Modifier.height(2.dp))
            }
        }

        if (state.showConnectionSheet) {
            ConnectionDialog(
                state = state,
                onIntent = viewModel::onIntent,
                onRequestBluetoothPermissions = { permissionLauncher.launch(btPermissions) },
            )
        }

        if (state.showSettingsSheet) {
            SettingsDialog(
                state = state,
                onIntent = viewModel::onIntent,
            )
        }
    }
}

@Composable
private fun SystemPillButton(
    label: String,
    pressed: Boolean,
    accentColor: Color,
    onPressedChanged: (Boolean) -> Unit,
) {
    val shape = RoundedCornerShape(10.dp)
    Box(
        contentAlignment = Alignment.Center,
        modifier = Modifier
            .clip(shape)
            .background(if (pressed) accentColor.copy(alpha = 0.3f) else DualSenseColors.ChassisSurface)
            .border(1.dp, if (pressed) accentColor else DualSenseColors.BorderSubtle, shape)
            .pointerInput(label) {
                awaitPointerEventScope {
                    while (true) {
                        val ev = awaitPointerEvent(PointerEventPass.Main)
                        val down = ev.changes.any { it.pressed }
                        onPressedChanged(down)
                        ev.changes.forEach { if (it.pressed) it.consume() }
                    }
                }
            }
            .padding(horizontal = 11.dp, vertical = 5.dp),
    ) {
        Text(
            text = label,
            color = if (pressed) Color.White else DualSenseColors.TextSecondary,
            fontSize = 9.sp,
            fontWeight = FontWeight.Bold,
        )
    }
}

private fun rememberBluetoothPermissions(): Array<String> =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        arrayOf(
            Manifest.permission.BLUETOOTH_CONNECT,
            Manifest.permission.BLUETOOTH_SCAN,
        )
    } else {
        arrayOf(
            Manifest.permission.BLUETOOTH,
            Manifest.permission.BLUETOOTH_ADMIN,
        )
    }
