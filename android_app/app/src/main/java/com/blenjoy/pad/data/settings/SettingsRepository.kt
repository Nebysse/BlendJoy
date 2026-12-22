package com.blenjoy.pad.data.settings

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.blenjoy.pad.domain.model.AppSettings
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.blenjoyDataStore: DataStore<Preferences> by preferencesDataStore(name = "blenjoy_settings")

class SettingsRepository(private val context: Context) {

    private object Keys {
        val LANGUAGE = stringPreferencesKey("language")
        val SEND_RATE_HZ = intPreferencesKey("send_rate_hz")
        val DEADZONE = floatPreferencesKey("stick_deadzone")
        val GYRO_SENS = floatPreferencesKey("gyro_sensitivity")
        val LOCAL_HAPTICS = booleanPreferencesKey("local_haptics")
        val REMOTE_HAPTICS = booleanPreferencesKey("remote_haptics")
        val LAST_BT_ADDR = stringPreferencesKey("last_bt_addr")
        val LAST_BT_NAME = stringPreferencesKey("last_bt_name")
        val LAST_TCP_HOST = stringPreferencesKey("last_tcp_host")
        val LAST_TCP_PORT = intPreferencesKey("last_tcp_port")
    }

    val settings: Flow<AppSettings> = context.blenjoyDataStore.data.map { p ->
        AppSettings(
            language = p[Keys.LANGUAGE] ?: "zh",
            sendRateHz = p[Keys.SEND_RATE_HZ] ?: 60,
            stickDeadzone = p[Keys.DEADZONE] ?: 0.06f,
            gyroSensitivity = p[Keys.GYRO_SENS] ?: 1.0f,
            localTactileHaptics = p[Keys.LOCAL_HAPTICS] ?: true,
            remoteBlenderHaptics = p[Keys.REMOTE_HAPTICS] ?: true,
            lastBtAddress = p[Keys.LAST_BT_ADDR] ?: "",
            lastBtName = p[Keys.LAST_BT_NAME] ?: "",
            lastTcpHost = p[Keys.LAST_TCP_HOST] ?: "127.0.0.1",
            lastTcpPort = p[Keys.LAST_TCP_PORT] ?: 19555,
        )
    }

    suspend fun update(transform: (AppSettings) -> AppSettings) {
        context.blenjoyDataStore.edit { p ->
            val current = AppSettings(
                language = p[Keys.LANGUAGE] ?: "zh",
                sendRateHz = p[Keys.SEND_RATE_HZ] ?: 60,
                stickDeadzone = p[Keys.DEADZONE] ?: 0.06f,
                gyroSensitivity = p[Keys.GYRO_SENS] ?: 1.0f,
                localTactileHaptics = p[Keys.LOCAL_HAPTICS] ?: true,
                remoteBlenderHaptics = p[Keys.REMOTE_HAPTICS] ?: true,
                lastBtAddress = p[Keys.LAST_BT_ADDR] ?: "",
                lastBtName = p[Keys.LAST_BT_NAME] ?: "",
                lastTcpHost = p[Keys.LAST_TCP_HOST] ?: "127.0.0.1",
                lastTcpPort = p[Keys.LAST_TCP_PORT] ?: 19555,
            )
            val next = transform(current)
            p[Keys.LANGUAGE] = next.language
            p[Keys.SEND_RATE_HZ] = next.sendRateHz
            p[Keys.DEADZONE] = next.stickDeadzone
            p[Keys.GYRO_SENS] = next.gyroSensitivity
            p[Keys.LOCAL_HAPTICS] = next.localTactileHaptics
            p[Keys.REMOTE_HAPTICS] = next.remoteBlenderHaptics
            p[Keys.LAST_BT_ADDR] = next.lastBtAddress
            p[Keys.LAST_BT_NAME] = next.lastBtName
            p[Keys.LAST_TCP_HOST] = next.lastTcpHost
            p[Keys.LAST_TCP_PORT] = next.lastTcpPort
        }
    }
}
