"""PS5 DualSense Input & 6-DoF Gyro/Orientation Source Nodes for BlenJoy Logic Trees (zh-CN)."""

from __future__ import annotations

import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, PointerProperty
from mathutils import Vector

from .base import BlenJoyNode, COLOR_INPUT

BUTTON_NODE_ITEMS = [
    ("CROSS", "× 叉键 (Cross)", "PS5 叉键 (×)"),
    ("CIRCLE", "○ 圆圈键 (Circle)", "PS5 圆圈键 (○)"),
    ("SQUARE", "□ 方块键 (Square)", "PS5 方块键 (□)"),
    ("TRIANGLE", "△ 三角键 (Triangle)", "PS5 三角键 (△)"),
    ("DPAD_UP", "十字键 上", "方向键 上"),
    ("DPAD_DOWN", "十字键 下", "方向键 下"),
    ("DPAD_LEFT", "十字键 左", "方向键 左"),
    ("DPAD_RIGHT", "十字键 右", "方向键 右"),
    ("L1", "L1 肩键", "左侧肩键 L1"),
    ("R1", "R1 肩键", "右侧肩键 R1"),
    ("L2_CLICK", "L2 扳机按压", "左扳机按压触发"),
    ("R2_CLICK", "R2 扳机按压", "右扳机按压触发"),
    ("L3", "L3 左摇杆按压", "左摇杆下压按键"),
    ("R3", "R3 右摇杆按压", "右摇杆下压按键"),
    ("CREATE", "Create 创建键", "DualSense 创建/分享键"),
    ("OPTIONS", "Options 选项键", "DualSense 选项/菜单键"),
    ("PS_HOME", "PS 主页键", "PlayStation 主页键"),
    ("TOUCHPAD_CLICK", "触控板按压", "中央触控板点击"),
    ("MUTE", "麦克风静音键", "DualSense 静音键"),
]


class BlenJoyNodePS5Button(BlenJoyNode):
    """Reads any PS5 DualSense digital button as Events, Bool, and Float."""

    bl_idname = "BlenJoyNodePS5Button"
    bl_label = "PS5 按键输入"
    bl_width_default = 195.0

    button: EnumProperty(name="按键", items=BUTTON_NODE_ITEMS, default="CROSS")

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketEvent", "On Press")
        self.outputs.new("BlenJoySocketEvent", "On Release")
        self.outputs.new("BlenJoySocketEvent", "Double Tap")
        self.outputs.new("BlenJoySocketBool", "Held")
        self.outputs.new("BlenJoySocketFloat", "Value")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "button", text="")

    def evaluate_output(self, ctx, socket_name: str):
        btn_id = self.button
        if socket_name == "On Press":
            return btn_id in ctx.pressed_set
        if socket_name == "On Release":
            return btn_id in ctx.released_set
        if socket_name == "Double Tap":
            return btn_id in ctx.double_tapped_set
        held = ctx.snap.is_pressed(btn_id)
        if socket_name == "Held":
            return held
        if socket_name == "Value":
            return 1.0 if held else 0.0
        return 0.0


class BlenJoyNodePS5Stick(BlenJoyNode):
    """Reads Left or Right PS5 DualSense Analog Stick."""

    bl_idname = "BlenJoyNodePS5Stick"
    bl_label = "PS5 摇杆输入"
    bl_width_default = 200.0

    stick: EnumProperty(
        name="摇杆",
        items=[
            ("LEFT", "左摇杆 (LS)", "DualSense 左侧模拟摇杆"),
            ("RIGHT", "右摇杆 (RS)", "DualSense 右侧模拟摇杆"),
        ],
        default="LEFT",
    )
    scale: FloatProperty(name="缩放倍率", default=1.0, soft_min=-10.0, soft_max=10.0)
    invert_x: BoolProperty(name="反转 X", default=False)
    invert_y: BoolProperty(name="反转 Y", default=False)

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketVector", "Vector")
        self.outputs.new("BlenJoySocketFloat", "X")
        self.outputs.new("BlenJoySocketFloat", "Y")
        self.outputs.new("BlenJoySocketFloat", "Magnitude")
        self.outputs.new("BlenJoySocketBool", "Click")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "stick", text="")
        layout.prop(self, "scale")
        row = layout.row(align=True)
        row.prop(self, "invert_x", toggle=True)
        row.prop(self, "invert_y", toggle=True)

    def evaluate_output(self, ctx, socket_name: str):
        if self.stick == "LEFT":
            x, y = ctx.snap.lx, ctx.snap.ly
            click = ctx.snap.is_pressed("L3")
        else:
            x, y = ctx.snap.rx, ctx.snap.ry
            click = ctx.snap.is_pressed("R3")

        if self.invert_x:
            x = -x
        if self.invert_y:
            y = -y
        sx = x * self.scale
        sy = y * self.scale

        if socket_name == "Vector":
            return Vector((sx, sy, 0.0))
        if socket_name == "X":
            return sx
        if socket_name == "Y":
            return sy
        if socket_name == "Magnitude":
            return math.hypot(sx, sy)
        if socket_name == "Click":
            return click
        return 0.0


class BlenJoyNodePS5Trigger(BlenJoyNode):
    """Reads analog L2 or R2 PS5 DualSense trigger (0..1)."""

    bl_idname = "BlenJoyNodePS5Trigger"
    bl_label = "PS5 线性扳机"
    bl_width_default = 190.0

    trigger: EnumProperty(
        name="扳机",
        items=[
            ("R2", "R2 右线性扳机", "右侧模拟扳机 (0..1)"),
            ("L2", "L2 左线性扳机", "左侧模拟扳机 (0..1)"),
        ],
        default="R2",
    )

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketFloat", "Value")
        self.outputs.new("BlenJoySocketBool", "Clicked")
        self.outputs.new("BlenJoySocketEvent", "On Click")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "trigger", text="")

    def evaluate_output(self, ctx, socket_name: str):
        is_r2 = self.trigger == "R2"
        val = ctx.snap.r2 if is_r2 else ctx.snap.l2
        btn_id = "R2_CLICK" if is_r2 else "L2_CLICK"
        if socket_name == "Value":
            return val
        if socket_name == "Clicked":
            return ctx.snap.is_pressed(btn_id)
        if socket_name == "On Click":
            return btn_id in ctx.pressed_set
        return 0.0


class BlenJoyNodePS5Touchpad(BlenJoyNode):
    """Reads PS5 DualSense center capacitive Touchpad."""

    bl_idname = "BlenJoyNodePS5Touchpad"
    bl_label = "PS5 中央触控板"
    bl_width_default = 190.0

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketVector", "Position")
        self.outputs.new("BlenJoySocketFloat", "X")
        self.outputs.new("BlenJoySocketFloat", "Y")
        self.outputs.new("BlenJoySocketBool", "Touching")
        self.outputs.new("BlenJoySocketEvent", "On Click")

    def evaluate_output(self, ctx, socket_name: str):
        active = ctx.snap.touch_active > 0
        tx = ctx.snap.touch_x if active else 0.0
        ty = ctx.snap.touch_y if active else 0.0
        if socket_name == "Position":
            return Vector((tx, ty, 0.0))
        if socket_name == "X":
            return tx
        if socket_name == "Y":
            return ty
        if socket_name == "Touching":
            return active
        if socket_name == "On Click":
            return "TOUCHPAD_CLICK" in ctx.pressed_set
        return 0.0


class BlenJoyNodePS5Gyro(BlenJoyNode):
    """Reads 6-DoF Gyroscope angular velocity, fused 3D Orientation (Pitch/Yaw/Roll deg), and Accelerometer."""

    bl_idname = "BlenJoyNodePS5Gyro"
    bl_label = "PS5 6 轴陀螺仪 / 体感"
    bl_width_default = 215.0

    sensitivity: FloatProperty(name="灵敏度倍率", default=1.0, soft_min=0.1, soft_max=5.0)

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketVector", "Orientation (Deg)")
        self.outputs.new("BlenJoySocketVector", "Gyro (rad/s)")
        self.outputs.new("BlenJoySocketFloat", "Pitch (Deg)")
        self.outputs.new("BlenJoySocketFloat", "Yaw (Deg)")
        self.outputs.new("BlenJoySocketFloat", "Roll (Deg)")
        self.outputs.new("BlenJoySocketVector", "Accel (g)")
        self.outputs.new("BlenJoySocketBool", "Gyro Active")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "sensitivity")

    def evaluate_output(self, ctx, socket_name: str):
        if socket_name == "Gyro Active":
            return ctx.snap.gyro_active
        s = self.sensitivity
        if socket_name == "Orientation (Deg)":
            if not ctx.snap.gyro_active:
                return Vector((0.0, 0.0, 0.0))
            # Blender Euler XYZ: X = Pitch, Y = Roll, Z = Yaw
            return Vector((
                ctx.snap.orient_pitch * s,
                ctx.snap.orient_roll * s,
                ctx.snap.orient_yaw * s,
            ))
        if socket_name == "Pitch (Deg)":
            return ctx.snap.orient_pitch * s if ctx.snap.gyro_active else 0.0
        if socket_name == "Yaw (Deg)":
            return ctx.snap.orient_yaw * s if ctx.snap.gyro_active else 0.0
        if socket_name == "Roll (Deg)":
            return ctx.snap.orient_roll * s if ctx.snap.gyro_active else 0.0
        if socket_name == "Gyro (rad/s)":
            if not ctx.snap.gyro_active:
                return Vector((0.0, 0.0, 0.0))
            return Vector((ctx.snap.gyro_x * s, ctx.snap.gyro_y * s, ctx.snap.gyro_z * s))
        if socket_name == "Accel (g)":
            return Vector((ctx.snap.accel_x, ctx.snap.accel_y, ctx.snap.accel_z))
        return Vector((0.0, 0.0, 0.0))


class BlenJoyNodeTick(BlenJoyNode):
    """Emits a continuous Tick event and Delta Time (dt) every controller poll frame."""

    bl_idname = "BlenJoyNodeTick"
    bl_label = "每帧时钟 (Tick)"
    bl_width_default = 180.0

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketEvent", "Tick")
        self.outputs.new("BlenJoySocketFloat", "Delta Time")
        self.outputs.new("BlenJoySocketBool", "Connected")

    def evaluate_output(self, ctx, socket_name: str):
        if socket_name == "Tick":
            return True
        if socket_name == "Delta Time":
            return ctx.dt
        if socket_name == "Connected":
            return ctx.snap.connected
        return 0.0


class BlenJoyNodeObjectRef(BlenJoyNode):
    """Reference any Blender scene Object and route it to multiple Logic nodes."""

    bl_idname = "BlenJoyNodeObjectRef"
    bl_label = "物体引用"
    bl_width_default = 200.0

    target_object: PointerProperty(name="目标物体", type=bpy.types.Object)

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketObject", "Object")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "target_object", text="")

    def evaluate_output(self, _ctx, _socket_name: str):
        return self.target_object


class BlenJoyNodeConstant(BlenJoyNode):
    """Provides constant Float, Vector, Color, or Bool values."""

    bl_idname = "BlenJoyNodeConstant"
    bl_label = "常量数值"
    bl_width_default = 190.0

    data_type: EnumProperty(
        name="类型",
        items=[
            ("FLOAT", "浮点数值", "标量浮点数"),
            ("VECTOR", "三维向量", "3D 向量 (X, Y, Z)"),
            ("COLOR", "颜色 (RGBA)", "颜色值"),
            ("BOOL", "布尔值", "真 / 假"),
        ],
        default="FLOAT",
    )
    float_value: FloatProperty(name="数值", default=1.0)
    vector_value: FloatVectorProperty(name="向量", size=3, default=(0.0, 0.0, 1.0))
    color_value: FloatVectorProperty(name="颜色", subtype="COLOR", size=4, min=0.0, max=1.0, default=(0.0, 0.75, 1.0, 1.0))
    bool_value: BoolProperty(name="真/假", default=True)

    def init(self, _context):
        self.apply_category_color(COLOR_INPUT)
        self.outputs.new("BlenJoySocketFloat", "Float")
        self.outputs.new("BlenJoySocketVector", "Vector")
        self.outputs.new("BlenJoySocketColor", "Color")
        self.outputs.new("BlenJoySocketBool", "Bool")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "data_type", text="")
        if self.data_type == "FLOAT":
            layout.prop(self, "float_value", text="")
        elif self.data_type == "VECTOR":
            layout.prop(self, "vector_value", text="")
        elif self.data_type == "COLOR":
            layout.prop(self, "color_value", text="")
        else:
            layout.prop(self, "bool_value", text="开关")

    def evaluate_output(self, _ctx, socket_name: str):
        if socket_name == "Float":
            return float(self.float_value)
        if socket_name == "Vector":
            return Vector(self.vector_value)
        if socket_name == "Color":
            return tuple(self.color_value)
        if socket_name == "Bool":
            return bool(self.bool_value)
        return 0.0


CLASSES = (
    BlenJoyNodePS5Button,
    BlenJoyNodePS5Stick,
    BlenJoyNodePS5Trigger,
    BlenJoyNodePS5Touchpad,
    BlenJoyNodePS5Gyro,
    BlenJoyNodeTick,
    BlenJoyNodeObjectRef,
    BlenJoyNodeConstant,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
