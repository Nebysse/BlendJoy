"""1-Click BlenJoy Logic Tree Templates for instant visual node-based PS5 & Gyro control (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.props import EnumProperty
from bpy.types import Operator

TEMPLATE_ITEMS = [
    ("RC_CONTROLLER", "遥控载具 / 角色逻辑树", "左摇杆移动、右摇杆转向、× 跳跃并触发手机震动"),
    ("MULTI_OBJECT_DEMO", "多物体 + 灯光 + 震动预警", "单棵逻辑树同时驱动网格、灯光功率、可见性与超载震动提示"),
    ("GYRO_CAMERA", "陀螺仪体感摄像机", "手机 6 轴绝对姿态实时镜像相机朝向，R2 平滑变焦，× 播放，Options 录制"),
    ("SHADER_MATERIAL_FX", "材质发光与计数器特效", "R2 驱动 BSDF 发光强度，×/○ 增减计数写入自定义属性并实时监控"),
]


def _pick_target_object(context, preferred_type: str | None = None):
    active = getattr(context, "active_object", None)
    if active is not None and (preferred_type is None or active.type == preferred_type):
        return active
    if preferred_type is not None:
        for obj in context.scene.objects:
            if obj.type == preferred_type:
                return obj
    if active is not None:
        return active
    return context.scene.objects[0] if len(context.scene.objects) > 0 else None


def _show_tree_in_editor(context, tree) -> None:
    wm = getattr(context, "window_manager", None)
    if wm is None:
        return
    for win in wm.windows:
        if not win.screen:
            continue
        for area in win.screen.areas:
            if area.type == "NODE_EDITOR":
                space = area.spaces.active
                if space and space.tree_type == "BlenJoyNodeTree":
                    space.node_tree = tree
                    return


def _new_node(tree, bl_idname: str, loc: tuple[float, float], label: str = ""):
    node = tree.nodes.new(bl_idname)
    node.location = loc
    if label:
        node.label = label
    return node


class BLENJOY_OT_create_logic_tree_template(Operator):
    bl_idname = "blenjoy.create_logic_tree_template"
    bl_label = "一键生成 BlenJoy 逻辑树"
    bl_description = "生成即用型可视化 BlenJoy 逻辑节点树并自动连接到场景物体"
    bl_options = {"REGISTER", "UNDO"}

    template: EnumProperty(name="模板", items=TEMPLATE_ITEMS, default="RC_CONTROLLER")

    def execute(self, context):
        name_map = {
            "RC_CONTROLLER": "BlenJoy 遥控载具逻辑",
            "MULTI_OBJECT_DEMO": "BlenJoy 多物体联动逻辑",
            "GYRO_CAMERA": "BlenJoy 陀螺仪摄像机逻辑",
            "SHADER_MATERIAL_FX": "BlenJoy 材质特效逻辑",
        }
        tree = bpy.data.node_groups.new(name_map.get(self.template, "BlenJoy 逻辑树"), "BlenJoyNodeTree")
        tree.blenjoy_enabled = True
        links = tree.links

        if self.template == "RC_CONTROLLER":
            tree.blenjoy_lightbar_color = (0.0, 0.78, 1.0)
            obj = _pick_target_object(context)

            n_obj = _new_node(tree, "BlenJoyNodeObjectRef", (-320, 320), "主角物体")
            n_obj.target_object = obj

            n_ls = _new_node(tree, "BlenJoyNodePS5Stick", (-440, 110), "摇杆移动")
            n_ls.stick = "LEFT"
            n_move = _new_node(tree, "BlenJoyNodeObjectTransform", (220, 180), "局部平面移动")
            n_move.transform_type = "LOCATION"
            n_move.mode = "ADD_DT"
            n_move.use_local_space = True
            n_move.inputs["Speed"].default_value = 4.5
            links.new(n_obj.outputs["Object"], n_move.inputs["Object"])
            links.new(n_ls.outputs["Vector"], n_move.inputs["Vector"])

            n_rs = _new_node(tree, "BlenJoyNodePS5Stick", (-440, -140), "水平转向")
            n_rs.stick = "RIGHT"
            n_rs.invert_x = True
            n_yaw_vec = _new_node(tree, "BlenJoyNodeCombineXYZ", (-110, -140), "绕 Z 轴转向")
            n_rot = _new_node(tree, "BlenJoyNodeObjectTransform", (220, -80), "旋转转向")
            n_rot.transform_type = "ROTATION_DEG"
            n_rot.mode = "ADD_DT"
            n_rot.inputs["Speed"].default_value = 110.0
            links.new(n_obj.outputs["Object"], n_rot.inputs["Object"])
            links.new(n_rs.outputs["X"], n_yaw_vec.inputs["Z"])
            links.new(n_yaw_vec.outputs["Vector"], n_rot.inputs["Vector"])

            n_btn = _new_node(tree, "BlenJoyNodePS5Button", (-440, -370), "跳跃上升")
            n_btn.button = "CROSS"
            n_jump_vec = _new_node(tree, "BlenJoyNodeCombineXYZ", (-110, -370), "向上位移")
            n_jump_vec.inputs["Z"].default_value = 1.0
            n_jump = _new_node(tree, "BlenJoyNodeObjectTransform", (220, -340), "Z 轴跃升 +1")
            n_jump.transform_type = "LOCATION"
            n_jump.mode = "ADD_STEP"
            n_jump.inputs["Speed"].default_value = 1.0
            n_hap = _new_node(tree, "BlenJoyNodeSendHaptic", (520, -340), "跳跃震动")
            n_hap.pattern = "CLICK"
            links.new(n_btn.outputs["On Press"], n_jump.inputs["Exec (Optional)"])
            links.new(n_obj.outputs["Object"], n_jump.inputs["Object"])
            links.new(n_jump_vec.outputs["Vector"], n_jump.inputs["Vector"])
            links.new(n_jump.outputs["Done"], n_hap.inputs["Trigger"])

        elif self.template == "MULTI_OBJECT_DEMO":
            tree.blenjoy_lightbar_color = (1.0, 0.55, 0.1)
            mesh_obj = _pick_target_object(context, "MESH")
            light_obj = _pick_target_object(context, "LIGHT")

            n_ls = _new_node(tree, "BlenJoyNodePS5Stick", (-460, 260), "移动模型")
            n_move = _new_node(tree, "BlenJoyNodeObjectTransform", (240, 260), "驱动模型位移")
            n_move.inputs["Object"].default_value = mesh_obj
            n_move.inputs["Speed"].default_value = 4.0
            links.new(n_ls.outputs["Vector"], n_move.inputs["Vector"])

            n_r2 = _new_node(tree, "BlenJoyNodePS5Trigger", (-460, -10), "灯光亮度")
            n_r2.trigger = "R2"
            n_map = _new_node(tree, "BlenJoyNodeMapRange", (-210, 40), "映射 0..1000W")
            n_map.inputs["To Min"].default_value = 0.0
            n_map.inputs["To Max"].default_value = 1000.0
            n_smooth = _new_node(tree, "BlenJoyNodeSmooth", (20, 40), "平滑调光")
            n_smooth.smoothing = 0.7
            n_light = _new_node(tree, "BlenJoyNodeObjectProperty", (260, 40), "控制灯光功率")
            n_light.target_type = "DATA_PATH"
            n_light.prop_path = "data.energy"
            n_light.operation = "SET"
            n_light.inputs["Object"].default_value = light_obj

            n_cmp = _new_node(tree, "BlenJoyNodeCompare", (-210, -210), "高能预警 > 0.85")
            n_cmp.operator = "GT"
            n_cmp.inputs["B"].default_value = 0.85
            n_hap = _new_node(tree, "BlenJoyNodeSendHaptic", (260, -210), "过载双震提醒")
            n_hap.pattern = "DOUBLE_PULSE"
            n_hap.inputs["LED Color"].default_value = (1.0, 0.3, 0.05, 1.0)

            links.new(n_r2.outputs["Value"], n_map.inputs["Value"])
            links.new(n_map.outputs["Result"], n_smooth.inputs["Float In"])
            links.new(n_smooth.outputs["Float Out"], n_light.inputs["Value"])
            links.new(n_r2.outputs["Value"], n_cmp.inputs["A"])
            links.new(n_cmp.outputs["On True"], n_hap.inputs["Trigger"])

            n_tri = _new_node(tree, "BlenJoyNodePS5Button", (-460, -340), "显示/隐藏")
            n_tri.button = "TRIANGLE"
            n_vis = _new_node(tree, "BlenJoyNodeObjectProperty", (260, -400), "切换模型可见性")
            n_vis.target_type = "VISIBILITY"
            n_vis.operation = "TOGGLE"
            n_vis.inputs["Object"].default_value = mesh_obj
            links.new(n_tri.outputs["On Press"], n_vis.inputs["Exec (Optional)"])

        elif self.template == "GYRO_CAMERA":
            tree.blenjoy_lightbar_color = (0.15, 0.92, 0.65)
            cam_obj = _pick_target_object(context, "CAMERA")

            n_cam = _new_node(tree, "BlenJoyNodeObjectRef", (-480, 320), "场景摄像机")
            n_cam.target_object = cam_obj

            # 6-DoF Phone Orientation -> Smooth -> Camera Rotation (absolute tracking!)
            n_gyro = _new_node(tree, "BlenJoyNodePS5Gyro", (-480, 100), "手机 6 轴体感")
            n_sm_rot = _new_node(tree, "BlenJoyNodeSmooth", (-170, 120), "姿态防抖平滑")
            n_sm_rot.smoothing = 0.55
            n_rot = _new_node(tree, "BlenJoyNodeObjectTransform", (180, 140), "体感镜像视角")
            n_rot.transform_type = "ROTATION_DEG"
            n_rot.mode = "SET"
            n_rot.inputs["Speed"].default_value = 1.0
            links.new(n_cam.outputs["Object"], n_rot.inputs["Object"])
            links.new(n_gyro.outputs["Orientation (Deg)"], n_sm_rot.inputs["Vector In"])
            links.new(n_sm_rot.outputs["Vector Out"], n_rot.inputs["Vector"])

            # R2 -> Smooth Focal Length (24..135mm)
            n_r2 = _new_node(tree, "BlenJoyNodePS5Trigger", (-480, -140), "镜头变焦")
            n_map = _new_node(tree, "BlenJoyNodeMapRange", (-210, -140), "24..135 mm")
            n_map.inputs["To Min"].default_value = 24.0
            n_map.inputs["To Max"].default_value = 135.0
            n_sm = _new_node(tree, "BlenJoyNodeSmooth", (10, -140), "平滑变焦")
            n_lens = _new_node(tree, "BlenJoyNodeObjectProperty", (240, -140), "相机焦距")
            n_lens.target_type = "DATA_PATH"
            n_lens.prop_path = "data.lens"
            links.new(n_cam.outputs["Object"], n_lens.inputs["Object"])
            links.new(n_r2.outputs["Value"], n_map.inputs["Value"])
            links.new(n_map.outputs["Result"], n_sm.inputs["Float In"])
            links.new(n_sm.outputs["Float Out"], n_lens.inputs["Value"])

            # Cross -> Play/Pause, Options -> Toggle Keyframe Recording
            n_play = _new_node(tree, "BlenJoyNodePS5Button", (-480, -360), "播放/暂停")
            n_play.button = "CROSS"
            n_rec = _new_node(tree, "BlenJoyNodePS5Button", (-230, -360), "录制关键帧")
            n_rec.button = "OPTIONS"
            n_time = _new_node(tree, "BlenJoyNodeTimeline", (240, -360), "时间轴控制")
            links.new(n_play.outputs["On Press"], n_time.inputs["Play / Pause"])
            links.new(n_rec.outputs["On Press"], n_time.inputs["Toggle Record"])

        elif self.template == "SHADER_MATERIAL_FX":
            tree.blenjoy_lightbar_color = (0.72, 0.32, 1.0)
            obj = _pick_target_object(context, "MESH")

            n_obj = _new_node(tree, "BlenJoyNodeObjectRef", (-420, 260), "目标网格")
            n_obj.target_object = obj

            n_r2 = _new_node(tree, "BlenJoyNodePS5Trigger", (-420, 60), "发光强度")
            n_map = _new_node(tree, "BlenJoyNodeMapRange", (-160, 60), "映射 0..15")
            n_map.inputs["To Max"].default_value = 15.0
            n_em = _new_node(tree, "BlenJoyNodeObjectProperty", (180, 60), "BSDF 自发光")
            n_em.target_type = "MATERIAL_BSDF"
            n_em.bsdf_input = "Emission Strength"
            links.new(n_obj.outputs["Object"], n_em.inputs["Object"])
            links.new(n_r2.outputs["Value"], n_map.inputs["Value"])
            links.new(n_map.outputs["Result"], n_em.inputs["Value"])

            n_inc = _new_node(tree, "BlenJoyNodePS5Button", (-420, -180), "计数 +1")
            n_inc.button = "CROSS"
            n_dec = _new_node(tree, "BlenJoyNodePS5Button", (-420, -370), "计数 -1")
            n_dec.button = "CIRCLE"
            n_cnt = _new_node(tree, "BlenJoyNodeCounter", (-140, -240), "连击计数器")
            n_cp = _new_node(tree, "BlenJoyNodeObjectProperty", (180, -220), "写入自定义属性")
            n_cp.target_type = "CUSTOM_PROP"
            n_cp.prop_path = "combo_score"
            n_dbg = _new_node(tree, "BlenJoyNodeDebug", (180, -430), "实时数值监视")

            links.new(n_inc.outputs["On Press"], n_cnt.inputs["Increment"])
            links.new(n_dec.outputs["On Press"], n_cnt.inputs["Decrement"])
            links.new(n_obj.outputs["Object"], n_cp.inputs["Object"])
            links.new(n_cnt.outputs["Value"], n_cp.inputs["Value"])
            links.new(n_cnt.outputs["Value"], n_dbg.inputs["Float"])

        _show_tree_in_editor(context, tree)
        from ..core.runtime import request_hud_sync

        request_hud_sync(context)
        self.report({"INFO"}, f"已生成逻辑树「{tree.name}」，请切换编辑器为「BlenJoy 逻辑编辑器」查看！")
        return {"FINISHED"}


CLASSES = (BLENJOY_OT_create_logic_tree_template,)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
