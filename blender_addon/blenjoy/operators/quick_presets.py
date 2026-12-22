"""One-click PS5 remote-control presets for instant Blender object interactivity (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, EnumProperty
from bpy.types import Operator

from ..core.runtime import request_hud_sync

PRESET_ITEMS = [
    ("RC_MOVER", "遥控载具 / 角色移动", "左摇杆移动、右摇杆转向、R2 加速、L2 倒退、× 跳跃、○ 复位"),
    ("TURNTABLE", "转台展示 / 检视", "左摇杆旋转、R2/L2 缩放、△ 显示隐藏、○ 复位旋转"),
    ("CINEMA_CAM", "虚拟摄像机 + 陀螺仪", "左摇杆推拉平移、右摇杆与陀螺仪视角、R2/L2 焦距、× 播放、Options 录关键帧"),
    ("STUDIO_LIGHT", "影棚灯光控制", "R2 线性调光、左摇杆移灯、○ 开关灯、△ 闪光脉冲"),
    ("SHAPE_KEYS", "形态键表情控制", "自动将网格形态键映射到 L2、R2、摇杆与功能键"),
]


def _add(obj, **kwargs):
    b = obj.blenjoy.bindings.add()
    for k, v in kwargs.items():
        setattr(b, k, v)
    return b


class BLENJOY_OT_apply_preset(Operator):
    bl_idname = "blenjoy.apply_preset"
    bl_label = "应用手柄控制预设"
    bl_description = "为当前激活物体一键填充即用型 PS5 手柄控制事件"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="预设方案", items=PRESET_ITEMS, default="RC_MOVER")
    replace_existing: BoolProperty(name="替换现有绑定", default=True)

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        obj = context.active_object
        obj.blenjoy.enabled = True
        if self.replace_existing:
            obj.blenjoy.bindings.clear()

        if self.preset == "RC_MOVER":
            obj.blenjoy.lightbar_color = (0.0, 0.78, 1.0)
            _add(obj, name="左右移动", input_source="LX", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="X", action_op="ADD", value_step=4.0, use_local_space=True)
            _add(obj, name="前后移动", input_source="LY", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="Y", action_op="ADD", value_step=4.0, use_local_space=True)
            _add(obj, name="水平转向", input_source="RX", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="Z", action_op="ADD", value_step=-110.0, use_local_space=True)
            _add(obj, name="涡轮加速", input_source="R2", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="Y", action_op="ADD", value_step=9.0, use_local_space=True)
            _add(obj, name="倒车后退", input_source="L2", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="Y", action_op="ADD", value_step=-6.0, use_local_space=True)
            _add(obj, name="弹跳上升", input_source="CROSS", trigger_mode="ON_PRESS",
                 target_type="LOCATION", axis_component="Z", action_op="SPRING_HOLD",
                 value_target=1.5, value_rest=0.0, smoothing=0.72, haptic_on_trigger=True)
            _add(obj, name="高度归零", input_source="CIRCLE", trigger_mode="ON_PRESS",
                 target_type="LOCATION", axis_component="Z", action_op="RESET", value_rest=0.0, haptic_on_trigger=True)

        elif self.preset == "TURNTABLE":
            obj.blenjoy.lightbar_color = (0.65, 0.35, 1.0)
            _add(obj, name="水平旋转", input_source="LX", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="Z", action_op="ADD", value_step=120.0, use_local_space=False)
            _add(obj, name="俯仰倾斜", input_source="LY", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="X", action_op="ADD", value_step=-90.0, use_local_space=True)
            _add(obj, name="放大模型", input_source="R2", trigger_mode="ANALOG_DELTA",
                 target_type="SCALE", axis_component="UNIFORM", action_op="ADD", value_step=1.2,
                 use_clamp=True, value_min=0.1, value_max=5.0)
            _add(obj, name="缩小模型", input_source="L2", trigger_mode="ANALOG_DELTA",
                 target_type="SCALE", axis_component="UNIFORM", action_op="ADD", value_step=-1.2,
                 use_clamp=True, value_min=0.1, value_max=5.0)
            _add(obj, name="显示/隐藏", input_source="TRIANGLE", trigger_mode="ON_PRESS",
                 target_type="VISIBILITY", action_op="TOGGLE", haptic_on_trigger=True)
            _add(obj, name="复位角度", input_source="CIRCLE", trigger_mode="ON_PRESS",
                 target_type="ROTATION", axis_component="Z", action_op="RESET", value_rest=0.0)

        elif self.preset == "CINEMA_CAM":
            obj.blenjoy.lightbar_color = (1.0, 0.45, 0.1)
            _add(obj, name="左右横移", input_source="LX", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="X", action_op="ADD", value_step=3.5, use_local_space=True)
            _add(obj, name="前后推拉", input_source="LY", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="Z", action_op="ADD", value_step=-3.5, use_local_space=True)
            _add(obj, name="左右摇镜", input_source="RX", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="Z", action_op="ADD", value_step=-75.0, use_local_space=False)
            _add(obj, name="上下俯仰", input_source="RY", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="X", action_op="ADD", value_step=60.0, use_local_space=True)
            _add(obj, name="陀螺仪俯仰", input_source="GYRO_X", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="X", action_op="ADD", value_step=45.0, use_local_space=True)
            _add(obj, name="陀螺仪偏航", input_source="GYRO_Y", trigger_mode="ANALOG_DELTA",
                 target_type="ROTATION", axis_component="Z", action_op="ADD", value_step=45.0, use_local_space=False)
            if obj.type == "CAMERA":
                _add(obj, name="拉近焦距", input_source="R2", trigger_mode="ANALOG_DELTA",
                     target_type="DATA_PATH", data_path="data.lens", action_op="ADD", value_step=40.0,
                     use_clamp=True, value_min=14.0, value_max=200.0)
                _add(obj, name="拉远焦距", input_source="L2", trigger_mode="ANALOG_DELTA",
                     target_type="DATA_PATH", data_path="data.lens", action_op="ADD", value_step=-40.0,
                     use_clamp=True, value_min=14.0, value_max=200.0)
            _add(obj, name="播放/暂停", input_source="CROSS", trigger_mode="ON_PRESS",
                 target_type="TIMELINE", timeline_action="PLAY_PAUSE", haptic_on_trigger=True)
            _add(obj, name="录制开关", input_source="OPTIONS", trigger_mode="ON_PRESS",
                 target_type="TIMELINE", timeline_action="TOGGLE_RECORD", haptic_on_trigger=True)

        elif self.preset == "STUDIO_LIGHT":
            obj.blenjoy.lightbar_color = (1.0, 0.85, 0.2)
            _add(obj, name="亮度调节", input_source="R2", trigger_mode="ANALOG_MAP",
                 target_type="DATA_PATH", data_path="data.energy", action_op="MAP_RANGE",
                 value_min=0.0, value_max=1000.0, smoothing=0.65)
            _add(obj, name="灯光 X 移动", input_source="LX", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="X", action_op="ADD", value_step=4.0, use_local_space=False)
            _add(obj, name="灯光 Y 移动", input_source="LY", trigger_mode="ANALOG_DELTA",
                 target_type="LOCATION", axis_component="Y", action_op="ADD", value_step=4.0, use_local_space=False)
            _add(obj, name="灯光开关", input_source="CIRCLE", trigger_mode="ON_PRESS",
                 target_type="DATA_PATH", data_path="data.energy", action_op="TOGGLE",
                 value_min=0.0, value_max=500.0, haptic_on_trigger=True)
            _add(obj, name="爆闪脉冲", input_source="TRIANGLE", trigger_mode="ON_PRESS",
                 target_type="DATA_PATH", data_path="data.energy", action_op="SPRING_HOLD",
                 value_target=2500.0, value_rest=200.0, smoothing=0.5, haptic_on_trigger=True)

        elif self.preset == "SHAPE_KEYS":
            obj.blenjoy.lightbar_color = (0.15, 0.95, 0.65)
            sk = getattr(obj.data, "shape_keys", None)
            if not sk or len(sk.key_blocks) <= 1:
                self.report({"WARNING"}, "该物体没有可绑定的非基型形态键")
                return {"CANCELLED"}
            slots = ["R2", "L2", "LY", "RY", "CROSS", "CIRCLE"]
            for idx, kb in enumerate(sk.key_blocks[1 : 1 + len(slots)]):
                inp = slots[idx]
                is_analog = inp in {"R2", "L2", "LY", "RY"}
                _add(
                    obj,
                    name=f"形态:{kb.name}",
                    input_source=inp,
                    trigger_mode="ANALOG_MAP" if is_analog else "ON_PRESS",
                    target_type="SHAPE_KEY",
                    shape_key_name=kb.name,
                    action_op="MAP_RANGE" if is_analog else "SPRING_HOLD",
                    value_min=0.0,
                    value_max=1.0,
                    value_target=1.0,
                    value_rest=0.0,
                    smoothing=0.6,
                )

        obj.blenjoy.active_binding_index = 0
        request_hud_sync(context)
        self.report({"INFO"}, f"已为「{obj.name}」应用 BlenJoy 预设方案")
        return {"FINISHED"}


CLASSES = (BLENJOY_OT_apply_preset,)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
