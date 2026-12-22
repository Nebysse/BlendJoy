#ifndef BLENJOY_PROTOCOL_H
#define BLENJOY_PROTOCOL_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Frame constants */
#define BJ_MAGIC_0           0x42u /* 'B' */
#define BJ_MAGIC_1           0x4Au /* 'J' */
#define BJ_PROTOCOL_VERSION  0x01u
#define BJ_HEADER_SIZE       8u
#define BJ_CRC_SIZE          2u
#define BJ_MAX_PAYLOAD_SIZE  2048u
#define BJ_MAX_FRAME_SIZE    (BJ_HEADER_SIZE + BJ_MAX_PAYLOAD_SIZE + BJ_CRC_SIZE)

/* Default TCP debug/LAN port */
#define BJ_DEFAULT_TCP_PORT  19555u

/* Message types */
typedef enum BJMsgType {
    BJ_MSG_INPUT_STATE = 0x01,
    BJ_MSG_HELLO       = 0x02,
    BJ_MSG_PING        = 0x03,
    BJ_MSG_HAPTIC      = 0x81,
    BJ_MSG_HUD_SYNC    = 0x82,
    BJ_MSG_PONG        = 0x83
} BJMsgType;

/* PS5 DualSense button indices (0..18) and bitmasks */
typedef enum BJButtonBit {
    BJ_BTN_CROSS          = 0,
    BJ_BTN_CIRCLE         = 1,
    BJ_BTN_SQUARE         = 2,
    BJ_BTN_TRIANGLE       = 3,
    BJ_BTN_DPAD_UP        = 4,
    BJ_BTN_DPAD_DOWN      = 5,
    BJ_BTN_DPAD_LEFT      = 6,
    BJ_BTN_DPAD_RIGHT     = 7,
    BJ_BTN_L1             = 8,
    BJ_BTN_R1             = 9,
    BJ_BTN_L2_CLICK       = 10,
    BJ_BTN_R2_CLICK       = 11,
    BJ_BTN_L3             = 12,
    BJ_BTN_R3             = 13,
    BJ_BTN_CREATE         = 14,
    BJ_BTN_OPTIONS        = 15,
    BJ_BTN_PS_HOME        = 16,
    BJ_BTN_TOUCHPAD_CLICK = 17,
    BJ_BTN_MUTE           = 18,
    BJ_BTN_COUNT          = 19
} BJButtonBit;

#define BJ_BTN_MASK(bit) (1u << (uint32_t)(bit))

/* Input state flags */
#define BJ_FLAG_GYRO_ACTIVE   0x01u
#define BJ_FLAG_CHARGING      0x02u

/* Haptic pattern modes */
typedef enum BJHapticPattern {
    BJ_HAPTIC_STEADY       = 0,
    BJ_HAPTIC_CLICK        = 1,
    BJ_HAPTIC_DOUBLE_PULSE = 2,
    BJ_HAPTIC_RAMP_DOWN    = 3
} BJHapticPattern;

#if defined(_MSC_VER)
#pragma pack(push, 1)
#define BJ_PACKED
#else
#define BJ_PACKED __attribute__((packed))
#endif

typedef struct BJ_PACKED BJWireHeader {
    uint8_t  magic0;
    uint8_t  magic1;
    uint8_t  version;
    uint8_t  msg_type;
    uint16_t seq;
    uint16_t payload_len;
} BJWireHeader;

typedef struct BJ_PACKED BJWireInputState {
    uint32_t buttons;
    int16_t  lx;
    int16_t  ly;
    int16_t  rx;
    int16_t  ry;
    uint16_t l2;
    uint16_t r2;
    int16_t  touch_x;
    int16_t  touch_y;
    uint8_t  touch_active;
    uint8_t  flags;
    int16_t  gyro_x;
    int16_t  gyro_y;
    int16_t  gyro_z;
    int16_t  accel_x;
    int16_t  accel_y;
    int16_t  accel_z;
    int16_t  orient_pitch;  /* centi-degrees (-18000..18000 -> -180.00..+180.00 deg) */
    int16_t  orient_yaw;
    int16_t  orient_roll;
    uint8_t  battery_pct;
    uint8_t  reserved;
    uint32_t timestamp_ms;
} BJWireInputState;

typedef struct BJ_PACKED BJWireHaptic {
    uint8_t  left_motor;
    uint8_t  right_motor;
    uint16_t duration_ms;
    uint8_t  led_r;
    uint8_t  led_g;
    uint8_t  led_b;
    uint8_t  pattern;
} BJWireHaptic;

#if defined(_MSC_VER)
#pragma pack(pop)
#endif

/* Static assertions on wire struct sizes */
typedef char bj_assert_header_size[(sizeof(BJWireHeader) == 8) ? 1 : -1];
typedef char bj_assert_input_size[(sizeof(BJWireInputState) == 46) ? 1 : -1];
typedef char bj_assert_haptic_size[(sizeof(BJWireHaptic) == 8) ? 1 : -1];

/* CRC-16/CCITT-FALSE */
static inline uint16_t bj_crc16_ccitt(const uint8_t* data, size_t len) {
    uint16_t crc = 0xFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint16_t)((uint16_t)data[i] << 8);
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000u) {
                crc = (uint16_t)((crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

/* Frame encoder (writes header + payload + crc16 into out_buf). Returns total bytes or 0 on error. */
static inline size_t bj_encode_frame(
    uint8_t* out_buf,
    size_t out_cap,
    uint8_t msg_type,
    uint16_t seq,
    const void* payload,
    uint16_t payload_len
) {
    if (!out_buf || payload_len > BJ_MAX_PAYLOAD_SIZE) {
        return 0;
    }
    const size_t total = (size_t)BJ_HEADER_SIZE + (size_t)payload_len + (size_t)BJ_CRC_SIZE;
    if (out_cap < total) {
        return 0;
    }
    out_buf[0] = BJ_MAGIC_0;
    out_buf[1] = BJ_MAGIC_1;
    out_buf[2] = BJ_PROTOCOL_VERSION;
    out_buf[3] = msg_type;
    out_buf[4] = (uint8_t)(seq & 0xFFu);
    out_buf[5] = (uint8_t)((seq >> 8) & 0xFFu);
    out_buf[6] = (uint8_t)(payload_len & 0xFFu);
    out_buf[7] = (uint8_t)((payload_len >> 8) & 0xFFu);
    if (payload_len > 0 && payload) {
        const uint8_t* src = (const uint8_t*)payload;
        for (uint16_t i = 0; i < payload_len; ++i) {
            out_buf[BJ_HEADER_SIZE + i] = src[i];
        }
    }
    const uint16_t crc = bj_crc16_ccitt(out_buf, (size_t)BJ_HEADER_SIZE + (size_t)payload_len);
    out_buf[BJ_HEADER_SIZE + payload_len]     = (uint8_t)(crc & 0xFFu);
    out_buf[BJ_HEADER_SIZE + payload_len + 1] = (uint8_t)((crc >> 8) & 0xFFu);
    return total;
}

#ifdef __cplusplus
}
#endif

#endif /* BLENJOY_PROTOCOL_H */
