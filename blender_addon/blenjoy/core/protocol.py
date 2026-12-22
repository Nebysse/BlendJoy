"""Shared PS5 DualSense protocol definitions, enums, and binary helpers."""

from __future__ import annotations

import struct
from enum import IntEnum

BLENJOY_BT_UUID = "8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21"
BLENJOY_DEFAULT_TCP_PORT = 19555

MAGIC_0 = 0x42  # 'B'
MAGIC_1 = 0x4A  # 'J'
PROTOCOL_VERSION = 0x01


class MsgType(IntEnum):
    INPUT_STATE = 0x01
    HELLO = 0x02
    PING = 0x03
    HAPTIC = 0x81
    HUD_SYNC = 0x82
    PONG = 0x83


class TransportMode(IntEnum):
    NONE = 0
    BT_RFCOMM = 1
    TCP = 2
    DUAL = 3


class EventKind(IntEnum):
    PRESS = 1
    RELEASE = 2
    DOUBLE_TAP = 3
    CONNECTED = 10
    DISCONNECTED = 11


class HapticPattern(IntEnum):
    STEADY = 0
    CLICK = 1
    DOUBLE_PULSE = 2
    RAMP_DOWN = 3


class ButtonBit(IntEnum):
    CROSS = 0
    CIRCLE = 1
    SQUARE = 2
    TRIANGLE = 3
    DPAD_UP = 4
    DPAD_DOWN = 5
    DPAD_LEFT = 6
    DPAD_RIGHT = 7
    L1 = 8
    R1 = 9
    L2_CLICK = 10
    R2_CLICK = 11
    L3 = 12
    R3 = 13
    CREATE = 14
    OPTIONS = 15
    PS_HOME = 16
    TOUCHPAD_CLICK = 17
    MUTE = 18


BUTTON_BIT_TO_ID = {b.value: b.name for b in ButtonBit}
BUTTON_ID_TO_BIT = {b.name: b.value for b in ButtonBit}

DIGITAL_INPUT_IDS = {b.name for b in ButtonBit}
ANALOG_INPUT_IDS = {
    "LX", "LY", "RX", "RY",
    "L2", "R2",
    "TOUCH_X", "TOUCH_Y",
    "GYRO_X", "GYRO_Y", "GYRO_Z",
    "ACCEL_X", "ACCEL_Y", "ACCEL_Z",
    "ORIENT_PITCH", "ORIENT_YAW", "ORIENT_ROLL",
}

# Enum items for Blender UI dropdowns: (identifier, name, description)
INPUT_SOURCE_ITEMS = [
    # Face buttons
    ("CROSS", "× 叉键 (Cross)", "PS5 叉键 (×)"),
    ("CIRCLE", "○ 圆圈键 (Circle)", "PS5 圆圈键 (○)"),
    ("SQUARE", "□ 方块键 (Square)", "PS5 方块键 (□)"),
    ("TRIANGLE", "△ 三角键 (Triangle)", "PS5 三角键 (△)"),
    # D-Pad
    ("DPAD_UP", "十字键 上", "方向键 上"),
    ("DPAD_DOWN", "十字键 下", "方向键 下"),
    ("DPAD_LEFT", "十字键 左", "方向键 左"),
    ("DPAD_RIGHT", "十字键 右", "方向键 右"),
    # Shoulders & Stick clicks
    ("L1", "L1 肩键", "左侧肩键 L1"),
    ("R1", "R1 肩键", "右侧肩键 R1"),
    ("L2_CLICK", "L2 扳机按压", "左扳机按压超过阈值触发"),
    ("R2_CLICK", "R2 扳机按压", "右扳机按压超过阈值触发"),
    ("L3", "L3 左摇杆按压", "左摇杆下压按键 L3"),
    ("R3", "R3 右摇杆按压", "右摇杆下压按键 R3"),
    # Center buttons
    ("CREATE", "Create (创建键)", "DualSense 创建/分享键"),
    ("OPTIONS", "Options (选项键)", "DualSense 选项/菜单键"),
    ("PS_HOME", "PS 主页键", "PlayStation 中央主键"),
    ("TOUCHPAD_CLICK", "触控板按压", "中央触控板点击按键"),
    ("MUTE", "麦克风静音键", "DualSense 静音键"),
    # Analog Sticks
    ("LX", "左摇杆 X (模拟轴)", "左摇杆水平轴 (-1..1)"),
    ("LY", "左摇杆 Y (模拟轴)", "左摇杆垂直轴 (-1..1)"),
    ("RX", "右摇杆 X (模拟轴)", "右摇杆水平轴 (-1..1)"),
    ("RY", "右摇杆 Y (模拟轴)", "右摇杆垂直轴 (-1..1)"),
    # Analog Triggers
    ("L2", "L2 线性扳机 (模拟轴)", "左扳机压力值 (0..1)"),
    ("R2", "R2 线性扳机 (模拟轴)", "右扳机压力值 (0..1)"),
    # Touchpad
    ("TOUCH_X", "触控板 X (模拟轴)", "触控板横向坐标 (-1..1)"),
    ("TOUCH_Y", "触控板 Y (模拟轴)", "触控板纵向坐标 (-1..1)"),
    # Phone 6-DoF Motion Sensors
    ("GYRO_X", "陀螺仪 俯仰 Pitch", "手机 6 轴陀螺仪 X / 俯仰角速度"),
    ("GYRO_Y", "陀螺仪 偏航 Yaw", "手机 6 轴陀螺仪 Y / 偏航角速度"),
    ("GYRO_Z", "陀螺仪 翻滚 Roll", "手机 6 轴陀螺仪 Z / 翻滚角速度"),
    ("ACCEL_X", "加速度计 X (g)", "手机加速度计 X 轴"),
    ("ACCEL_Y", "加速度计 Y (g)", "手机加速度计 Y 轴"),
    ("ACCEL_Z", "加速度计 Z (g)", "手机加速度计 Z 轴"),
    ("ORIENT_PITCH", "体感姿态 俯仰角 (°)", "手机 6 轴融合绝对俯仰角 (-180..180°)"),
    ("ORIENT_YAW", "体感姿态 偏航角 (°)", "手机 6 轴融合绝对偏航角 (-180..180°)"),
    ("ORIENT_ROLL", "体感姿态 翻滚角 (°)", "手机 6 轴融合绝对翻滚角 (-180..180°)"),
]

INPUT_LABEL_MAP = {item[0]: item[1] for item in INPUT_SOURCE_ITEMS}

MODIFIER_BUTTON_ITEMS = [
    ("NONE", "无组合键", "不需要同时按住其他按键"),
    ("L1", "按住 L1", "需同时按住 L1 键才触发"),
    ("R1", "按住 R1", "需同时按住 R1 键才触发"),
    ("L2_CLICK", "按住 L2", "需同时按住 L2 键才触发"),
    ("R2_CLICK", "按住 R2", "需同时按住 R2 键才触发"),
    ("CREATE", "按住 Create", "需同时按住 Create 键才触发"),
    ("OPTIONS", "按住 Options", "需同时按住 Options 键才触发"),
]

WIRE_INPUT_STRUCT = struct.Struct("<IhhhhHHhhBBhhhhhhhhhBBI")
WIRE_HEADER_STRUCT = struct.Struct("<BBBBHH")


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE matching native C and Android Kotlin implementations."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def encode_frame(msg_type: int, seq: int, payload: bytes) -> bytes:
    """Encode a binary BlenJoy packet frame."""
    header = WIRE_HEADER_STRUCT.pack(
        MAGIC_0, MAGIC_1, PROTOCOL_VERSION, msg_type, seq & 0xFFFF, len(payload)
    )
    body = header + payload
    crc = crc16_ccitt(body)
    return body + struct.pack("<H", crc)
