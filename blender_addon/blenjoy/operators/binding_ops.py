"""Operators for authoring, learning, and managing per-object controller event bindings (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Operator

from ..core.runtime import request_hud_sync


class BLENJOY_OT_add_binding(Operator):
    bl_idname = "blenjoy.add_binding"
    bl_label = "添加控制事件"
    bl_description = "为当前激活物体添加一条 PS5 手柄按键/摇杆控制事件"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        obj = context.active_object
        item = obj.blenjoy.bindings.add()
        idx = len(obj.blenjoy.bindings)
        item.name = f"控制事件 {idx}"
        item.input_source = "CROSS"
        item.trigger_mode = "ON_PRESS"
        item.target_type = "LOCATION"
        item.axis_component = "Z"
        item.action_op = "ADD"
        item.value_step = 0.5
        obj.blenjoy.active_binding_index = idx - 1
        request_hud_sync(context)
        return {"FINISHED"}


class BLENJOY_OT_remove_binding(Operator):
    bl_idname = "blenjoy.remove_binding"
    bl_label = "删除控制事件"
    bl_description = "删除当前选中的手柄控制事件"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and len(obj.blenjoy.bindings) > 0

    def execute(self, context):
        obj = context.active_object
        idx = obj.blenjoy.active_binding_index
        if 0 <= idx < len(obj.blenjoy.bindings):
            obj.blenjoy.bindings.remove(idx)
            obj.blenjoy.active_binding_index = max(0, min(idx, len(obj.blenjoy.bindings) - 1))
            request_hud_sync(context)
        return {"FINISHED"}


class BLENJOY_OT_duplicate_binding(Operator):
    bl_idname = "blenjoy.duplicate_binding"
    bl_label = "复制控制事件"
    bl_description = "复制当前选中的控制事件"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and 0 <= obj.blenjoy.active_binding_index < len(obj.blenjoy.bindings)

    def execute(self, context):
        obj = context.active_object
        src = obj.blenjoy.bindings[obj.blenjoy.active_binding_index]
        dst = obj.blenjoy.bindings.add()
        for prop in src.bl_rna.properties:
            pid = prop.identifier
            if pid in {"rna_type", "runtime_toggle_state", "runtime_smoothed", "runtime_initialized"}:
                continue
            try:
                setattr(dst, pid, getattr(src, pid))
            except Exception:
                pass
        dst.name = f"{src.name} 副本"
        obj.blenjoy.active_binding_index = len(obj.blenjoy.bindings) - 1
        request_hud_sync(context)
        return {"FINISHED"}


class BLENJOY_OT_move_binding(Operator):
    bl_idname = "blenjoy.move_binding"
    bl_label = "调整顺序"
    bl_description = "上移或下移当前选中的控制事件"
    bl_options = {"REGISTER", "UNDO"}

    direction: EnumProperty(
        items=[("UP", "上移", ""), ("DOWN", "下移", "")],
        default="UP",
    )

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and len(obj.blenjoy.bindings) > 1

    def execute(self, context):
        obj = context.active_object
        idx = obj.blenjoy.active_binding_index
        new_idx = idx - 1 if self.direction == "UP" else idx + 1
        if 0 <= new_idx < len(obj.blenjoy.bindings):
            obj.blenjoy.bindings.move(idx, new_idx)
            obj.blenjoy.active_binding_index = new_idx
            request_hud_sync(context)
        return {"FINISHED"}


class BLENJOY_OT_learn_input(Operator):
    bl_idname = "blenjoy.learn_input"
    bl_label = "按键自动学习"
    bl_description = "点击后在手机手柄上按任意按键或拨动摇杆/扳机，即可自动绑定"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and 0 <= obj.blenjoy.active_binding_index < len(obj.blenjoy.bindings)

    def execute(self, context):
        scn = context.scene.blenjoy
        if scn.learning_active:
            scn.learning_active = False
            self.report({"INFO"}, "已取消按键学习")
            return {"FINISHED"}

        obj = context.active_object
        scn.learning_active = True
        scn.learning_object_name = obj.name
        scn.learning_binding_index = obj.blenjoy.active_binding_index
        self.report({"INFO"}, "正在监听... 请直接按手机 PS5 手柄上的任意按键或摇杆！")
        return {"FINISHED"}


class BLENJOY_OT_pick_data_path(Operator):
    bl_idname = "blenjoy.pick_data_path"
    bl_label = "快捷填入常用属性路径"
    bl_description = "快速填充当前物体的常用 Blender RNA 数据路径"
    bl_options = {"REGISTER", "UNDO"}

    data_path: StringProperty(name="数据路径", default="")
    label: StringProperty(name="显示名称", default="")

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and 0 <= obj.blenjoy.active_binding_index < len(obj.blenjoy.bindings)

    def execute(self, context):
        obj = context.active_object
        binding = obj.blenjoy.bindings[obj.blenjoy.active_binding_index]
        binding.target_type = "DATA_PATH"
        binding.data_path = self.data_path
        if self.label:
            binding.name = self.label
        request_hud_sync(context)
        return {"FINISHED"}


class BLENJOY_MT_common_paths(bpy.types.Menu):
    bl_idname = "BLENJOY_MT_common_paths"
    bl_label = "快捷选择常用 RNA 属性"

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        if obj is None:
            return

        def _add(label: str, path: str):
            op = layout.operator("blenjoy.pick_data_path", text=label)
            op.data_path = path
            op.label = label

        if obj.type == "LIGHT":
            _add("灯光能量 (功率)", "data.energy")
            _add("灯光颜色 R", "data.color[0]")
            _add("灯光颜色 G", "data.color[1]")
            _add("灯光颜色 B", "data.color[2]")
            if hasattr(obj.data, "spot_size"):
                _add("聚光灯锥角", "data.spot_size")
            layout.separator()

        if obj.type == "CAMERA":
            _add("相机焦距 (mm)", "data.lens")
            _add("景深对焦距离", "data.dof.focus_distance")
            _add("景深光圈 F 值", "data.dof.aperture_fstop")
            layout.separator()

        if obj.type == "MESH" and obj.active_material and obj.active_material.use_nodes:
            nt = obj.active_material.node_tree
            if nt and "Principled BSDF" in nt.nodes:
                _add("材质粗糙度 (Roughness)", 'active_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value')
                _add("材质金属度 (Metallic)", 'active_material.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value')
                _add("材质自发光强度 (Emission)", 'active_material.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value')
                layout.separator()

        for mod in obj.modifiers:
            _add(f"修改器「{mod.name}」视口开关", f'modifiers["{mod.name}"].show_viewport')
            if mod.type == "ARRAY":
                _add(f"阵列「{mod.name}」数量", f'modifiers["{mod.name}"].count')
            elif mod.type == "SOLIDIFY":
                _add(f"实体化「{mod.name}」厚度", f'modifiers["{mod.name}"].thickness')
            elif mod.type == "BEVEL":
                _add(f"倒角「{mod.name}」宽度", f'modifiers["{mod.name}"].width')

        _add("物体视口颜色透明度", "color[3]")
        _add("通道编号 (Pass Index)", "pass_index")


CLASSES = (
    BLENJOY_OT_add_binding,
    BLENJOY_OT_remove_binding,
    BLENJOY_OT_duplicate_binding,
    BLENJOY_OT_move_binding,
    BLENJOY_OT_learn_input,
    BLENJOY_OT_pick_data_path,
    BLENJOY_MT_common_paths,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
