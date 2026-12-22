#ifndef BLENJOY_API_H
#define BLENJOY_API_H

#include <stdint.h>
#include "blenjoy_protocol.h"

#ifdef __cplusplus
extern "C" {
#endif

#if defined(_WIN32)
  #if defined(BLENJOY_EXPORTS)
    #define BJ_API __declspec(dllexport)
  #elif defined(BLENJOY_STATIC)
    #define BJ_API
  #else
    #define BJ_API __declspec(dllimport)
  #endif
#else
  #define BJ_API __attribute__((visibility("default")))
#endif

#define BJ_VERSION_STRING "1.0.0"

/* Transport modes */
typedef enum BJTransportMode {
    BJ_TRANSPORT_NONE      = 0,
    BJ_TRANSPORT_BT_RFCOMM = 1,
    BJ_TRANSPORT_TCP       = 2,
    BJ_TRANSPORT_DUAL      = 3 /* Both Bluetooth RFCOMM + TCP concurrently */
} BJTransportMode;

/* Edge & lifecycle event kinds emitted by bj_poll_state */
typedef enum BJEventKind {
    BJ_EVENT_PRESS        = 1,
    BJ_EVENT_RELEASE      = 2,
    BJ_EVENT_DOUBLE_TAP   = 3,
    BJ_EVENT_CONNECTED    = 10,
    BJ_EVENT_DISCONNECTED = 11
} BJEventKind;

/* Normalized controller snapshot (C ABI struct matched by Python ctypes) */
typedef struct BJControllerState {
    uint32_t buttons;
    uint32_t prev_buttons;
    float    lx;
    float    ly;
    float    rx;
    float    ry;
    float    l2;
    float    r2;
    float    touch_x;
    float    touch_y;
    uint8_t  touch_active;
    uint8_t  gyro_active;
    uint8_t  battery_pct;
    uint8_t  connected;
    float    gyro_x;
    float    gyro_y;
    float    gyro_z;
    float    accel_x;
    float    accel_y;
    float    accel_z;
    float    orient_pitch;
    float    orient_yaw;
    float    orient_roll;
    uint32_t seq;
    uint32_t timestamp_ms;
    uint64_t host_rx_time_ms;
} BJControllerState;

typedef struct BJInputEvent {
    uint32_t kind;
    uint32_t button_bit; /* 0..18 for button events, 0xFFFFFFFF for connection events */
    uint64_t timestamp_ms;
} BJInputEvent;

typedef struct BJStatus {
    int32_t  running;
    int32_t  transport_mode;
    int32_t  bt_listening;
    int32_t  bt_rfcomm_channel;
    int32_t  tcp_listening;
    int32_t  tcp_port;
    int32_t  client_connected;
    int32_t  client_is_bt;
    uint64_t packets_rx;
    uint64_t packets_tx;
    uint64_t crc_errors;
    float    packets_per_sec;
    char     local_bt_name[64];
    char     local_bt_addr[32];
    char     client_name[64];
    char     client_addr[64];
    char     last_error[256];
} BJStatus;

/* Lifecycle */
BJ_API const char* bj_get_version(void);
BJ_API int  bj_init(void);
BJ_API void bj_shutdown(void);

/* Configuration (can be called before or after start) */
BJ_API void bj_set_config(float stick_deadzone, uint32_t double_tap_ms);

/* Server control (returns 0 on success, negative error code on failure) */
BJ_API int  bj_start_server(int transport_mode, const char* bt_service_name, uint16_t tcp_port);
BJ_API void bj_stop_server(void);

/* Telemetry & polling (lock-light, safe to call at 60-120Hz from Blender timer) */
BJ_API int  bj_get_status(BJStatus* out_status);
BJ_API int  bj_poll_state(
    BJControllerState* out_state,
    BJInputEvent* out_events,
    int max_events,
    int* out_event_count
);

/* Outbound feedback to Android phone */
BJ_API int  bj_send_haptic(
    uint8_t left_motor,
    uint8_t right_motor,
    uint16_t duration_ms,
    uint8_t led_r,
    uint8_t led_g,
    uint8_t led_b,
    uint8_t pattern
);
BJ_API int  bj_send_hud_sync(const char* utf8_json);

/* Synthetic state injection for local simulation & automated tests */
BJ_API int  bj_inject_state(const BJWireInputState* wire_state);

/* Retrieve last error message */
BJ_API int  bj_get_last_error(char* out_buf, int buf_size);

#ifdef __cplusplus
}
#endif

#endif /* BLENJOY_API_H */
