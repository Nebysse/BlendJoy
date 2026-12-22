"""Object Read/Control, Timeline, DualSense Haptic Feedback & Debug Monitor Nodes (zh-CN)."""

from __future__ import annotations

import math

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    StringProperty,
)
from mathutils import Euler, Vector

from ..core.evaluator import read_rna_value, write_rna_value
from ..core.native_bridge import get_bridge
from ..core.protocol import HapticPattern
from .base import BlenJoyNode, COLOR_FEEDBACK, COLOR_OBJECT


def _resolve_target_object(ctx, node, obj_socket_name: str = "Object"):
    sock = node.inputs.get(obj_socket_name)
    if sock is not None and sock.is_linked:
        obj = ctx.read_object(sock)
        if obj is not None:
            return obj
    if sock is not None and getattr(sock, "default_value", None) is not None:
        return sock.default_value
    return getattr(node, "target_object", None)


class BlenJoyNodeGetObjectProp(BlenJoyNode):
    """Reads live Location, Rotation, Scale, Custom Prop, Shape Key, or RNA Data Path from any Object."""

    bl_idname = "BlenJoyNodeGetObjectProp"
    bl_label = "读取物体属性"
    bl_width_default = 230.0

    source_type: EnumProperty(
        name="读取属性",
        items=[
            ("LOCATION", "位置 (Location)", "读取世界位置向量"),
            ("ROTATION_DEG", "旋转角度 (度)", "读取欧拉旋转角度"),
            ("SCALE", "缩放 (Scale)", "读取缩放向量"),
            ("CUSTOM_PROP", "自定义属性", "读取 obj[\"属性名\"] 数值"),
            ("SHAPE_KEY", "形态键权重", "读取网格形态键数值"),
            ("DATA_PATH", "RNA 数据路径", "读取任意 Blender RNA 属性"),
            ("VISIBILITY", "可见状态", "视口可见为 1，隐藏为 0"),
        ],
        default="LOCATION",
    )
    prop_name: StringProperty(name="名称 / 路径", default="data.energy")

    def init(self, _context):
        self.apply_category_color(COLOR_OBJECT)
        self.inputs.new("BlenJoySocketObject", "Object")
        self.outputs.new("BlenJoySocketVector", "Vector")
        self.outputs.new("BlenJoySocketFloat", "Float")
        self.outputs.new("BlenJoySocketBool", "Bool")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "source_type", text="")
        if self.source_type in {"CUSTOM_PROP", "SHAPE_KEY", "DATA_PATH"}:
            layout.prop(self, "prop_name", text="")

    def evaluate_output(self, ctx, socket_name: str):
        obj = _resolve_target_object(ctx, self)
        if obj is None:
            if socket_name == "Vector":
                return Vector((0.0, 0.0, 0.0))
            return False if socket_name == "Bool" else 0.0

        vec = Vector((0.0, 0.0, 0.0))
        val = 0.0
        flag = False

        try:
            st = self.source_type
            if st == "LOCATION":
                vec = obj.location.copy()
                val = vec.length
                flag = val > 1e-4
            elif st == "ROTATION_DEG":
                vec = Vector((
                    math.degrees(obj.rotation_euler.x),
                    math.degrees(obj.rotation_euler.y),
                    math.degrees(obj.rotation_euler.z),
                ))
                val = vec.z
                flag = vec.length > 1e-4
            elif st == "SCALE":
                vec = obj.scale.copy()
                val = vec.x
                flag = val > 1e-4
            elif st == "CUSTOM_PROP":
                val = float(obj.get(self.prop_name.strip(), 0.0))
                vec = Vector((val, val, val))
                flag = abs(val) > 0.5
            elif st == "SHAPE_KEY":
                sk = getattr(obj.data, "shape_keys", None)
                if sk and self.prop_name in sk.key_blocks:
                    val = float(sk.key_blocks[self.prop_name].value)
                vec = Vector((val, val, val))
                flag = val > 0.5
            elif st == "DATA_PATH":
                raw = read_rna_value(obj, self.prop_name)
                if hasattr(raw, "__len__") and len(raw) >= 3:
                    vec = Vector((float(raw[0]), float(raw[1]), float(raw[2])))
                    val = vec.x
                else:
                    val = float(raw)
                    vec = Vector((val, val, val))
                flag = bool(raw)
            elif st == "VISIBILITY":
                flag = not obj.hide_viewport
                val = 1.0 if flag else 0.0
                vec = Vector((val, val, val))
        except Exception:
            pass

        if socket_name == "Vector":
            return vec
        if socket_name == "Bool":
            return flag
        return val


class BlenJoyNodeObjectTransform(BlenJoyNode):
    """Drives Location, Rotation (Deg), or Scale on any target Object."""

    bl_idname = "BlenJoyNodeObjectTransform"
    bl_label = "控制物体变换"
    bl_width_default = 240.0
    bj_is_action = True

    transform_type: EnumProperty(
        name="变换类型",
        items=[
            ("LOCATION", "位置", "移动物体位置"),
            ("ROTATION_DEG", "旋转 (度)", "旋转物体欧拉角"),
            ("SCALE", "缩放", "缩放物体尺寸"),
        ],
        default="LOCATION",
    )
    mode: EnumProperty(
        name="驱动模式",
        items=[
            ("ADD_DT", "平滑增量 (× dt)", "连续叠加 向量 × 速度 × dt"),
            ("ADD_STEP", "单步叠加", "直接叠加 向量 × 速度（适合配事件脉冲）"),
            ("SET", "设为绝对值", "直接设为 向量 × 速度（适合体感姿态同步）"),
            ("RESET", "复位默认", "位置/旋转归零，缩放归 1"),
        ],
        default="ADD_DT",
    )
    use_local_space: BoolProperty(name="局部坐标系", default=True)

    def init(self, _context):
        self.apply_category_color(COLOR_OBJECT)
        self.inputs.new("BlenJoySocketEvent", "Exec (Optional)")
        self.inputs.new("BlenJoySocketObject", "Object")
        self.inputs.new("BlenJoySocketVector", "Vector")
        self.inputs.new("BlenJoySocketFloat", "Speed").default_value = 3.0
        self.outputs.new("BlenJoySocketEvent", "Done")

    def draw_buttons(self, _context, layout):
        row = layout.row(align=True)
        row.prop(self, "transform_type", text="")
        row.prop(self, "mode", text="")
        if self.transform_type in {"LOCATION", "ROTATION_DEG"}:
            layout.prop(self, "use_local_space")

    def execute_action(self, ctx) -> bool:
        exec_sock = self.inputs["Exec (Optional)"]
        if exec_sock.is_linked and not ctx.read_event(exec_sock):
            ctx.node_state(self)["done"] = False
            return False

        obj = _resolve_target_object(ctx, self)
        if obj is None:
            ctx.node_state(self)["done"] = False
            return False

        vec = ctx.read_vector(self.inputs["Vector"])
        speed = ctx.read_float(self.inputs["Speed"])
        scaled = vec * speed

        if self.mode == "ADD_DT":
            delta = scaled * ctx.dt
            if delta.length < 1e-6:
                ctx.node_state(self)["done"] = False
                return False
            self._apply_delta(obj, delta, ctx)
        elif self.mode == "ADD_STEP":
            if scaled.length < 1e-6:
                ctx.node_state(self)["done"] = False
                return False
            self._apply_delta(obj, scaled, ctx)
        elif self.mode == "SET":
            self._apply_set(obj, scaled, ctx)
        elif self.mode == "RESET":
            default_v = Vector((1.0, 1.0, 1.0)) if self.transform_type == "SCALE" else Vector((0.0, 0.0, 0.0))
            self._apply_set(obj, default_v, ctx)

        ctx.node_state(self)["done"] = True
        ctx.note_trigger(f"{obj.name}: {self.label or self.transform_type}")
        return True

    def _apply_delta(self, obj, delta: Vector, ctx) -> None:
        if self.transform_type == "LOCATION":
            if self.use_local_space:
                world_delta = obj.matrix_world.to_3x3().normalized() @ delta
                obj.location += world_delta
            else:
                obj.location += delta
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="location", frame=ctx.frame_current)
        elif self.transform_type == "ROTATION_DEG":
            rad = Vector((math.radians(delta.x), math.radians(delta.y), math.radians(delta.z)))
            if self.use_local_space:
                order = obj.rotation_euler.order
                local_rot = Euler((rad.x, rad.y, rad.z), order)
                obj.rotation_euler = (obj.rotation_euler.to_matrix() @ local_rot.to_matrix()).to_euler(order)
            else:
                obj.rotation_euler.x += rad.x
                obj.rotation_euler.y += rad.y
                obj.rotation_euler.z += rad.z
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="rotation_euler", frame=ctx.frame_current)
        elif self.transform_type == "SCALE":
            obj.scale += delta
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="scale", frame=ctx.frame_current)

    def _apply_set(self, obj, val: Vector, ctx) -> None:
        if self.transform_type == "LOCATION":
            obj.location = val
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="location", frame=ctx.frame_current)
        elif self.transform_type == "ROTATION_DEG":
            obj.rotation_euler = Euler((math.radians(val.x), math.radians(val.y), math.radians(val.z)), obj.rotation_euler.order)
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="rotation_euler", frame=ctx.frame_current)
        elif self.transform_type == "SCALE":
            obj.scale = val
            if ctx.record_keyframes:
                obj.keyframe_insert(data_path="scale", frame=ctx.frame_current)

    def evaluate_output(self, ctx, _socket_name: str):
        return bool(ctx.node_state(self).get("done", False))


class BlenJoyNodeObjectProperty(BlenJoyNode):
    """Sets or drives ANY property on a target Object: RNA Data Path, Custom Prop, Shape Key, Material BSDF, or Visibility."""

    bl_idname = "BlenJoyNodeObjectProperty"
    bl_label = "控制物体属性"
    bl_width_default = 250.0
    bj_is_action = True

    target_type: EnumProperty(
        name="目标类型",
        items=[
            ("DATA_PATH", "RNA 数据路径", "任意 Blender RNA 路径（如 data.energy、data.lens）"),
            ("CUSTOM_PROP", "自定义属性", "驱动 obj[\"属性名\"]（自动创建）"),
            ("SHAPE_KEY", "形态键", "驱动网格形态键数值"),
            ("MATERIAL_BSDF", "原理化 BSDF 材质", "直接控制活动材质 Principled BSDF 参数"),
            ("VISIBILITY", "显示 / 隐藏", "控制视口与渲染可见性"),
        ],
        default="DATA_PATH",
    )
    prop_path: StringProperty(
        name="路径 / 名称",
        description="RNA 数据路径、自定义属性名或形态键名称",
        default="data.energy",
    )
    bsdf_input: EnumProperty(
        name="BSDF 参数",
        items=[
            ("Emission Strength", "自发光强度 (Emission)", "Principled BSDF 自发光强度"),
            ("Roughness", "粗糙度 (Roughness)", "Principled BSDF 粗糙度"),
            ("Metallic", "金属度 (Metallic)", "Principled BSDF 金属度"),
            ("Alpha", "透明度 (Alpha)", "Principled BSDF 透明度"),
            ("Base Color", "基础色 (Base Color)", "使用颜色端口驱动基础色"),
            ("Emission Color", "自发光颜色 (Emission Color)", "使用颜色端口驱动自发光颜色"),
        ],
        default="Emission Strength",
    )
    operation: EnumProperty(
        name="运算",
        items=[
            ("SET", "设为数值", "直接设为输入数值"),
            ("ADD", "叠加数值", "在当前值上叠加输入数值"),
            ("ADD_DT", "平滑叠加 (× dt)", "每帧连续叠加 数值 × dt"),
            ("TOGGLE", "切换开关", "切换布尔/可见性状态"),
        ],
        default="SET",
    )
    use_clamp: BoolProperty(name="限制范围", default=False)
    min_value: FloatProperty(name="最小", default=0.0)
    max_value: FloatProperty(name="最大", default=1.0)

    def init(self, _context):
        self.apply_category_color(COLOR_OBJECT)
        self.inputs.new("BlenJoySocketEvent", "Exec (Optional)")
        self.inputs.new("BlenJoySocketObject", "Object")
        self.inputs.new("BlenJoySocketFloat", "Value").default_value = 0.0
        self.inputs.new("BlenJoySocketColor", "Color")
        self.outputs.new("BlenJoySocketEvent", "Done")

    def draw_buttons(self, _context, layout):
        row = layout.row(align=True)
        row.prop(self, "target_type", text="")
        row.prop(self, "operation", text="")
        if self.target_type == "MATERIAL_BSDF":
            layout.prop(self, "bsdf_input", text="")
        elif self.target_type in {"DATA_PATH", "CUSTOM_PROP", "SHAPE_KEY"}:
            layout.prop(self, "prop_path", text="")
        layout.prop(self, "use_clamp")
        if self.use_clamp:
            cr = layout.row(align=True)
            cr.prop(self, "min_value")
            cr.prop(self, "max_value")

    def _clamp(self, v: float) -> float:
        if self.use_clamp:
            lo, hi = min(self.min_value, self.max_value), max(self.min_value, self.max_value)
            return max(lo, min(hi, v))
        return v

    def execute_action(self, ctx) -> bool:
        exec_sock = self.inputs["Exec (Optional)"]
        if exec_sock.is_linked and not ctx.read_event(exec_sock):
            ctx.node_state(self)["done"] = False
            return False

        obj = _resolve_target_object(ctx, self)
        if obj is None:
            ctx.node_state(self)["done"] = False
            return False

        in_val = ctx.read_float(self.inputs["Value"])
        in_col = ctx.read_color(self.inputs["Color"])
        changed = False

        try:
            tt = self.target_type
            if tt == "VISIBILITY":
                if self.operation == "TOGGLE":
                    hide = not obj.hide_viewport
                else:
                    hide = not bool(round(in_val))
                if obj.hide_viewport != hide or obj.hide_render != hide:
                    obj.hide_viewport = hide
                    obj.hide_render = hide
                    changed = True

            elif tt == "CUSTOM_PROP":
                key = self.prop_path.strip()
                if key:
                    curr = float(obj.get(key, 0.0))
                    nxt = self._compute_scalar(curr, in_val, ctx.dt)
                    if abs(nxt - curr) > 1e-5 or key not in obj:
                        obj[key] = float(nxt)
                        obj.update_tag()
                        if ctx.record_keyframes:
                            obj.keyframe_insert(data_path=f'["{key}"]', frame=ctx.frame_current)
                        changed = True

            elif tt == "SHAPE_KEY":
                sk = getattr(obj.data, "shape_keys", None)
                if sk and self.prop_path in sk.key_blocks:
                    kb = sk.key_blocks[self.prop_path]
                    curr = float(kb.value)
                    nxt = max(kb.slider_min, min(kb.slider_max, self._compute_scalar(curr, in_val, ctx.dt)))
                    if abs(nxt - curr) > 1e-5:
                        kb.value = nxt
                        if ctx.record_keyframes:
                            kb.keyframe_insert(data_path="value", frame=ctx.frame_current)
                        changed = True

            elif tt == "MATERIAL_BSDF":
                mat = obj.active_material
                if mat and mat.use_nodes and mat.node_tree:
                    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf and self.bsdf_input in bsdf.inputs:
                        sock = bsdf.inputs[self.bsdf_input]
                        if self.bsdf_input in {"Base Color", "Emission Color"}:
                            sock.default_value = in_col
                            changed = True
                        else:
                            curr = float(sock.default_value)
                            nxt = self._compute_scalar(curr, in_val, ctx.dt)
                            if abs(nxt - curr) > 1e-5:
                                sock.default_value = nxt
                                if ctx.record_keyframes:
                                    sock.keyframe_insert(data_path="default_value", frame=ctx.frame_current)
                                changed = True

            elif tt == "DATA_PATH":
                curr_raw = read_rna_value(obj, self.prop_path)
                if isinstance(curr_raw, bool):
                    nxt_bool = (not curr_raw) if self.operation == "TOGGLE" else bool(round(in_val))
                    if nxt_bool != curr_raw:
                        write_rna_value(obj, self.prop_path, nxt_bool)
                        changed = True
                else:
                    curr = float(curr_raw)
                    nxt = self._compute_scalar(curr, in_val, ctx.dt)
                    if abs(nxt - curr) > 1e-5:
                        write_rna_value(obj, self.prop_path, nxt)
                        obj.update_tag()
                        if ctx.record_keyframes:
                            try:
                                obj.keyframe_insert(data_path=self.prop_path, frame=ctx.frame_current)
                            except Exception:
                                pass
                        changed = True
        except Exception as exc:
            print(f"[BlenJoy 逻辑树] 属性节点 '{self.name}' 错误: {exc}")

        ctx.node_state(self)["done"] = changed
        if changed:
            ctx.note_trigger(f"{obj.name}: {self.label or self.prop_path or self.target_type}")
        return changed

    def _compute_scalar(self, curr: float, in_val: float, dt: float) -> float:
        if self.operation == "ADD":
            return self._clamp(curr + in_val)
        if self.operation == "ADD_DT":
            return self._clamp(curr + in_val * dt)
        if self.operation == "TOGGLE":
            return self.max_value if abs(curr - self.min_value) < abs(curr - self.max_value) else self.min_value
        return self._clamp(in_val)

    def evaluate_output(self, ctx, _socket_name: str):
        return bool(ctx.node_state(self).get("done", False))


class BlenJoyNodeTimeline(BlenJoyNode):
    """Controls Blender's timeline playback and live keyframe recording from Events."""

    bl_idname = "BlenJoyNodeTimeline"
    bl_label = "时间轴控制"
    bl_width_default = 195.0
    bj_is_action = True

    def init(self, _context):
        self.apply_category_color(COLOR_OBJECT)
        self.inputs.new("BlenJoySocketEvent", "Play / Pause")
        self.inputs.new("BlenJoySocketEvent", "Next Frame")
        self.inputs.new("BlenJoySocketEvent", "Prev Frame")
        self.inputs.new("BlenJoySocketEvent", "Jump Start")
        self.inputs.new("BlenJoySocketEvent", "Toggle Record")

    def execute_action(self, ctx) -> bool:
        changed = False
        if ctx.read_event(self.inputs["Play / Pause"]):
            try:
                bpy.ops.screen.animation_play()
            except Exception:
                pass
            changed = True
        if ctx.read_event(self.inputs["Next Frame"]):
            ctx.scene.frame_set(ctx.scene.frame_current + 1)
            changed = True
        if ctx.read_event(self.inputs["Prev Frame"]):
            ctx.scene.frame_set(max(ctx.scene.frame_start, ctx.scene.frame_current - 1))
            changed = True
        if ctx.read_event(self.inputs["Jump Start"]):
            ctx.scene.frame_set(ctx.scene.frame_start)
            changed = True
        if ctx.read_event(self.inputs["Toggle Record"]):
            ctx.scene.blenjoy.record_keyframes = not ctx.scene.blenjoy.record_keyframes
            changed = True
        return changed


class BlenJoyNodeSendHaptic(BlenJoyNode):
    """Sends DualSense Haptic Rumble & RGB Lightbar color directly back to the Android phone."""

    bl_idname = "BlenJoyNodeSendHaptic"
    bl_label = "发送手机震动 / 灯条"
    bl_width_default = 220.0
    bj_is_action = True

    pattern: EnumProperty(
        name="震动波形",
        items=[
            ("CLICK", "清脆点按", "短促清脆的 DualSense 触感点按"),
            ("DOUBLE_PULSE", "双脉冲震动", "连续两次清脆脉冲提示"),
            ("STEADY", "持续震动", "持续均匀马达震动"),
            ("RAMP_DOWN", "衰减震动", "由强渐弱的衰减震感"),
        ],
        default="CLICK",
    )

    def init(self, _context):
        self.apply_category_color(COLOR_FEEDBACK)
        self.inputs.new("BlenJoySocketEvent", "Trigger")
        self.inputs.new("BlenJoySocketFloat", "Intensity").default_value = 0.75
        self.inputs.new("BlenJoySocketFloat", "Duration (ms)").default_value = 70.0
        self.inputs.new("BlenJoySocketColor", "LED Color")

    def draw_buttons(self, _context, layout):
        layout.prop(self, "pattern", text="")

    def execute_action(self, ctx) -> bool:
        if not ctx.read_event(self.inputs["Trigger"]):
            return False

        intensity = max(0.0, min(1.0, ctx.read_float(self.inputs["Intensity"])))
        dur_ms = int(max(15.0, min(3000.0, ctx.read_float(self.inputs["Duration (ms)"]))))
        col = ctx.read_color(self.inputs["LED Color"])
        led_rgb = (int(col[0] * 255), int(col[1] * 255), int(col[2] * 255))

        pat_map = {
            "STEADY": HapticPattern.STEADY,
            "CLICK": HapticPattern.CLICK,
            "DOUBLE_PULSE": HapticPattern.DOUBLE_PULSE,
            "RAMP_DOWN": HapticPattern.RAMP_DOWN,
        }
        strength = int(intensity * 255)
        get_bridge().send_haptic(
            left_motor=strength,
            right_motor=min(255, int(strength * 0.9)),
            duration_ms=dur_ms,
            led_rgb=led_rgb,
            pattern=pat_map.get(self.pattern, HapticPattern.CLICK),
        )
        ctx.note_trigger("已发送手机震动")
        return True


class BlenJoyNodeDebug(BlenJoyNode):
    """Live wire inspector displaying real-time values inside the Node Editor."""

    bl_idname = "BlenJoyNodeDebug"
    bl_label = "实时调试监视器"
    bl_width_default = 215.0
    bj_is_action = True

    last_display: StringProperty(name="实时值", default="—", options={"SKIP_SAVE"})

    def init(self, _context):
        self.apply_category_color(COLOR_FEEDBACK)
        self.inputs.new("BlenJoySocketFloat", "Float")
        self.inputs.new("BlenJoySocketVector", "Vector")
        self.inputs.new("BlenJoySocketBool", "Bool")

    def draw_buttons(self, _context, layout):
        box = layout.box()
        box.label(text=self.last_display, icon="CONSOLE")

    def execute_action(self, ctx) -> bool:
        parts = []
        if self.inputs["Float"].is_linked:
            parts.append(f"F:{ctx.read_float(self.inputs['Float']):.3f}")
        if self.inputs["Vector"].is_linked:
            v = ctx.read_vector(self.inputs["Vector"])
            parts.append(f"V:({v.x:.2f},{v.y:.2f},{v.z:.2f})")
        if self.inputs["Bool"].is_linked:
            parts.append(f"B:{ctx.read_bool(self.inputs['Bool'])}")
        text = " | ".join(parts) if parts else "连接任意端口实时查看"
        if self.last_display != text:
            self.last_display = text
        return False


CLASSES = (
    BlenJoyNodeGetObjectProp,
    BlenJoyNodeObjectTransform,
    BlenJoyNodeObjectProperty,
    BlenJoyNodeTimeline,
    BlenJoyNodeSendHaptic,
    BlenJoyNodeDebug,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
