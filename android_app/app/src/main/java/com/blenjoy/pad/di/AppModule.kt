package com.blenjoy.pad.di

import com.blenjoy.pad.data.bluetooth.BluetoothRfcommTransport
import com.blenjoy.pad.data.haptic.DualSenseHapticEngine
import com.blenjoy.pad.data.network.TcpSocketTransport
import com.blenjoy.pad.data.sensor.MotionSensorSource
import com.blenjoy.pad.data.settings.SettingsRepository
import com.blenjoy.pad.presentation.controller.ControllerViewModel
import org.koin.android.ext.koin.androidContext
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val appModule = module {
    single { BluetoothRfcommTransport(androidContext()) }
    single { TcpSocketTransport() }
    single { MotionSensorSource(androidContext()) }
    single { DualSenseHapticEngine(androidContext()) }
    single { SettingsRepository(androidContext()) }

    viewModel {
        ControllerViewModel(
            context = androidContext(),
            btTransport = get(),
            tcpTransport = get(),
            motionSource = get(),
            hapticEngine = get(),
            settingsRepo = get(),
        )
    }
}
