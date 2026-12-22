"""Blender PropertyGroup data models for per-object controller event bindings (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from ..core.protocol import (
    ANALOG_INPUT_IDS,
    INPUT_SOURCE_ITEMS,
    MODIFIER_BUTTON_ITEMS,
)

TRIGGER_MODE_ITEMS = [
    ("ON_PRESS", "按下时触发", "按键按下瞬间执行一次"),
    ("ON_RELEASE", "松开时触发", "按键松开瞬间执行一次"),
    ("WHILE_HELD", "按住持续触发", "按住期间每帧连续执行（按 dt 缩放）"),
    ("ON_DOUBLE_TAP", "双击时触发", "快速连按两次时触发一次"),
    ("ANALOG_DELTA", "模拟增量驱动", "按 摇杆/扳机数值 × 速度 × dt 连续叠加"),
    ("ANALOG_MAP", "模拟区间映射", "将模拟轴范围直接映射到 [最小值 .. 最大值]"),
]

TARGET_TYPE_ITEMS = [
    ("LOCATION", "位置 (Location)", "驱动物体 X / Y / Z 位置坐标"),
    ("ROTATION", "旋转角度 (度)", "驱动物体 X / Y / Z 欧拉旋转角度"),
    ("SCALE", "缩放 (Scale)", "驱动物体 X / Y / Z 或等比缩放"),
    ("CUSTOM_PROP", "自定义属性", "驱动 obj[\"属性名\"]（若不存在则自动创建）"),
    ("DATA_PATH", "RNA 数据路径", "驱动任意 Blender 属性（灯光功率、相机焦距、修改器、材质节点等）"),
    ("SHAPE_KEY", "形态键 (Shape Key)", "驱动网格形态键权重 (0..1)"),
    ("VISIBILITY", "可见性 (显示/隐藏)", "切换或控制视口与渲染可见性"),
    ("TIMELINE", "时间轴控制", "播放/暂停、逐帧步进、回起始帧或切换关键帧录制"),
    ("PYTHON_EXPR", "Python 表达式", "执行自定义 Python 代码（可用变量：obj, scene, val, dt, state）"),
]

AXIS_COMPONENT_ITEMS = [
    ("X", "X 轴", "X 轴分量"),
    ("Y", "Y 轴", "Y 轴分量"),
    ("Z", "Z 轴", "Z 轴分量"),
    ("UNIFORM", "等比 (XYZ)", "同时作用于 X、Y、Z（用于缩放）"),
]

ACTION_OP_ITEMS = [
    ("ADD", "叠加 / 移动", "在当前值基础上叠加步长或速度增量"),
    ("SET", "设为定值", "直接将属性设为目标数值"),
    ("TOGGLE", "切换 A ↔ B", "在最小值与最大值间切换（或翻转布尔值）"),
    ("MAP_RANGE", "区间映射", "将模拟输入线性映射到 [最小值 .. 最大值]"),
    ("SPRING_HOLD", "按住过渡 / 松手回弹", "按住时平滑移向目标值，松开后自动回弹至初始值"),
    ("RESET", "重置为初始值", "将属性恢复为设定的初始值"),
]

TIMELINE_ACTION_ITEMS = [
    ("PLAY_PAUSE", "播放 / 暂停", "切换时间轴动画播放状态"),
    ("FRAME_NEXT", "下一帧 (+1)", "前进 1 帧"),
    ("FRAME_PREV", "上一帧 (-1)", "后退 1 帧"),
    ("JUMP_START", "跳回起始帧", "跳转到场景起始帧"),
    ("TOGGLE_RECORD", "切换关键帧录制", "开启或关闭 BlenJoy 实时自动打关键帧"),
]

TRANSPORT_MODE_ITEMS = [
    ("DUAL", "蓝牙 + TCP 双模（推荐）", "同时开启 Windows 蓝牙 RFCOMM 服务与局域网/USB TCP 端口"),
    ("BT_RFCOMM", "仅蓝牙 RFCOMM", "仅使用经典蓝牙 SPP/RFCOMM 服务"),
    ("TCP", "仅 TCP / Wi-Fi / USB", "仅使用 TCP 端口（适用于 Wi-Fi 或 adb reverse）"),
]


def _on_input_source_changed(self, _context):
    if self.input_source in ANALOG_INPUT_IDS:
        if self.trigger_mode not in {"ANALOG_DELTA", "ANALOG_MAP"}:
            self.trigger_mode = "ANALOG_DELTA"
        if self.action_op not in {"ADD", "MAP_RANGE"}:
            self.action_op = "ADD"
    else:
        if self.trigger_mode in {"ANALOG_DELTA", "ANALOG_MAP"}:
            self.trigger_mode = "ON_PRESS"


def _on_config_changed(self, _context):
    from ..core.native_bridge import get_bridge

    bridge = get_bridge()
    if bridge.is_loaded:
        bridge.set_config(self.stick_deadzone, self.double_tap_ms)


def _on_hud_dirty(self, context):
    from ..core.runtime import request_hud_sync

    request_hud_sync(context)


class BlenJoyEventBinding(PropertyGroup):
    """One controller-input -> object-property event rule stored inside a .blend Object."""

    name: StringProperty(
        name="事件名称",
        description="显示在 Blender 列表与安卓 PS5 手柄 HUD 上的名称",
        default="新建控制事件",
        update=_on_hud_dirty,
    )
    enabled: BoolProperty(
        name="启用",
        description="启用或禁用此事件绑定",
        default=True,
        update=_on_hud_dirty,
    )

    input_source: EnumProperty(
        name="手柄输入",
        description="PS5 按键、摇杆、线性扳机、触控板或 6 轴陀螺仪",
        items=INPUT_SOURCE_ITEMS,
        default="CROSS",
        update=_on_input_source_changed,
    )
    modifier_button: EnumProperty(
        name="组合键",
        description="可选：必须同时按住该修饰键才能触发",
        items=MODIFIER_BUTTON_ITEMS,
        default="NONE",
    )
    trigger_mode: EnumProperty(
        name="触发方式",
        description="控制该绑定何时执行",
        items=TRIGGER_MODE_ITEMS,
        default="ON_PRESS",
    )
    invert_input: BoolProperty(
        name="反转方向",
        description="反转模拟轴方向或叠加步长正负号",
        default=False,
    )

    target_type: EnumProperty(
        name="控制目标",
        description="要驱动该物体的哪类属性或功能",
        items=TARGET_TYPE_ITEMS,
        default="LOCATION",
    )
    axis_component: EnumProperty(
        name="坐标轴",
        description="位置 / 旋转 / 缩放的分量轴",
        items=AXIS_COMPONENT_ITEMS,
        default="Z",
    )
    use_local_space: BoolProperty(
        name="局部坐标系",
        description="在物体自身局部坐标系下执行位移或旋转",
        default=True,
    )
    custom_prop_name: StringProperty(
        name="自定义属性名",
        description="物体自定义属性键名（例如 'boost'、'door_open'）",
        default="joy_value",
    )
    data_path: StringProperty(
        name="RNA 数据路径",
        description="相对物体的 Blender RNA 路径（如 data.energy、data.lens、modifiers[\"Array\"].count）",
        default="data.energy",
    )
    shape_key_name: StringProperty(
        name="形态键名称",
        description="网格数据中的目标形态键名称",
        default="Key 1",
    )
    timeline_action: EnumProperty(
        name="时间轴操作",
        description="时间轴播放控制动作",
        items=TIMELINE_ACTION_ITEMS,
        default="PLAY_PAUSE",
    )
    python_expr: StringProperty(
        name="Python 表达式",
        description="可执行表达式，可用局部变量：obj, scene, val, dt, state",
        default="obj.location.z += val",
    )

    action_op: EnumProperty(
        name="运算方式",
        description="输入信号如何修改目标属性",
        items=ACTION_OP_ITEMS,
        default="ADD",
    )
    value_step: FloatProperty(
        name="步长 / 速度",
        description="每次按下增量（单次触发）或每秒变化速率（连续/模拟驱动）",
        default=1.0,
        soft_min=-100.0,
        soft_max=100.0,
    )
    value_target: FloatProperty(
        name="目标值",
        description="「设为定值」或「按住过渡」时的目标数值",
        default=1.0,
    )
    value_rest: FloatProperty(
        name="初始/回弹值",
        description="「按住回弹」松手后或「重置」恢复的数值",
        default=0.0,
    )
    value_min: FloatProperty(
        name="最小值 / 状态 A",
        description="下限值、映射最小值或切换状态 A",
        default=0.0,
    )
    value_max: FloatProperty(
        name="最大值 / 状态 B",
        description="上限值、映射最大值或切换状态 B",
        default=1.0,
    )
    use_clamp: BoolProperty(
        name="限制范围",
        description="将输出值限制在最小值与最大值之间",
        default=False,
    )
    smoothing: FloatProperty(
        name="平滑阻尼",
        description="指数平滑系数（0 = 立即响应，0.85 = 极度柔和）",
        default=0.0,
        min=0.0,
        max=0.95,
    )

    haptic_on_trigger: BoolProperty(
        name="手机震动反馈",
        description="触发此事件时向安卓手机发送 DualSense 震动脉冲",
        default=True,
    )
    haptic_intensity: FloatProperty(
        name="震动强度",
        description="马达震动强度 (0..1)",
        default=0.65,
        min=0.0,
        max=1.0,
    )
    haptic_duration_ms: IntProperty(
        name="时长 (ms)",
        description="震动持续毫秒数",
        default=45,
        min=10,
        max=1000,
    )

    runtime_toggle_state: BoolProperty(default=False, options={"SKIP_SAVE"})
    runtime_smoothed: FloatProperty(default=0.0, options={"SKIP_SAVE"})
    runtime_initialized: BoolProperty(default=False, options={"SKIP_SAVE"})


class BlenJoyObjectSettings(PropertyGroup):
    """Per-Object BlenJoy controller event container (`obj.blenjoy`)."""

    enabled: BoolProperty(
        name="启用物体遥控",
        description="允许 PS5 手机手柄事件驱动此物体",
        default=True,
        update=_on_hud_dirty,
    )
    only_when_selected: BoolProperty(
        name="仅选中时生效",
        description="勾选后仅在视口选中该物体时触发事件；不勾选则支持多物体同时遥控",
        default=False,
    )
    lightbar_color: FloatVectorProperty(
        name="DualSense 灯条颜色",
        description="激活此物体时自动同步到安卓 PS5 手柄两侧的 RGB 灯条颜色",
        subtype="COLOR",
        size=3,
        min=0.0,
        max=1.0,
        default=(0.0, 0.72, 1.0),
        update=_on_hud_dirty,
    )
    bindings: CollectionProperty(type=BlenJoyEventBinding)
    active_binding_index: IntProperty(name="当前事件索引", default=0)


class BlenJoySceneSettings(PropertyGroup):
    """Scene-level BlenJoy Bluetooth server & runtime configuration (`scene.blenjoy`)."""

    transport_mode: EnumProperty(
        name="连接模式",
        description="原生 C DLL 传输协议模式",
        items=TRANSPORT_MODE_ITEMS,
        default="DUAL",
    )
    bt_service_name: StringProperty(
        name="蓝牙服务名",
        description="向安卓端广播的 Windows 蓝牙 SDP 服务名称",
        default="BlenJoy PS5 Controller",
    )
    tcp_port: IntProperty(
        name="TCP 端口",
        description="可选局域网 Wi-Fi 或 USB adb reverse 监听端口",
        default=19555,
        min=1024,
        max=65535,
    )
    poll_hz: IntProperty(
        name="轮询频率 (Hz)",
        description="Blender 定时器从原生 C DLL 拉取手柄数据的频率",
        default=60,
        min=15,
        max=120,
    )
    stick_deadzone: FloatProperty(
        name="摇杆死区",
        description="原生 C 层对左右摇杆应用的径向死区阈值",
        default=0.08,
        min=0.0,
        max=0.5,
        update=_on_config_changed,
    )
    double_tap_ms: IntProperty(
        name="双击间隔 (ms)",
        description="原生 C 层判定按键双击的最大时间窗口",
        default=280,
        min=100,
        max=800,
        update=_on_config_changed,
    )
    record_keyframes: BoolProperty(
        name="实时录制关键帧",
        description="用手柄驱动物体属性时自动在当前帧插入动画关键帧",
        default=False,
        update=_on_hud_dirty,
    )
    show_viewport_hud: BoolProperty(
        name="3D 视口监控浮层",
        description="在 3D 视口左下角显示实时 PS5 手柄状态与遥杆指示",
        default=True,
    )
    sync_hud_to_phone: BoolProperty(
        name="同步按键标签到手机",
        description="将逻辑树/物体名称、灯条颜色与按键绑定说明实时同步至安卓手柄屏幕",
        default=True,
    )

    learning_active: BoolProperty(default=False, options={"SKIP_SAVE"})
    learning_object_name: StringProperty(default="", options={"SKIP_SAVE"})
    learning_binding_index: IntProperty(default=-1, options={"SKIP_SAVE"})


CLASSES = (
    BlenJoyEventBinding,
    BlenJoyObjectSettings,
    BlenJoySceneSettings,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.blenjoy = bpy.props.PointerProperty(type=BlenJoyObjectSettings)
    bpy.types.Scene.blenjoy = bpy.props.PointerProperty(type=BlenJoySceneSettings)


def unregister() -> None:
    if hasattr(bpy.types.Scene, "blenjoy"):
        del bpy.types.Scene.blenjoy
    if hasattr(bpy.types.Object, "blenjoy"):
        del bpy.types.Object.blenjoy
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
