/*
 * BlenJoy Native Bluetooth RFCOMM & TCP DLL (Windows C11)
 *
 * Bridges an Android PS5-style controller app to Blender via:
 *   1. Native Windows Classic Bluetooth RFCOMM + SDP Service Publication
 *      (UUID: 8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21)
 *   2. Optional TCP stream socket (Wi-Fi LAN / adb reverse / automated tests)
 *
 * Runs a dedicated zero-GIL background I/O thread with SRWLOCK synchronization
 * and exposes a flat C ABI consumed by Blender via ctypes.
 */

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif

#include <winsock2.h>
#include <ws2tcpip.h>
#include <ws2bth.h>
#include <bluetoothapis.h>
#include <windows.h>
#include <process.h>

#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "blenjoy_api.h"

/* BlenJoy 128-bit Bluetooth Service Class UUID:
 * 8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21 */
static const GUID BLENJOY_SERVICE_GUID = {
    0x8b4c9e20u,
    0x6f3au,
    0x4b11u,
    { 0x9du, 0x2eu, 0x7au, 0x5cu, 0x1fu, 0x0eu, 0x3bu, 0x21u }
};

#define BJ_EVENT_QUEUE_CAP   256u
#define BJ_RX_RING_CAP       8192u
#define BJ_DEFAULT_DEADZONE  0.08f
#define BJ_DEFAULT_DTAP_MS   280u

typedef struct BJContext {
    bool initialized;
    bool wsa_started;

    SRWLOCK state_lock;
    SRWLOCK tx_lock;

    /* Configuration */
    float    stick_deadzone;
    uint32_t double_tap_ms;

    /* Server state */
    volatile LONG running;
    volatile LONG stop_requested;
    int      transport_mode;
    HANDLE   worker_thread;

    SOCKET   bt_listen;
    int      bt_channel;
    bool     sdp_registered;
    WSAQUERYSETW sdp_qs;
    CSADDR_INFO  sdp_csaddr;
    SOCKADDR_BTH sdp_local_sa;
    WCHAR    sdp_service_name[128];
    WCHAR    sdp_comment[128];
    GUID     sdp_guid;

    SOCKET   tcp_listen;
    uint16_t tcp_port;

    SOCKET   client_sock;
    bool     client_connected;
    bool     client_is_bt;

    /* Controller & event ring buffer */
    BJControllerState state;
    uint64_t last_press_time[BJ_BTN_COUNT];

    BJInputEvent events[BJ_EVENT_QUEUE_CAP];
    uint32_t     event_head;
    uint32_t     event_tail;
    uint32_t     event_count;

    /* Stats & telemetry */
    uint64_t packets_rx;
    uint64_t packets_tx;
    uint64_t crc_errors;
    uint64_t rate_window_start_ms;
    uint64_t rate_window_packets;
    float    packets_per_sec;
    uint16_t tx_seq;

    char local_bt_name[64];
    char local_bt_addr[32];
    char client_name[64];
    char client_addr[64];
    char last_error[256];

    /* Stream reassembly buffer (worker-thread owned) */
    uint8_t rx_buf[BJ_RX_RING_CAP];
    size_t  rx_len;
} BJContext;

static BJContext g_ctx;

/* -------------------------------------------------------------------------- */
/* Helpers                                                                    */
/* -------------------------------------------------------------------------- */

static uint64_t bj_now_ms(void) {
    return (uint64_t)GetTickCount64();
}

static void bj_set_error_locked(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(g_ctx.last_error, sizeof(g_ctx.last_error), fmt, ap);
    va_end(ap);
    g_ctx.last_error[sizeof(g_ctx.last_error) - 1] = '\0';
}

static void bj_set_error(const char* fmt, ...) {
    char tmp[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(tmp, sizeof(tmp), fmt, ap);
    va_end(ap);
    tmp[sizeof(tmp) - 1] = '\0';

    AcquireSRWLockExclusive(&g_ctx.state_lock);
    memcpy(g_ctx.last_error, tmp, sizeof(g_ctx.last_error));
    ReleaseSRWLockExclusive(&g_ctx.state_lock);
}

static void bj_push_event_locked(uint32_t kind, uint32_t button_bit, uint64_t ts_ms) {
    if (g_ctx.event_count >= BJ_EVENT_QUEUE_CAP) {
        /* Drop oldest to keep latest events fresh */
        g_ctx.event_head = (g_ctx.event_head + 1u) % BJ_EVENT_QUEUE_CAP;
        g_ctx.event_count--;
    }
    BJInputEvent* ev = &g_ctx.events[g_ctx.event_tail];
    ev->kind = kind;
    ev->button_bit = button_bit;
    ev->timestamp_ms = ts_ms;
    g_ctx.event_tail = (g_ctx.event_tail + 1u) % BJ_EVENT_QUEUE_CAP;
    g_ctx.event_count++;
}

static void bj_apply_radial_deadzone(float raw_x, float raw_y, float dz, float* out_x, float* out_y) {
    if (dz < 0.0f) dz = 0.0f;
    if (dz > 0.85f) dz = 0.85f;
    const float mag = sqrtf(raw_x * raw_x + raw_y * raw_y);
    if (mag <= dz || mag < 1e-6f) {
        *out_x = 0.0f;
        *out_y = 0.0f;
        return;
    }
    const float clamped = (mag > 1.0f) ? 1.0f : mag;
    const float scaled = (clamped - dz) / (1.0f - dz);
    const float factor = scaled / mag;
    *out_x = raw_x * factor;
    *out_y = raw_y * factor;
}

static float bj_clampf(float v, float lo, float hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static void bj_format_bt_addr(BTH_ADDR addr, char* out, size_t out_size) {
    snprintf(
        out, out_size,
        "%02X:%02X:%02X:%02X:%02X:%02X",
        (unsigned)((addr >> 40) & 0xFFu),
        (unsigned)((addr >> 32) & 0xFFu),
        (unsigned)((addr >> 24) & 0xFFu),
        (unsigned)((addr >> 16) & 0xFFu),
        (unsigned)((addr >> 8)  & 0xFFu),
        (unsigned)(addr & 0xFFu)
    );
}

static void bj_query_local_bt_radio(void) {
    BLUETOOTH_FIND_RADIO_PARAMS params;
    memset(&params, 0, sizeof(params));
    params.dwSize = sizeof(params);

    HANDLE hRadio = NULL;
    HBLUETOOTH_RADIO_FIND hFind = BluetoothFindFirstRadio(&params, &hRadio);
    if (!hFind) {
        AcquireSRWLockExclusive(&g_ctx.state_lock);
        snprintf(g_ctx.local_bt_name, sizeof(g_ctx.local_bt_name), "No Bluetooth Radio");
        g_ctx.local_bt_addr[0] = '\0';
        ReleaseSRWLockExclusive(&g_ctx.state_lock);
        return;
    }

    BLUETOOTH_RADIO_INFO info;
    memset(&info, 0, sizeof(info));
    info.dwSize = sizeof(info);
    if (BluetoothGetRadioInfo(hRadio, &info) == ERROR_SUCCESS) {
        char utf8_name[64];
        memset(utf8_name, 0, sizeof(utf8_name));
        WideCharToMultiByte(
            CP_UTF8, 0, info.szName, -1,
            utf8_name, (int)sizeof(utf8_name) - 1, NULL, NULL
        );

        char addr_str[32];
        snprintf(
            addr_str, sizeof(addr_str),
            "%02X:%02X:%02X:%02X:%02X:%02X",
            (unsigned)info.address.rgBytes[5],
            (unsigned)info.address.rgBytes[4],
            (unsigned)info.address.rgBytes[3],
            (unsigned)info.address.rgBytes[2],
            (unsigned)info.address.rgBytes[1],
            (unsigned)info.address.rgBytes[0]
        );

        AcquireSRWLockExclusive(&g_ctx.state_lock);
        snprintf(g_ctx.local_bt_name, sizeof(g_ctx.local_bt_name), "%s", utf8_name);
        snprintf(g_ctx.local_bt_addr, sizeof(g_ctx.local_bt_addr), "%s", addr_str);
        ReleaseSRWLockExclusive(&g_ctx.state_lock);
    }

    CloseHandle(hRadio);
    BluetoothFindRadioClose(hFind);
}

/* Reliable framed transmit over active client socket */
static int bj_send_packet_internal(uint8_t msg_type, const void* payload, uint16_t payload_len) {
    uint8_t frame[BJ_MAX_FRAME_SIZE];

    AcquireSRWLockExclusive(&g_ctx.tx_lock);

    SOCKET sock = g_ctx.client_sock;
    if (sock == INVALID_SOCKET || !g_ctx.client_connected) {
        ReleaseSRWLockExclusive(&g_ctx.tx_lock);
        return -2; /* Not connected */
    }

    const uint16_t seq = ++g_ctx.tx_seq;
    const size_t total = bj_encode_frame(frame, sizeof(frame), msg_type, seq, payload, payload_len);
    if (total == 0) {
        ReleaseSRWLockExclusive(&g_ctx.tx_lock);
        return -3;
    }

    size_t sent = 0;
    while (sent < total) {
        int n = send(sock, (const char*)(frame + sent), (int)(total - sent), 0);
        if (n == SOCKET_ERROR) {
            int err = WSAGetLastError();
            if (err == WSAEWOULDBLOCK) {
                Sleep(1);
                continue;
            }
            ReleaseSRWLockExclusive(&g_ctx.tx_lock);
            bj_set_error("send() failed with WSA error %d", err);
            return -4;
        }
        if (n == 0) {
            ReleaseSRWLockExclusive(&g_ctx.tx_lock);
            return -5;
        }
        sent += (size_t)n;
    }

    ReleaseSRWLockExclusive(&g_ctx.tx_lock);

    AcquireSRWLockExclusive(&g_ctx.state_lock);
    g_ctx.packets_tx++;
    ReleaseSRWLockExclusive(&g_ctx.state_lock);
    return 0;
}

/* -------------------------------------------------------------------------- */
/* Input state application & edge detection                                   */
/* -------------------------------------------------------------------------- */

static void bj_apply_wire_input(const BJWireInputState* w, uint16_t seq, bool mark_connected) {
    const uint64_t now = bj_now_ms();

    AcquireSRWLockExclusive(&g_ctx.state_lock);

    const uint32_t prev_btn = g_ctx.state.buttons;
    const uint32_t curr_btn = w->buttons;

    g_ctx.state.prev_buttons = prev_btn;
    g_ctx.state.buttons = curr_btn;

    const float raw_lx = bj_clampf((float)w->lx / 32767.0f, -1.0f, 1.0f);
    const float raw_ly = bj_clampf((float)w->ly / 32767.0f, -1.0f, 1.0f);
    const float raw_rx = bj_clampf((float)w->rx / 32767.0f, -1.0f, 1.0f);
    const float raw_ry = bj_clampf((float)w->ry / 32767.0f, -1.0f, 1.0f);

    bj_apply_radial_deadzone(raw_lx, raw_ly, g_ctx.stick_deadzone, &g_ctx.state.lx, &g_ctx.state.ly);
    bj_apply_radial_deadzone(raw_rx, raw_ry, g_ctx.stick_deadzone, &g_ctx.state.rx, &g_ctx.state.ry);

    g_ctx.state.l2 = bj_clampf((float)w->l2 / 65535.0f, 0.0f, 1.0f);
    g_ctx.state.r2 = bj_clampf((float)w->r2 / 65535.0f, 0.0f, 1.0f);

    g_ctx.state.touch_x = bj_clampf((float)w->touch_x / 32767.0f, -1.0f, 1.0f);
    g_ctx.state.touch_y = bj_clampf((float)w->touch_y / 32767.0f, -1.0f, 1.0f);
    g_ctx.state.touch_active = w->touch_active;
    g_ctx.state.gyro_active = (w->flags & BJ_FLAG_GYRO_ACTIVE) ? 1u : 0u;
    g_ctx.state.battery_pct = (w->battery_pct <= 100u) ? w->battery_pct : 100u;
    if (mark_connected) {
        g_ctx.state.connected = 1u;
    }

    /* gyro int16: +-32767 maps to +-5.0 rad/s; accel int16: milli-g */
    g_ctx.state.gyro_x = ((float)w->gyro_x / 32767.0f) * 5.0f;
    g_ctx.state.gyro_y = ((float)w->gyro_y / 32767.0f) * 5.0f;
    g_ctx.state.gyro_z = ((float)w->gyro_z / 32767.0f) * 5.0f;

    g_ctx.state.accel_x = (float)w->accel_x / 1000.0f;
    g_ctx.state.accel_y = (float)w->accel_y / 1000.0f;
    g_ctx.state.accel_z = (float)w->accel_z / 1000.0f;

    /* 3D orientation Euler angles: centi-degrees -> degrees (-180..+180) */
    g_ctx.state.orient_pitch = (float)w->orient_pitch / 100.0f;
    g_ctx.state.orient_yaw   = (float)w->orient_yaw / 100.0f;
    g_ctx.state.orient_roll  = (float)w->orient_roll / 100.0f;

    g_ctx.state.seq = (uint32_t)seq;
    g_ctx.state.timestamp_ms = w->timestamp_ms;
    g_ctx.state.host_rx_time_ms = now;

    /* Edge detection for all 19 buttons */
    const uint32_t changed = prev_btn ^ curr_btn;
    if (changed != 0u) {
        for (uint32_t bit = 0; bit < BJ_BTN_COUNT; ++bit) {
            const uint32_t mask = BJ_BTN_MASK(bit);
            if ((changed & mask) == 0u) continue;

            if ((curr_btn & mask) != 0u) {
                bj_push_event_locked(BJ_EVENT_PRESS, bit, now);
                if (g_ctx.last_press_time[bit] != 0u &&
                    (now - g_ctx.last_press_time[bit]) <= (uint64_t)g_ctx.double_tap_ms) {
                    bj_push_event_locked(BJ_EVENT_DOUBLE_TAP, bit, now);
                    g_ctx.last_press_time[bit] = 0u;
                } else {
                    g_ctx.last_press_time[bit] = now;
                }
            } else {
                bj_push_event_locked(BJ_EVENT_RELEASE, bit, now);
            }
        }
    }

    /* Update packet rate telemetry */
    g_ctx.packets_rx++;
    g_ctx.rate_window_packets++;
    if (g_ctx.rate_window_start_ms == 0u) {
        g_ctx.rate_window_start_ms = now;
    } else if ((now - g_ctx.rate_window_start_ms) >= 500u) {
        const double elapsed_s = (double)(now - g_ctx.rate_window_start_ms) / 1000.0;
        if (elapsed_s > 0.0) {
            g_ctx.packets_per_sec = (float)((double)g_ctx.rate_window_packets / elapsed_s);
        }
        g_ctx.rate_window_start_ms = now;
        g_ctx.rate_window_packets = 0u;
    }

    ReleaseSRWLockExclusive(&g_ctx.state_lock);
}

/* Minimal JSON string field extractor for MSG_HELLO (e.g. "device":"Pixel 9") */
static void bj_extract_json_string(const char* json, size_t len, const char* key, char* out, size_t out_cap) {
    if (!json || !key || !out || out_cap == 0) return;
    char pattern[64];
    snprintf(pattern, sizeof(pattern), "\"%s\"", key);

    /* Ensure null-terminated temporary copy */
    char buf[512];
    const size_t copy_len = (len < sizeof(buf) - 1) ? len : (sizeof(buf) - 1);
    memcpy(buf, json, copy_len);
    buf[copy_len] = '\0';

    const char* p = strstr(buf, pattern);
    if (!p) return;
    p += strlen(pattern);
    while (*p == ' ' || *p == '\t' || *p == ':') p++;
    if (*p != '"') return;
    p++;

    size_t i = 0;
    while (*p && *p != '"' && i + 1 < out_cap) {
        if (*p == '\\' && *(p + 1) != '\0') {
            p++;
        }
        out[i++] = *p++;
    }
    out[i] = '\0';
}

static void bj_handle_frame(uint8_t msg_type, uint16_t seq, const uint8_t* payload, uint16_t payload_len) {
    switch (msg_type) {
        case BJ_MSG_INPUT_STATE: {
            if (payload_len == sizeof(BJWireInputState)) {
                BJWireInputState wire;
                memcpy(&wire, payload, sizeof(wire));
                bj_apply_wire_input(&wire, seq, true);
            }
            break;
        }
        case BJ_MSG_HELLO: {
            char dev_name[64];
            memset(dev_name, 0, sizeof(dev_name));
            bj_extract_json_string((const char*)payload, payload_len, "device", dev_name, sizeof(dev_name));
            AcquireSRWLockExclusive(&g_ctx.state_lock);
            if (dev_name[0] != '\0') {
                snprintf(g_ctx.client_name, sizeof(g_ctx.client_name), "%s", dev_name);
            }
            g_ctx.packets_rx++;
            ReleaseSRWLockExclusive(&g_ctx.state_lock);
            break;
        }
        case BJ_MSG_PING: {
            if (payload_len == 4u) {
                bj_send_packet_internal(BJ_MSG_PONG, payload, 4u);
            }
            AcquireSRWLockExclusive(&g_ctx.state_lock);
            g_ctx.packets_rx++;
            ReleaseSRWLockExclusive(&g_ctx.state_lock);
            break;
        }
        default:
            break;
    }
}

static void bj_process_rx_buffer(void) {
    size_t offset = 0;
    while (g_ctx.rx_len - offset >= (size_t)BJ_HEADER_SIZE) {
        /* Scan for magic 'B', 'J' */
        if (g_ctx.rx_buf[offset] != BJ_MAGIC_0 || g_ctx.rx_buf[offset + 1] != BJ_MAGIC_1) {
            offset++;
            continue;
        }

        const uint8_t version = g_ctx.rx_buf[offset + 2];
        const uint8_t msg_type = g_ctx.rx_buf[offset + 3];
        const uint16_t seq = (uint16_t)g_ctx.rx_buf[offset + 4] |
                             ((uint16_t)g_ctx.rx_buf[offset + 5] << 8);
        const uint16_t payload_len = (uint16_t)g_ctx.rx_buf[offset + 6] |
                                     ((uint16_t)g_ctx.rx_buf[offset + 7] << 8);

        if (version != BJ_PROTOCOL_VERSION || payload_len > BJ_MAX_PAYLOAD_SIZE) {
            AcquireSRWLockExclusive(&g_ctx.state_lock);
            g_ctx.crc_errors++;
            ReleaseSRWLockExclusive(&g_ctx.state_lock);
            offset++;
            continue;
        }

        const size_t frame_len = (size_t)BJ_HEADER_SIZE + (size_t)payload_len + (size_t)BJ_CRC_SIZE;
        if (g_ctx.rx_len - offset < frame_len) {
            /* Wait for more bytes */
            break;
        }

        const uint16_t expected_crc = bj_crc16_ccitt(
            &g_ctx.rx_buf[offset],
            (size_t)BJ_HEADER_SIZE + (size_t)payload_len
        );
        const uint16_t actual_crc = (uint16_t)g_ctx.rx_buf[offset + BJ_HEADER_SIZE + payload_len] |
                                    ((uint16_t)g_ctx.rx_buf[offset + BJ_HEADER_SIZE + payload_len + 1] << 8);

        if (expected_crc != actual_crc) {
            AcquireSRWLockExclusive(&g_ctx.state_lock);
            g_ctx.crc_errors++;
            ReleaseSRWLockExclusive(&g_ctx.state_lock);
            offset++;
            continue;
        }

        bj_handle_frame(msg_type, seq, &g_ctx.rx_buf[offset + BJ_HEADER_SIZE], payload_len);
        offset += frame_len;
    }

    if (offset > 0) {
        const size_t remaining = g_ctx.rx_len - offset;
        if (remaining > 0) {
            memmove(g_ctx.rx_buf, g_ctx.rx_buf + offset, remaining);
        }
        g_ctx.rx_len = remaining;
    }
}

/* -------------------------------------------------------------------------- */
/* Socket setup & worker thread                                               */
/* -------------------------------------------------------------------------- */

static void bj_disconnect_client(void) {
    AcquireSRWLockExclusive(&g_ctx.tx_lock);
    SOCKET s = g_ctx.client_sock;
    g_ctx.client_sock = INVALID_SOCKET;
    const bool was_connected = g_ctx.client_connected;
    g_ctx.client_connected = false;
    g_ctx.client_is_bt = false;
    ReleaseSRWLockExclusive(&g_ctx.tx_lock);

    if (s != INVALID_SOCKET) {
        shutdown(s, SD_BOTH);
        closesocket(s);
    }

    g_ctx.rx_len = 0;

    if (was_connected) {
        const uint64_t now = bj_now_ms();
        AcquireSRWLockExclusive(&g_ctx.state_lock);
        /* Release any stuck buttons safely on disconnect */
        const uint32_t stuck = g_ctx.state.buttons;
        for (uint32_t bit = 0; bit < BJ_BTN_COUNT; ++bit) {
            if (stuck & BJ_BTN_MASK(bit)) {
                bj_push_event_locked(BJ_EVENT_RELEASE, bit, now);
            }
        }
        g_ctx.state.prev_buttons = stuck;
        g_ctx.state.buttons = 0u;
        g_ctx.state.lx = g_ctx.state.ly = 0.0f;
        g_ctx.state.rx = g_ctx.state.ry = 0.0f;
        g_ctx.state.l2 = g_ctx.state.r2 = 0.0f;
        g_ctx.state.touch_active = 0u;
        g_ctx.state.connected = 0u;
        g_ctx.packets_per_sec = 0.0f;
        g_ctx.client_name[0] = '\0';
        g_ctx.client_addr[0] = '\0';
        bj_push_event_locked(BJ_EVENT_DISCONNECTED, 0xFFFFFFFFu, now);
        ReleaseSRWLockExclusive(&g_ctx.state_lock);
    }
}

static void bj_accept_client(SOCKET new_sock, bool is_bt, const char* addr_str) {
    /* Replace any existing client cleanly */
    bj_disconnect_client();

    /* Set non-blocking? Keep blocking for sends, use select() for reads, enable TCP_NODELAY for TCP */
    if (!is_bt) {
        int one = 1;
        setsockopt(new_sock, IPPROTO_TCP, TCP_NODELAY, (const char*)&one, sizeof(one));
    }

    AcquireSRWLockExclusive(&g_ctx.tx_lock);
    g_ctx.client_sock = new_sock;
    g_ctx.client_connected = true;
    g_ctx.client_is_bt = is_bt;
    ReleaseSRWLockExclusive(&g_ctx.tx_lock);

    const uint64_t now = bj_now_ms();
    AcquireSRWLockExclusive(&g_ctx.state_lock);
    g_ctx.state.connected = 1u;
    g_ctx.rate_window_start_ms = now;
    g_ctx.rate_window_packets = 0u;
    snprintf(g_ctx.client_addr, sizeof(g_ctx.client_addr), "%s", addr_str ? addr_str : "Unknown");
    snprintf(g_ctx.client_name, sizeof(g_ctx.client_name), "%s", is_bt ? "Bluetooth Phone" : "Wi-Fi/TCP Phone");
    bj_push_event_locked(BJ_EVENT_CONNECTED, 0xFFFFFFFFu, now);
    ReleaseSRWLockExclusive(&g_ctx.state_lock);
}

static void bj_try_accept_listeners(void) {
    /* Check Bluetooth RFCOMM listener (non-blocking) */
    if (g_ctx.bt_listen != INVALID_SOCKET) {
        SOCKADDR_BTH remote_bt;
        int len = (int)sizeof(remote_bt);
        SOCKET c = accept(g_ctx.bt_listen, (SOCKADDR*)&remote_bt, &len);
        if (c != INVALID_SOCKET) {
            char addr_str[64];
            bj_format_bt_addr(remote_bt.btAddr, addr_str, sizeof(addr_str));
            bj_accept_client(c, true, addr_str);
            return;
        }
    }

    /* Check TCP listener (non-blocking) */
    if (g_ctx.tcp_listen != INVALID_SOCKET) {
        struct sockaddr_in remote_ip;
        int len = (int)sizeof(remote_ip);
        SOCKET c = accept(g_ctx.tcp_listen, (SOCKADDR*)&remote_ip, &len);
        if (c != INVALID_SOCKET) {
            char ip_str[64];
            memset(ip_str, 0, sizeof(ip_str));
            inet_ntop(AF_INET, &remote_ip.sin_addr, ip_str, sizeof(ip_str));
            char full_addr[64];
            snprintf(full_addr, sizeof(full_addr), "%s:%u", ip_str, (unsigned)ntohs(remote_ip.sin_port));
            bj_accept_client(c, false, full_addr);
            return;
        }
    }
}

static unsigned __stdcall bj_worker_main(void* arg) {
    (void)arg;
    uint8_t chunk[2048];

    while (!InterlockedCompareExchange(&g_ctx.stop_requested, 0, 0)) {
        /* Always poll non-blocking listeners so a reconnecting phone works instantly */
        bj_try_accept_listeners();

        SOCKET sock = g_ctx.client_sock;
        if (sock == INVALID_SOCKET) {
            Sleep(15);
            continue;
        }

        /* Single-provider select() on active client socket only */
        fd_set read_set;
        FD_ZERO(&read_set);
        FD_SET(sock, &read_set);

        struct timeval tv;
        tv.tv_sec = 0;
        tv.tv_usec = 12000; /* 12ms poll interval */

        int ready = select(0, &read_set, NULL, NULL, &tv);
        if (ready == SOCKET_ERROR) {
            bj_disconnect_client();
            continue;
        }
        if (ready == 0) {
            continue;
        }

        int n = recv(sock, (char*)chunk, (int)sizeof(chunk), 0);
        if (n <= 0) {
            bj_disconnect_client();
            continue;
        }

        /* Append into reassembly buffer */
        if (g_ctx.rx_len + (size_t)n > sizeof(g_ctx.rx_buf)) {
            /* Overflow protection: reset stream buffer */
            g_ctx.rx_len = 0;
        }
        memcpy(g_ctx.rx_buf + g_ctx.rx_len, chunk, (size_t)n);
        g_ctx.rx_len += (size_t)n;

        bj_process_rx_buffer();
    }

    bj_disconnect_client();
    return 0;
}

static int bj_setup_bt_listener(const char* bt_service_name) {
    SOCKET s = socket(AF_BTH, SOCK_STREAM, BTHPROTO_RFCOMM);
    if (s == INVALID_SOCKET) {
        bj_set_error("socket(AF_BTH) failed: WSA error %d (is Bluetooth enabled?)", WSAGetLastError());
        return -10;
    }

    SOCKADDR_BTH sa;
    memset(&sa, 0, sizeof(sa));
    sa.addressFamily = AF_BTH;
    sa.btAddr = 0;
    sa.port = BT_PORT_ANY;

    if (bind(s, (SOCKADDR*)&sa, sizeof(sa)) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("bind(AF_BTH) failed: WSA error %d", err);
        return -11;
    }

    int sa_len = (int)sizeof(sa);
    if (getsockname(s, (SOCKADDR*)&sa, &sa_len) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("getsockname(AF_BTH) failed: WSA error %d", err);
        return -12;
    }

    if (listen(s, 2) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("listen(AF_BTH) failed: WSA error %d", err);
        return -13;
    }

    /* Non-blocking listener so accept() never stalls shutdown */
    u_long non_blocking = 1;
    ioctlsocket(s, FIONBIO, &non_blocking);

    /* Publish SDP service record so Android discovers our custom UUID */
    memset(&g_ctx.sdp_qs, 0, sizeof(g_ctx.sdp_qs));
    memset(&g_ctx.sdp_csaddr, 0, sizeof(g_ctx.sdp_csaddr));
    g_ctx.sdp_local_sa = sa;
    g_ctx.sdp_guid = BLENJOY_SERVICE_GUID;

    const char* name_utf8 = (bt_service_name && bt_service_name[0]) ? bt_service_name : "BlenJoy PS5 Controller";
    MultiByteToWideChar(CP_UTF8, 0, name_utf8, -1, g_ctx.sdp_service_name, 128);
    g_ctx.sdp_service_name[127] = L'\0';
    wcscpy(g_ctx.sdp_comment, L"BlenJoy Blender PS5 Remote Controller RFCOMM");

    g_ctx.sdp_csaddr.LocalAddr.iSockaddrLength = sizeof(SOCKADDR_BTH);
    g_ctx.sdp_csaddr.LocalAddr.lpSockaddr = (LPSOCKADDR)&g_ctx.sdp_local_sa;
    g_ctx.sdp_csaddr.RemoteAddr.iSockaddrLength = sizeof(SOCKADDR_BTH);
    g_ctx.sdp_csaddr.RemoteAddr.lpSockaddr = (LPSOCKADDR)&g_ctx.sdp_local_sa;
    g_ctx.sdp_csaddr.iSocketType = SOCK_STREAM;
    g_ctx.sdp_csaddr.iProtocol = BTHPROTO_RFCOMM;

    g_ctx.sdp_qs.dwSize = sizeof(WSAQUERYSETW);
    g_ctx.sdp_qs.lpszServiceInstanceName = g_ctx.sdp_service_name;
    g_ctx.sdp_qs.lpServiceClassId = &g_ctx.sdp_guid;
    g_ctx.sdp_qs.lpszComment = g_ctx.sdp_comment;
    g_ctx.sdp_qs.dwNameSpace = NS_BTH;
    g_ctx.sdp_qs.dwNumberOfCsAddrs = 1;
    g_ctx.sdp_qs.lpcsaBuffer = &g_ctx.sdp_csaddr;

    if (WSASetServiceW(&g_ctx.sdp_qs, RNRSERVICE_REGISTER, 0) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("WSASetServiceW(RNRSERVICE_REGISTER) failed: WSA error %d", err);
        return -14;
    }

    g_ctx.bt_listen = s;
    g_ctx.bt_channel = (int)sa.port;
    g_ctx.sdp_registered = true;
    return 0;
}

static int bj_setup_tcp_listener(uint16_t port) {
    if (port == 0) port = BJ_DEFAULT_TCP_PORT;

    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) {
        bj_set_error("socket(AF_INET) failed: WSA error %d", WSAGetLastError());
        return -20;
    }

    int reuse = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, (const char*)&reuse, sizeof(reuse));

    struct sockaddr_in sa;
    memset(&sa, 0, sizeof(sa));
    sa.sin_family = AF_INET;
    sa.sin_addr.s_addr = htonl(INADDR_ANY);
    sa.sin_port = htons(port);

    if (bind(s, (SOCKADDR*)&sa, sizeof(sa)) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("bind(AF_INET:%u) failed: WSA error %d", (unsigned)port, err);
        return -21;
    }

    if (listen(s, 2) == SOCKET_ERROR) {
        int err = WSAGetLastError();
        closesocket(s);
        bj_set_error("listen(AF_INET) failed: WSA error %d", err);
        return -22;
    }

    u_long non_blocking = 1;
    ioctlsocket(s, FIONBIO, &non_blocking);

    g_ctx.tcp_listen = s;
    g_ctx.tcp_port = port;
    return 0;
}

static void bj_close_listeners(void) {
    if (g_ctx.sdp_registered) {
        WSASetServiceW(&g_ctx.sdp_qs, RNRSERVICE_DELETE, 0);
        g_ctx.sdp_registered = false;
    }
    if (g_ctx.bt_listen != INVALID_SOCKET) {
        closesocket(g_ctx.bt_listen);
        g_ctx.bt_listen = INVALID_SOCKET;
    }
    g_ctx.bt_channel = 0;

    if (g_ctx.tcp_listen != INVALID_SOCKET) {
        closesocket(g_ctx.tcp_listen);
        g_ctx.tcp_listen = INVALID_SOCKET;
    }
    g_ctx.tcp_port = 0;
}

/* -------------------------------------------------------------------------- */
/* Public C ABI                                                               */
/* -------------------------------------------------------------------------- */

BJ_API const char* bj_get_version(void) {
    return BJ_VERSION_STRING;
}

BJ_API int bj_init(void) {
    if (g_ctx.initialized) {
        return 0;
    }

    memset(&g_ctx, 0, sizeof(g_ctx));
    InitializeSRWLock(&g_ctx.state_lock);
    InitializeSRWLock(&g_ctx.tx_lock);

    g_ctx.bt_listen = INVALID_SOCKET;
    g_ctx.tcp_listen = INVALID_SOCKET;
    g_ctx.client_sock = INVALID_SOCKET;
    g_ctx.stick_deadzone = BJ_DEFAULT_DEADZONE;
    g_ctx.double_tap_ms = BJ_DEFAULT_DTAP_MS;

    WSADATA wsa;
    int rc = WSAStartup(MAKEWORD(2, 2), &wsa);
    if (rc != 0) {
        bj_set_error("WSAStartup failed: %d", rc);
        return -1;
    }
    g_ctx.wsa_started = true;
    g_ctx.initialized = true;

    bj_query_local_bt_radio();
    return 0;
}

BJ_API void bj_shutdown(void) {
    if (!g_ctx.initialized) return;

    bj_stop_server();

    if (g_ctx.wsa_started) {
        WSACleanup();
        g_ctx.wsa_started = false;
    }
    g_ctx.initialized = false;
}

BJ_API void bj_set_config(float stick_deadzone, uint32_t double_tap_ms) {
    if (!g_ctx.initialized) return;
    AcquireSRWLockExclusive(&g_ctx.state_lock);
    g_ctx.stick_deadzone = bj_clampf(stick_deadzone, 0.0f, 0.6f);
    g_ctx.double_tap_ms = (double_tap_ms >= 80u && double_tap_ms <= 1000u)
                          ? double_tap_ms : BJ_DEFAULT_DTAP_MS;
    ReleaseSRWLockExclusive(&g_ctx.state_lock);
}

BJ_API int bj_start_server(int transport_mode, const char* bt_service_name, uint16_t tcp_port) {
    if (!g_ctx.initialized) {
        if (bj_init() != 0) return -1;
    }

    if (InterlockedCompareExchange(&g_ctx.running, 0, 0)) {
        bj_stop_server();
    }

    AcquireSRWLockExclusive(&g_ctx.state_lock);
    g_ctx.last_error[0] = '\0';
    g_ctx.event_head = g_ctx.event_tail = g_ctx.event_count = 0;
    ReleaseSRWLockExclusive(&g_ctx.state_lock);

    bj_query_local_bt_radio();

    int bt_rc = 0;
    int tcp_rc = 0;

    if (transport_mode == BJ_TRANSPORT_BT_RFCOMM || transport_mode == BJ_TRANSPORT_DUAL) {
        bt_rc = bj_setup_bt_listener(bt_service_name);
        if (bt_rc != 0 && transport_mode == BJ_TRANSPORT_BT_RFCOMM) {
            return bt_rc;
        }
    }

    if (transport_mode == BJ_TRANSPORT_TCP || transport_mode == BJ_TRANSPORT_DUAL) {
        tcp_rc = bj_setup_tcp_listener(tcp_port);
        if (tcp_rc != 0 && transport_mode == BJ_TRANSPORT_TCP) {
            bj_close_listeners();
            return tcp_rc;
        }
    }

    if (g_ctx.bt_listen == INVALID_SOCKET && g_ctx.tcp_listen == INVALID_SOCKET) {
        bj_close_listeners();
        if (g_ctx.last_error[0] == '\0') {
            bj_set_error("No listener could be opened for transport mode %d", transport_mode);
        }
        return -30;
    }

    g_ctx.transport_mode = transport_mode;
    InterlockedExchange(&g_ctx.stop_requested, 0);
    InterlockedExchange(&g_ctx.running, 1);

    uintptr_t th = _beginthreadex(NULL, 0, bj_worker_main, NULL, 0, NULL);
    if (th == 0) {
        InterlockedExchange(&g_ctx.running, 0);
        bj_close_listeners();
        bj_set_error("_beginthreadex failed");
        return -31;
    }
    g_ctx.worker_thread = (HANDLE)th;
    return 0;
}

BJ_API void bj_stop_server(void) {
    if (!g_ctx.initialized) return;

    InterlockedExchange(&g_ctx.stop_requested, 1);

    if (g_ctx.worker_thread != NULL) {
        WaitForSingleObject(g_ctx.worker_thread, 3000);
        CloseHandle(g_ctx.worker_thread);
        g_ctx.worker_thread = NULL;
    }

    bj_disconnect_client();
    bj_close_listeners();
    g_ctx.transport_mode = BJ_TRANSPORT_NONE;
    InterlockedExchange(&g_ctx.running, 0);
}

BJ_API int bj_get_status(BJStatus* out_status) {
    if (!out_status) return -1;
    memset(out_status, 0, sizeof(*out_status));
    if (!g_ctx.initialized) return -2;

    AcquireSRWLockShared(&g_ctx.state_lock);
    out_status->running           = (int32_t)InterlockedCompareExchange(&g_ctx.running, 0, 0);
    out_status->transport_mode    = g_ctx.transport_mode;
    out_status->bt_listening      = (g_ctx.bt_listen != INVALID_SOCKET) ? 1 : 0;
    out_status->bt_rfcomm_channel = g_ctx.bt_channel;
    out_status->tcp_listening     = (g_ctx.tcp_listen != INVALID_SOCKET) ? 1 : 0;
    out_status->tcp_port          = (int32_t)g_ctx.tcp_port;
    out_status->client_connected  = g_ctx.client_connected ? 1 : 0;
    out_status->client_is_bt      = g_ctx.client_is_bt ? 1 : 0;
    out_status->packets_rx        = g_ctx.packets_rx;
    out_status->packets_tx        = g_ctx.packets_tx;
    out_status->crc_errors        = g_ctx.crc_errors;
    out_status->packets_per_sec   = g_ctx.packets_per_sec;
    memcpy(out_status->local_bt_name, g_ctx.local_bt_name, sizeof(out_status->local_bt_name));
    memcpy(out_status->local_bt_addr, g_ctx.local_bt_addr, sizeof(out_status->local_bt_addr));
    memcpy(out_status->client_name,   g_ctx.client_name,   sizeof(out_status->client_name));
    memcpy(out_status->client_addr,   g_ctx.client_addr,   sizeof(out_status->client_addr));
    memcpy(out_status->last_error,    g_ctx.last_error,    sizeof(out_status->last_error));
    ReleaseSRWLockShared(&g_ctx.state_lock);
    return 0;
}

BJ_API int bj_poll_state(
    BJControllerState* out_state,
    BJInputEvent* out_events,
    int max_events,
    int* out_event_count
) {
    if (!g_ctx.initialized) return -1;

    AcquireSRWLockExclusive(&g_ctx.state_lock);

    if (out_state) {
        *out_state = g_ctx.state;
    }

    int popped = 0;
    if (out_events && max_events > 0) {
        while (popped < max_events && g_ctx.event_count > 0) {
            out_events[popped++] = g_ctx.events[g_ctx.event_head];
            g_ctx.event_head = (g_ctx.event_head + 1u) % BJ_EVENT_QUEUE_CAP;
            g_ctx.event_count--;
        }
    }
    if (out_event_count) {
        *out_event_count = popped;
    }

    ReleaseSRWLockExclusive(&g_ctx.state_lock);
    return 0;
}

BJ_API int bj_send_haptic(
    uint8_t left_motor,
    uint8_t right_motor,
    uint16_t duration_ms,
    uint8_t led_r,
    uint8_t led_g,
    uint8_t led_b,
    uint8_t pattern
) {
    if (!g_ctx.initialized) return -1;
    BJWireHaptic pkt;
    pkt.left_motor  = left_motor;
    pkt.right_motor = right_motor;
    pkt.duration_ms = duration_ms;
    pkt.led_r       = led_r;
    pkt.led_g       = led_g;
    pkt.led_b       = led_b;
    pkt.pattern     = pattern;
    return bj_send_packet_internal(BJ_MSG_HAPTIC, &pkt, (uint16_t)sizeof(pkt));
}

BJ_API int bj_send_hud_sync(const char* utf8_json) {
    if (!g_ctx.initialized || !utf8_json) return -1;
    size_t len = strlen(utf8_json);
    if (len > BJ_MAX_PAYLOAD_SIZE) {
        len = BJ_MAX_PAYLOAD_SIZE;
    }
    return bj_send_packet_internal(BJ_MSG_HUD_SYNC, utf8_json, (uint16_t)len);
}

BJ_API int bj_inject_state(const BJWireInputState* wire_state) {
    if (!g_ctx.initialized || !wire_state) return -1;
    bj_apply_wire_input(wire_state, (uint16_t)(g_ctx.state.seq + 1u), false);
    return 0;
}

BJ_API int bj_get_last_error(char* out_buf, int buf_size) {
    if (!out_buf || buf_size <= 0) return -1;
    if (!g_ctx.initialized) {
        out_buf[0] = '\0';
        return 0;
    }
    AcquireSRWLockShared(&g_ctx.state_lock);
    snprintf(out_buf, (size_t)buf_size, "%s", g_ctx.last_error);
    ReleaseSRWLockShared(&g_ctx.state_lock);
    return (int)strlen(out_buf);
}

BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpReserved) {
    (void)hinstDLL;
    (void)lpReserved;
    if (fdwReason == DLL_PROCESS_DETACH) {
        /* Best-effort cleanup if host forgot bj_shutdown() */
        if (g_ctx.initialized) {
            bj_close_listeners();
        }
    }
    return TRUE;
}
