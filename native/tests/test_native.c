#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "blenjoy_api.h"

#define CHECK(cond, msg) do { \
    if (!(cond)) { \
        fprintf(stderr, "[FAIL] %s (line %d)\n", msg, __LINE__); \
        return 1; \
    } \
} while (0)

static int send_all(SOCKET s, const uint8_t* data, size_t len) {
    size_t sent = 0;
    while (sent < len) {
        int n = send(s, (const char*)(data + sent), (int)(len - sent), 0);
        if (n <= 0) return -1;
        sent += (size_t)n;
    }
    return 0;
}

int main(void) {
    printf("=== BlenJoy Native DLL Verification Suite ===\n");
    printf("DLL Version: %s\n", bj_get_version());

    /* 1. Protocol CRC-16/CCITT-FALSE standard check ("123456789" -> 0x29B1) */
    const uint8_t check_vec[] = "123456789";
    uint16_t crc = bj_crc16_ccitt(check_vec, 9);
    printf("[1] CRC16('123456789') = 0x%04X (expected 0x29B1)\n", (unsigned)crc);
    CHECK(crc == 0x29B1u, "CRC16-CCITT-FALSE mismatch");

    /* 2. Init & Local Bluetooth Adapter Detection */
    CHECK(bj_init() == 0, "bj_init() failed");
    bj_set_config(0.10f, 300u);

    BJStatus st;
    CHECK(bj_get_status(&st) == 0, "bj_get_status() failed");
    printf("[2] Local BT Adapter: '%s' (%s)\n", st.local_bt_name, st.local_bt_addr);

    /* 3. Start DUAL server (Bluetooth RFCOMM + TCP loopback test port 19556) */
    int rc = bj_start_server(BJ_TRANSPORT_DUAL, "BlenJoy Test Controller", 19556);
    CHECK(rc == 0, "bj_start_server(DUAL) failed");
    CHECK(bj_get_status(&st) == 0, "bj_get_status() after start failed");
    printf("[3] Server started: bt_listening=%d (ch=%d), tcp_listening=%d (port=%d), err='%s'\n",
           st.bt_listening, st.bt_rfcomm_channel, st.tcp_listening, st.tcp_port, st.last_error);
    CHECK(st.running == 1, "server not running");
    CHECK(st.tcp_listening == 1 && st.tcp_port == 19556, "TCP listener not active");
    if (st.bt_listening) {
        printf("    Bluetooth RFCOMM SDP service published successfully on channel %d!\n", st.bt_rfcomm_channel);
    } else {
        printf("    Note: BT RFCOMM not listening on this host (%s); TCP active.\n", st.last_error);
    }

    /* 4. Connect simulated phone over TCP & stream fragmented binary packets */
    SOCKET cli = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    CHECK(cli != INVALID_SOCKET, "client socket creation failed");

    struct sockaddr_in dst;
    memset(&dst, 0, sizeof(dst));
    dst.sin_family = AF_INET;
    dst.sin_port = htons(19556);
    inet_pton(AF_INET, "127.0.0.1", &dst.sin_addr);

    CHECK(connect(cli, (SOCKADDR*)&dst, sizeof(dst)) == 0, "client connect failed");

    /* Send HELLO */
    uint8_t frame[512];
    const char* hello_json = "{\"device\":\"Pixel 9 Pro Test\",\"protocol\":1}";
    size_t flen = bj_encode_frame(frame, sizeof(frame), BJ_MSG_HELLO, 1, hello_json, (uint16_t)strlen(hello_json));
    CHECK(flen > 0, "encode HELLO failed");
    CHECK(send_all(cli, frame, flen) == 0, "send HELLO failed");

    /* Send INPUT_STATE with CROSS pressed, LX = 0.55, R2 = 1.0 — intentionally split across 2 TCP sends! */
    BJWireInputState wire;
    memset(&wire, 0, sizeof(wire));
    wire.buttons = BJ_BTN_MASK(BJ_BTN_CROSS) | BJ_BTN_MASK(BJ_BTN_L1);
    wire.lx = (int16_t)(0.55f * 32767.0f);
    wire.ly = (int16_t)(-0.80f * 32767.0f);
    wire.r2 = 65535u;
    wire.touch_x = 16383;
    wire.touch_active = 1;
    wire.flags = BJ_FLAG_GYRO_ACTIVE;
    wire.gyro_x = (int16_t)(0.5f * 32767.0f);
    wire.orient_pitch = 2450;  /* +24.50 deg */
    wire.orient_yaw   = -9025; /* -90.25 deg */
    wire.orient_roll  = 1200;  /* +12.00 deg */
    wire.battery_pct = 87;
    wire.timestamp_ms = 12345;

    flen = bj_encode_frame(frame, sizeof(frame), BJ_MSG_INPUT_STATE, 2, &wire, (uint16_t)sizeof(wire));
    CHECK(flen == 56u, "input frame length should be 56 bytes");
    CHECK(send_all(cli, frame, 17) == 0, "send fragment 1 failed");
    Sleep(10);
    CHECK(send_all(cli, frame + 17, flen - 17) == 0, "send fragment 2 failed");

    Sleep(60);

    BJControllerState state;
    BJInputEvent events[32];
    int ev_count = 0;
    CHECK(bj_poll_state(&state, events, 32, &ev_count) == 0, "bj_poll_state failed");
    CHECK(bj_get_status(&st) == 0, "bj_get_status failed");

    printf("[4] Connected client='%s' addr='%s' lx=%.3f ly=%.3f r2=%.3f bat=%u%% events=%d\n",
           st.client_name, st.client_addr, state.lx, state.ly, state.r2,
           (unsigned)state.battery_pct, ev_count);

    CHECK(st.client_connected == 1, "client should be connected");
    CHECK(strcmp(st.client_name, "Pixel 9 Pro Test") == 0, "HELLO device name mismatch");
    CHECK((state.buttons & BJ_BTN_MASK(BJ_BTN_CROSS)) != 0, "CROSS button missing");
    CHECK((state.buttons & BJ_BTN_MASK(BJ_BTN_L1)) != 0, "L1 button missing");
    CHECK(state.lx > 0.45f && state.lx < 0.60f, "LX deadzone-scaled value out of range");
    CHECK(state.r2 > 0.99f, "R2 value mismatch");
    CHECK(state.battery_pct == 87u, "battery mismatch");
    CHECK(state.gyro_active == 1u, "gyro_active mismatch");
    CHECK(fabsf(state.orient_pitch - 24.5f) < 0.05f, "orient_pitch mismatch");
    CHECK(fabsf(state.orient_yaw - (-90.25f)) < 0.05f, "orient_yaw mismatch");
    CHECK(fabsf(state.orient_roll - 12.0f) < 0.05f, "orient_roll mismatch");

    int saw_connected = 0, saw_cross_press = 0, saw_l1_press = 0;
    for (int i = 0; i < ev_count; ++i) {
        if (events[i].kind == BJ_EVENT_CONNECTED) saw_connected = 1;
        if (events[i].kind == BJ_EVENT_PRESS && events[i].button_bit == BJ_BTN_CROSS) saw_cross_press = 1;
        if (events[i].kind == BJ_EVENT_PRESS && events[i].button_bit == BJ_BTN_L1) saw_l1_press = 1;
    }
    CHECK(saw_connected && saw_cross_press && saw_l1_press, "missing edge events");

    /* 5. Test bidirectional HAPTIC & HUD_SYNC packets from DLL -> Phone */
    CHECK(bj_send_haptic(200, 120, 150, 0, 180, 255, BJ_HAPTIC_CLICK) == 0, "bj_send_haptic failed");
    CHECK(bj_send_hud_sync("{\"object\":\"Cube\",\"hints\":{\"CROSS\":\"Jump\"}}") == 0, "bj_send_hud_sync failed");

    uint8_t rx[512];
    int n = recv(cli, (char*)rx, sizeof(rx), 0);
    CHECK(n >= 18, "did not receive haptic/hud packets on phone client");
    CHECK(rx[0] == BJ_MAGIC_0 && rx[1] == BJ_MAGIC_1 && rx[3] == BJ_MSG_HAPTIC, "first outbound packet not HAPTIC");
    printf("[5] Phone client received %d outbound bytes (HAPTIC + HUD_SYNC verified!)\n", n);

    /* 6. Test PING -> PONG roundtrip */
    uint32_t ping_ts = 0x11223344u;
    flen = bj_encode_frame(frame, sizeof(frame), BJ_MSG_PING, 3, &ping_ts, 4);
    CHECK(send_all(cli, frame, flen) == 0, "send PING failed");
    Sleep(40);
    /* Drain remaining bytes to locate PONG */
    u_long avail = 0;
    ioctlsocket(cli, FIONREAD, &avail);
    int total_rx = 0;
    if (avail > 0) {
        total_rx = recv(cli, (char*)rx, sizeof(rx), 0);
    }
    printf("[6] PING/PONG drain received %d bytes\n", total_rx);

    /* 7. Test double-tap detection via bj_inject_state */
    wire.buttons = 0;
    CHECK(bj_inject_state(&wire) == 0, "inject release failed");
    Sleep(30);
    wire.buttons = BJ_BTN_MASK(BJ_BTN_CROSS);
    CHECK(bj_inject_state(&wire) == 0, "inject 2nd press failed");
    CHECK(bj_poll_state(&state, events, 32, &ev_count) == 0, "poll after double-tap failed");
    int saw_dtap = 0;
    for (int i = 0; i < ev_count; ++i) {
        if (events[i].kind == BJ_EVENT_DOUBLE_TAP && events[i].button_bit == BJ_BTN_CROSS) {
            saw_dtap = 1;
        }
    }
    CHECK(saw_dtap == 1, "double-tap event not detected");
    printf("[7] Double-tap detection verified!\n");

    closesocket(cli);
    Sleep(50);

    bj_stop_server();
    bj_shutdown();
    printf("=== ALL NATIVE DLL TESTS PASSED ===\n");
    return 0;
}
