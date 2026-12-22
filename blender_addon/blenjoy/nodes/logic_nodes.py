"""Logic, Math, Vector, and Stateful Flow Nodes for BlenJoy Logic Trees (zh-CN)."""

from __future__ import annotations

import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from mathutils import Vector

from .base import BlenJoyNode, COLOR_LOGIC


class BlenJoyNodeMath(BlenJoyNode):
    """Scalar math operations including delta-time scaling."""

    bl_idname = "BlenJoyNodeMath"
    bl_label = "数学运算"
    bl_width_default = 190.0

    operation: EnumProperty(
        name="运算",
        items=[
            ("ADD", "相加 (A + B)", "A + B"),
            ("SUB", "相减 (A - B)", "A - B"),
            ("MUL", "相乘 (A × B)", "A * B"),
            ("DIV", "相除 (A ÷ B)", "A / B（防除零）"),
            ("MUL_DT", "速率缩放 (A × B × dt)", "按帧时间间隔 dt 缩放"),
            ("MIN", "最小值", "min(A, B)"),
            ("MAX", "最大值", "max(A, B)"),
            ("ABS", "绝对值 |A|", "abs(A)"),
            ("NEGATE", "取反 (-A)", "-A"),
            ("SIN", "正弦 sin(A)", "sin(A)"),
            ("COS", "余弦 cos(A)", "cos(A)"),
        ],
        default="MUL",
    )
    use_clamp: BoolProperty(name="限制到 0..1", default=False)

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        a = self.inputs.new("BlenJoySocketFloat", "A")
        b = self.inputs.new("BlenJoySocketFloat", "B")
        a.default_value = 0.0
        b.default_value = 1.0
        self.outputs.new("BlenJoySocketFloat", "Result")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "operation", text="")
        layout.prop(self, "use_clamp")

    def evaluate_output(self, ctx, _socket_name: str):
        a = ctx.read_float(self.inputs["A"])
        b = ctx.read_float(self.inputs["B"])
        op = self.operation
        if op == "ADD":
            r = a + b
        elif op == "SUB":
            r = a - b
        elif op == "MUL":
            r = a * b
        elif op == "DIV":
            r = a / b if abs(b) > 1e-6 else 0.0
        elif op == "MUL_DT":
            r = a * b * ctx.dt
        elif op == "MIN":
            r = min(a, b)
        elif op == "MAX":
            r = max(a, b)
        elif op == "ABS":
            r = abs(a)
        elif op == "NEGATE":
            r = -a
        elif op == "SIN":
            r = math.sin(a)
        elif op == "COS":
            r = math.cos(a)
        else:
            r = a
        if self.use_clamp:
            r = max(0.0, min(1.0, r))
        return r


class BlenJoyNodeMapRange(BlenJoyNode):
    """Remaps a scalar value from [From Min..From Max] to [To Min..To Max]."""

    bl_idname = "BlenJoyNodeMapRange"
    bl_label = "区间映射 (Map Range)"
    bl_width_default = 200.0

    clamp: BoolProperty(name="限制在输出范围内", default=True)

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketFloat", "Value").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "From Min").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "From Max").default_value = 1.0
        self.inputs.new("BlenJoySocketFloat", "To Min").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "To Max").default_value = 10.0
        self.outputs.new("BlenJoySocketFloat", "Result")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "clamp")

    def evaluate_output(self, ctx, _socket_name: str):
        val = ctx.read_float(self.inputs["Value"])
        fmin = ctx.read_float(self.inputs["From Min"])
        fmax = ctx.read_float(self.inputs["From Max"])
        tmin = ctx.read_float(self.inputs["To Min"])
        tmax = ctx.read_float(self.inputs["To Max"])

        span = fmax - fmin
        t = (val - fmin) / span if abs(span) > 1e-6 else 0.0
        if self.clamp:
            t = max(0.0, min(1.0, t))
        return tmin + t * (tmax - tmin)


class BlenJoyNodeSmooth(BlenJoyNode):
    """Frame-rate independent exponential smoothing / spring damping for Float or Vector."""

    bl_idname = "BlenJoyNodeSmooth"
    bl_label = "平滑阻尼 (Smooth)"
    bl_width_default = 195.0

    smoothing: FloatProperty(name="平滑系数", default=0.75, min=0.0, max=0.98)

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketFloat", "Float In").default_value = 0.0
        self.inputs.new("BlenJoySocketVector", "Vector In")
        self.outputs.new("BlenJoySocketFloat", "Float Out")
        self.outputs.new("BlenJoySocketVector", "Vector Out")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "smoothing", slider=True)

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        s = float(self.smoothing)
        alpha = 1.0 if s <= 0.001 else max(0.01, min(1.0, 1.0 - math.pow(s, max(ctx.dt, 0.001) * 60.0)))

        target_f = ctx.read_float(self.inputs["Float In"])
        if "f" not in st:
            st["f"] = target_f
        else:
            st["f"] = st["f"] + (target_f - st["f"]) * alpha

        target_v = ctx.read_vector(self.inputs["Vector In"])
        if "v" not in st:
            st["v"] = target_v.copy()
        else:
            st["v"] = st["v"].lerp(target_v, alpha)

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        if socket_name == "Float Out":
            return float(st.get("f", 0.0))
        return st.get("v", Vector((0.0, 0.0, 0.0))).copy()


class BlenJoyNodeToggle(BlenJoyNode):
    """Flip-Flop Toggle driven by an Event pulse (switches between Value A and Value B)."""

    bl_idname = "BlenJoyNodeToggle"
    bl_label = "切换触发器 (Toggle)"
    bl_width_default = 200.0

    initial_state: BoolProperty(name="初始开启状态", default=False)

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketEvent", "Toggle")
        self.inputs.new("BlenJoySocketEvent", "Reset")
        self.inputs.new("BlenJoySocketFloat", "Value A (Off)").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "Value B (On)").default_value = 1.0
        self.outputs.new("BlenJoySocketBool", "State")
        self.outputs.new("BlenJoySocketFloat", "Value")
        self.outputs.new("BlenJoySocketEvent", "On B (True)")
        self.outputs.new("BlenJoySocketEvent", "On A (False)")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "initial_state")

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        if "on" not in st:
            st["on"] = bool(self.initial_state)

        st["pulse_on"] = False
        st["pulse_off"] = False

        if ctx.read_event(self.inputs["Reset"]):
            st["on"] = bool(self.initial_state)
            st["pulse_off"] = not st["on"]
            st["pulse_on"] = st["on"]
        elif ctx.read_event(self.inputs["Toggle"]):
            st["on"] = not st["on"]
            st["pulse_on"] = st["on"]
            st["pulse_off"] = not st["on"]

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        on = bool(st.get("on", self.initial_state))
        if socket_name == "State":
            return on
        if socket_name == "Value":
            return ctx.read_float(self.inputs["Value B (On)"]) if on else ctx.read_float(self.inputs["Value A (Off)"])
        if socket_name == "On B (True)":
            return bool(st.get("pulse_on", False))
        if socket_name == "On A (False)":
            return bool(st.get("pulse_off", False))
        return False


class BlenJoyNodeCounter(BlenJoyNode):
    """Stateful numeric accumulator driven by Increment / Decrement / Reset events."""

    bl_idname = "BlenJoyNodeCounter"
    bl_label = "计数器 / 累加器"
    bl_width_default = 205.0

    initial_value: FloatProperty(name="初始值", default=0.0)
    use_clamp: BoolProperty(name="限制范围", default=False)
    min_value: FloatProperty(name="最小", default=0.0)
    max_value: FloatProperty(name="最大", default=10.0)

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketEvent", "Increment")
        self.inputs.new("BlenJoySocketEvent", "Decrement")
        self.inputs.new("BlenJoySocketEvent", "Reset")
        self.inputs.new("BlenJoySocketFloat", "Step").default_value = 1.0
        self.outputs.new("BlenJoySocketFloat", "Value")
        self.outputs.new("BlenJoySocketEvent", "On Changed")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "initial_value")
        layout.prop(self, "use_clamp")
        if self.use_clamp:
            row = layout.row(align=True)
            row.prop(self, "min_value")
            row.prop(self, "max_value")

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        if "val" not in st:
            st["val"] = float(self.initial_value)
        prev = st["val"]
        step = ctx.read_float(self.inputs["Step"])

        if ctx.read_event(self.inputs["Reset"]):
            st["val"] = float(self.initial_value)
        else:
            if ctx.read_event(self.inputs["Increment"]):
                st["val"] += step
            if ctx.read_event(self.inputs["Decrement"]):
                st["val"] -= step

        if self.use_clamp:
            lo, hi = min(self.min_value, self.max_value), max(self.min_value, self.max_value)
            st["val"] = max(lo, min(hi, st["val"]))
        st["changed"] = abs(st["val"] - prev) > 1e-6

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        if socket_name == "Value":
            return float(st.get("val", self.initial_value))
        if socket_name == "On Changed":
            return bool(st.get("changed", False))
        return 0.0


class BlenJoyNodeCompare(BlenJoyNode):
    """Compares A and B and emits Boolean result plus rising/falling edge Events."""

    bl_idname = "BlenJoyNodeCompare"
    bl_label = "条件比较 / 阈值"
    bl_width_default = 200.0

    operator: EnumProperty(
        name="比较条件",
        items=[
            ("GT", "大于 (>)", "A > B"),
            ("GTE", "大于等于 (>=)", "A >= B"),
            ("LT", "小于 (<)", "A < B"),
            ("LTE", "小于等于 (<=)", "A <= B"),
            ("EQ", "等于 (==)", "|A - B| < 0.001"),
            ("NEQ", "不等于 (!=)", "|A - B| >= 0.001"),
        ],
        default="GT",
    )

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketFloat", "A").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "B").default_value = 0.5
        self.outputs.new("BlenJoySocketBool", "Result")
        self.outputs.new("BlenJoySocketEvent", "On True")
        self.outputs.new("BlenJoySocketEvent", "On False")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "operator", text="")

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        a = ctx.read_float(self.inputs["A"])
        b = ctx.read_float(self.inputs["B"])
        op = self.operator
        if op == "GT":
            res = a > b
        elif op == "GTE":
            res = a >= b
        elif op == "LT":
            res = a < b
        elif op == "LTE":
            res = a <= b
        elif op == "EQ":
            res = abs(a - b) < 1e-3
        else:
            res = abs(a - b) >= 1e-3

        prev = st.get("res", res)
        st["on_true"] = (not prev) and res
        st["on_false"] = prev and (not res)
        st["res"] = res

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        if socket_name == "Result":
            return bool(st.get("res", False))
        if socket_name == "On True":
            return bool(st.get("on_true", False))
        if socket_name == "On False":
            return bool(st.get("on_false", False))
        return False


class BlenJoyNodeLogicGate(BlenJoyNode):
    """Boolean logic gate (AND/OR/XOR/NOT) with edge pulses — great for button chords (L1 + ×)."""

    bl_idname = "BlenJoyNodeLogicGate"
    bl_label = "逻辑门 (组合键)"
    bl_width_default = 195.0

    gate: EnumProperty(
        name="逻辑门",
        items=[
            ("AND", "与门 AND (A 且 B)", "同时满足 A 与 B 时为真"),
            ("OR", "或门 OR (A 或 B)", "满足 A 或 B 任一即为真"),
            ("XOR", "异或 XOR (A ≠ B)", "A 与 B 不同时为真"),
            ("NOT", "非门 NOT (非 A)", "对 A 取反"),
        ],
        default="AND",
    )

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketBool", "A")
        self.inputs.new("BlenJoySocketBool", "B")
        self.outputs.new("BlenJoySocketBool", "Result")
        self.outputs.new("BlenJoySocketEvent", "On Rising")
        self.outputs.new("BlenJoySocketEvent", "On Falling")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "gate", text="")

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        a = ctx.read_bool(self.inputs["A"])
        b = ctx.read_bool(self.inputs["B"])
        if self.gate == "AND":
            res = a and b
        elif self.gate == "OR":
            res = a or b
        elif self.gate == "XOR":
            res = a != b
        else:
            res = not a
        prev = st.get("res", False)
        st["rising"] = (not prev) and res
        st["falling"] = prev and (not res)
        st["res"] = res

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        if socket_name == "Result":
            return bool(st.get("res", False))
        if socket_name == "On Rising":
            return bool(st.get("rising", False))
        if socket_name == "On Falling":
            return bool(st.get("falling", False))
        return False


class BlenJoyNodeSwitch(BlenJoyNode):
    """Selects between False and True values based on a Boolean Condition."""

    bl_idname = "BlenJoyNodeSwitch"
    bl_label = "条件选择 (Switch)"
    bl_width_default = 190.0

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketBool", "Condition")
        self.inputs.new("BlenJoySocketFloat", "False Value").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "True Value").default_value = 1.0
        self.outputs.new("BlenJoySocketFloat", "Result")

    def evaluate_output(self, ctx, _socket_name: str):
        cond = ctx.read_bool(self.inputs["Condition"])
        return ctx.read_float(self.inputs["True Value"]) if cond else ctx.read_float(self.inputs["False Value"])


class BlenJoyNodeCombineXYZ(BlenJoyNode):
    """Combines X, Y, Z floats into a 3D Vector (with optional global scale)."""

    bl_idname = "BlenJoyNodeCombineXYZ"
    bl_label = "合并 XYZ 向量"
    bl_width_default = 180.0

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketFloat", "X").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "Y").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "Z").default_value = 0.0
        self.inputs.new("BlenJoySocketFloat", "Scale").default_value = 1.0
        self.outputs.new("BlenJoySocketVector", "Vector")

    def evaluate_output(self, ctx, _socket_name: str):
        s = ctx.read_float(self.inputs["Scale"])
        return Vector((
            ctx.read_float(self.inputs["X"]) * s,
            ctx.read_float(self.inputs["Y"]) * s,
            ctx.read_float(self.inputs["Z"]) * s,
        ))


class BlenJoyNodeSeparateXYZ(BlenJoyNode):
    """Splits a 3D Vector into X, Y, Z Float outputs."""

    bl_idname = "BlenJoyNodeSeparateXYZ"
    bl_label = "拆分 XYZ 向量"
    bl_width_default = 180.0

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketVector", "Vector")
        self.outputs.new("BlenJoySocketFloat", "X")
        self.outputs.new("BlenJoySocketFloat", "Y")
        self.outputs.new("BlenJoySocketFloat", "Z")

    def evaluate_output(self, ctx, socket_name: str):
        v = ctx.read_vector(self.inputs["Vector"])
        if socket_name == "X":
            return float(v.x)
        if socket_name == "Y":
            return float(v.y)
        return float(v.z)


class BlenJoyNodeCooldown(BlenJoyNode):
    """Rate-limits Event pulses with a minimum cooldown duration in seconds."""

    bl_idname = "BlenJoyNodeCooldown"
    bl_label = "冷却限频 (Cooldown)"
    bl_width_default = 190.0

    def init(self, _context):
        self.apply_category_color(COLOR_LOGIC)
        self.inputs.new("BlenJoySocketEvent", "Trigger")
        self.inputs.new("BlenJoySocketFloat", "Seconds").default_value = 0.25
        self.outputs.new("BlenJoySocketEvent", "Out")
        self.outputs.new("BlenJoySocketBool", "Ready")

    def update_state(self, ctx) -> None:
        st = ctx.node_state(self)
        rem = max(0.0, float(st.get("rem", 0.0)) - ctx.dt)
        fired = False
        if rem <= 0.0 and ctx.read_event(self.inputs["Trigger"]):
            fired = True
            rem = max(0.0, ctx.read_float(self.inputs["Seconds"]))
        st["rem"] = rem
        st["fired"] = fired

    def evaluate_output(self, ctx, socket_name: str):
        st = ctx.node_state(self)
        if socket_name == "Out":
            return bool(st.get("fired", False))
        return float(st.get("rem", 0.0)) <= 0.0


CLASSES = (
    BlenJoyNodeMath,
    BlenJoyNodeMapRange,
    BlenJoyNodeSmooth,
    BlenJoyNodeToggle,
    BlenJoyNodeCounter,
    BlenJoyNodeCompare,
    BlenJoyNodeLogicGate,
    BlenJoyNodeSwitch,
    BlenJoyNodeCombineXYZ,
    BlenJoyNodeSeparateXYZ,
    BlenJoyNodeCooldown,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
