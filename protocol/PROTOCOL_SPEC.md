# BlenJoy Binary Protocol Specification (v1)

## Transport Layer
- **Primary**: Classic Bluetooth RFCOMM (SPP)
  - Service Name: `BlenJoy PS5 Controller`
  - Service Class UUID (128-bit): `8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21`
- **Secondary / Debug**: TCP Stream Socket
  - Default Port: `19555` (supports Wi-Fi LAN or `adb reverse tcp:19555 tcp:19555`)

Both transports carry identical framed binary packets.

## Frame Format (Little-Endian)
```
Offset  Size    Type      Field
------  ------  --------  ------------------------------------------------
0       2       uint8[2]  magic         'B' (0x42), 'J' (0x4A)
2       1       uint8     version       0x01
3       1       uint8     msg_type      Packet type enum
4       2       uint16    seq           Rolling sequence number
6       2       uint16    payload_len   Length N (0 .. 2048)
8       N       uint8[N]  payload       Message body
8+N     2       uint16    crc16         CRC-16/CCITT-FALSE over [0 .. 8+N-1]
```

CRC-16/CCITT-FALSE parameters:
- Polynomial: `0x1021`
- Initial value: `0xFFFF`
- Input/Output reflection: None
- Final XOR: `0x0000`

## Button Bitmask (`uint32 buttons`)
| Bit | Mask       | Name           | PS5 Label      |
|-----|------------|----------------|----------------|
| 0   | 0x00000001 | CROSS          | Cross (×)      |
| 1   | 0x00000002 | CIRCLE         | Circle (○)     |
| 2   | 0x00000004 | SQUARE         | Square (□)     |
| 3   | 0x00000008 | TRIANGLE       | Triangle (△)   |
| 4   | 0x00000010 | DPAD_UP        | D-Pad Up       |
| 5   | 0x00000020 | DPAD_DOWN      | D-Pad Down     |
| 6   | 0x00000040 | DPAD_LEFT      | D-Pad Left     |
| 7   | 0x00000080 | DPAD_RIGHT     | D-Pad Right    |
| 8   | 0x00000100 | L1             | L1 Bumper      |
| 9   | 0x00000200 | R1             | R1 Bumper      |
| 10  | 0x00000400 | L2_CLICK       | L2 Digital     |
| 11  | 0x00000800 | R2_CLICK       | R2 Digital     |
| 12  | 0x00001000 | L3             | L3 Stick Click |
| 13  | 0x00002000 | R3             | R3 Stick Click |
| 14  | 0x00004000 | CREATE         | Create         |
| 15  | 0x00008000 | OPTIONS        | Options        |
| 16  | 0x00010000 | PS_HOME        | PS Button      |
| 17  | 0x00020000 | TOUCHPAD_CLICK | Touchpad Click |
| 18  | 0x00040000 | MUTE           | Mic Mute       |

## Messages

### 0x01 `MSG_INPUT_STATE` (Phone -> PC, 46 bytes; legacy 40-byte packets also accepted)
```c
struct __attribute__((packed)) BJWireInputState {
    uint32_t buttons;       // Button bitmask
    int16_t  lx;            // -32767..32767 -> -1.0..1.0 (right = +)
    int16_t  ly;            // -32767..32767 -> -1.0..1.0 (up = +)
    int16_t  rx;            // -32767..32767 -> -1.0..1.0 (right = +)
    int16_t  ry;            // -32767..32767 -> -1.0..1.0 (up = +)
    uint16_t l2;            // 0..65535 -> 0.0..1.0
    uint16_t r2;            // 0..65535 -> 0.0..1.0
    int16_t  touch_x;       // -32767..32767 -> -1.0..1.0
    int16_t  touch_y;       // -32767..32767 -> -1.0..1.0
    uint8_t  touch_active;  // 0 = none, 1 = 1 finger, 2 = 2 fingers
    uint8_t  flags;         // bit0 = gyro_active, bit1 = charging
    int16_t  gyro_x;        // milli-rad/s * 10 (clamped +/-32767 -> +/-3.2767 rad/s or deg/s*100)
    int16_t  gyro_y;        // normalized -1..1 = +/- 5.0 rad/s
    int16_t  gyro_z;
    int16_t  accel_x;       // milli-g (1000 = 1.0g)
    int16_t  accel_y;
    int16_t  accel_z;
    int16_t  orient_pitch;  // fused 3D orientation in centi-degrees (-18000..18000 -> -180.00..+180.00 deg)
    int16_t  orient_yaw;    // relative to last Recenter zero point
    int16_t  orient_roll;
    uint8_t  battery_pct;   // 0..100
    uint8_t  reserved;
    uint32_t timestamp_ms;  // Phone monotonic milliseconds
};
```

### 0x02 `MSG_HELLO` (Phone -> PC, UTF-8 JSON)
```json
{"device":"Android Phone","model":"Pixel","app_version":"1.0.0","protocol":1}
```

### 0x03 `MSG_PING` (Phone -> PC, 4 bytes)
`uint32 client_time_ms`

### 0x81 `MSG_HAPTIC` (PC -> Phone, 8 bytes)
```c
struct __attribute__((packed)) BJWireHaptic {
    uint8_t  left_motor;   // 0..255 low-frequency rumble
    uint8_t  right_motor;  // 0..255 crisp high-frequency click/buzz
    uint16_t duration_ms;  // 0..5000 ms
    uint8_t  led_r;        // DualSense lightbar R (0..255)
    uint8_t  led_g;        // DualSense lightbar G (0..255)
    uint8_t  led_b;        // DualSense lightbar B (0..255)
    uint8_t  pattern;      // 0=steady, 1=click, 2=double_pulse, 3=ramp_down
};
```

### 0x82 `MSG_HUD_SYNC` (PC -> Phone, UTF-8 JSON, <= 1536 bytes)
```json
{
  "object": "Cube",
  "scene": "Scene",
  "recording": false,
  "led": [0, 180, 255],
  "hints": {
    "CROSS": "Jump",
    "CIRCLE": "Toggle Light",
    "LX": "Move X",
    "R2": "Boost"
  }
}
```

### 0x83 `MSG_PONG` (PC -> Phone, 4 bytes)
`uint32 client_time_ms` (echoed verbatim from `MSG_PING`)
