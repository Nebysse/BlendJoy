"""Blender UI Panels: 3D Viewport N-Panel ('BlenJoy') & Object Properties Tab (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.types import Panel

from ..core.native_bridge import get_bridge
from ..core.protocol import ANALOG_INPUT_IDS, ButtonBit
from ..core.runtime import get_runtime


def _draw_binding_editor(layout, context, obj) -> None:
    cfg = obj.blenjoy
    scn = context.scene.blenjoy

    header = layout.row(align=True)
    header.prop(cfg, "enabled", text="启用此物体遥控")
    header.prop(cfg, "lightbar_color", text="")

    sub_opt = layout.row(align=True)
    sub_opt.prop(cfg, "only_when_selected")
    sub_opt.operator("blenjoy.sync_hud", text="同步手机提示", icon="FILE_REFRESH")

    # One-click presets bar
    preset_box = layout.box()
    preset_box.label(text="一键物体控制预设：", icon="PRESET")
    p_row = preset_box.row(align=True)
    for pid, label in (
        ("RC_MOVER", "遥控移动"),
        ("TURNTABLE", "转台展示"),
        ("CINEMA_CAM", "陀螺仪相机"),
        ("STUDIO_LIGHT", "灯光控制"),
    ):
        op = p_row.operator("blenjoy.apply_preset", text=label)
        op.preset = pid
        op.replace_existing = True
    if getattr(obj.data, "shape_keys", None):
        op_sk = preset_box.operator("blenjoy.apply_preset", text="一键绑定形态键", icon="SHAPEKEY_DATA")
        op_sk.preset = "SHAPE_KEYS"
        op_sk.replace_existing = True

    list_row = layout.row()
    list_row.template_list(
        "BLENJOY_UL_bindings",
        "",
        cfg,
        "bindings",
        cfg,
        "active_binding_index",
        rows=4,
    )
    col_ops = list_row.column(align=True)
    col_ops.operator("blenjoy.add_binding", icon="ADD", text="")
    col_ops.operator("blenjoy.remove_binding", icon="REMOVE", text="")
    col_ops.separator()
    col_ops.operator("blenjoy.duplicate_binding", icon="DUPLICATE", text="")
    col_ops.separator()
    up = col_ops.operator("blenjoy.move_binding", icon="TRIA_UP", text="")
    up.direction = "UP"
    dn = col_ops.operator("blenjoy.move_binding", icon="TRIA_DOWN", text="")
    dn.direction = "DOWN"

    idx = cfg.active_binding_index
    if not (0 <= idx < len(cfg.bindings)):
        layout.label(text="点击「+」或上方预设添加按键事件。", icon="INFO")
        return

    b = cfg.bindings[idx]
    box = layout.box()

    row = box.row(align=True)
    row.prop(b, "name", text="事件")
    learn_text = "监听中... (取消)" if scn.learning_active else "按键学习"
    learn_icon = "RADIOBUT_ON" if scn.learning_active else "EYEDROPPER"
    row.operator("blenjoy.learn_input", text=learn_text, icon=learn_icon, depress=scn.learning_active)

    col = box.column(align=True)
    col.prop(b, "input_source")
    row_mod = col.row(align=True)
    row_mod.prop(b, "trigger_mode")
    row_mod.prop(b, "modifier_button", text="组合")

    box.separator(factor=0.5)
    tcol = box.column(align=True)
    tcol.prop(b, "target_type")

    if b.target_type in {"LOCATION", "ROTATION", "SCALE"}:
        r = tcol.row(align=True)
        r.prop(b, "axis_component")
        if b.target_type in {"LOCATION", "ROTATION"}:
            r.prop(b, "use_local_space", toggle=True)
    elif b.target_type == "CUSTOM_PROP":
        tcol.prop(b, "custom_prop_name")
    elif b.target_type == "DATA_PATH":
        r = tcol.row(align=True)
        r.prop(b, "data_path", text="路径")
        r.menu("BLENJOY_MT_common_paths", text="", icon="DOWNARROW_HLT")
    elif b.target_type == "SHAPE_KEY":
        tcol.prop(b, "shape_key_name")
    elif b.target_type == "TIMELINE":
        tcol.prop(b, "timeline_action")
    elif b.target_type == "PYTHON_EXPR":
        tcol.prop(b, "python_expr")

    if b.target_type not in {"TIMELINE", "PYTHON_EXPR"}:
        box.separator(factor=0.5)
        acol = box.column(align=True)
        acol.prop(b, "action_op")

        if b.action_op == "ADD":
            lbl = "速度 / 秒" if (b.trigger_mode in {"ANALOG_DELTA", "WHILE_HELD"} or b.input_source in ANALOG_INPUT_IDS) else "单次步长"
            acol.prop(b, "value_step", text=lbl)
        elif b.action_op == "SET":
            acol.prop(b, "value_target")
        elif b.action_op == "RESET":
            acol.prop(b, "value_rest")
        elif b.action_op in {"TOGGLE", "MAP_RANGE"}:
            r = acol.row(align=True)
            r.prop(b, "value_min", text="最小 / A")
            r.prop(b, "value_max", text="最大 / B")
        elif b.action_op == "SPRING_HOLD":
            r = acol.row(align=True)
            r.prop(b, "value_rest", text="初始值")
            r.prop(b, "value_target", text="按住目标")

        opt_row = acol.row(align=True)
        opt_row.prop(b, "invert_input", toggle=True)
        opt_row.prop(b, "use_clamp", toggle=True)
        if b.use_clamp and b.action_op not in {"TOGGLE", "MAP_RANGE"}:
            cr = acol.row(align=True)
            cr.prop(b, "value_min", text="下限")
            cr.prop(b, "value_max", text="上限")

        if b.trigger_mode == "ANALOG_MAP" or b.action_op == "SPRING_HOLD":
            acol.prop(b, "smoothing", slider=True)

    hrow = box.row(align=True)
    hrow.prop(b, "haptic_on_trigger", text="手机震动", icon="FORCE_HARMONIC")
    if b.haptic_on_trigger:
        hrow.prop(b, "haptic_intensity", text="强度", slider=True)
        hrow.prop(b, "haptic_duration_ms", text="ms")


class BLENJOY_PT_connection(Panel):
    bl_label = "BlenJoy 蓝牙连接桥 (C DLL)"
    bl_idname = "BLENJOY_PT_connection"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlenJoy"

    def draw(self, context):
        layout = self.layout
        scn = context.scene.blenjoy
        bridge = get_bridge()
        st = bridge.get_status()

        info_box = layout.box()
        if not st.dll_loaded:
            info_box.label(text="原生 C DLL 未加载", icon="ERROR")
            if st.last_error:
                info_box.label(text=st.last_error[:48])
        else:
            row = info_box.row()
            row.label(text=f"blenjoy_bt.dll v{st.dll_version}", icon="PLUGIN")
            if st.client_connected:
                row.label(text="已连接", icon="LINKED")
            elif st.running:
                row.label(text="监听中", icon="RADIOBUT_ON")
            else:
                row.label(text="已停止", icon="RADIOBUT_OFF")

            if st.local_bt_name:
                info_box.label(text=f"本机蓝牙: {st.local_bt_name} ({st.local_bt_addr})", icon="URL")

            if st.running:
                details = []
                if st.bt_listening:
                    details.append(f"蓝牙 RFCOMM 通道 {st.bt_rfcomm_channel}")
                if st.tcp_listening:
                    details.append(f"TCP :{st.tcp_port}")
                info_box.label(text="监听端口: " + " | ".join(details), icon="CHECKMARK")

            if st.client_connected:
                link = "蓝牙" if st.client_is_bt else "TCP/USB"
                snap = get_runtime().latest_snapshot
                info_box.label(
                    text=f"手机: {st.client_name} [{link}] {st.packets_per_sec:.0f}Hz 电量:{snap.battery_pct}%",
                    icon="CONSOLE",
                )
            elif st.last_error:
                info_box.label(text=f"提示: {st.last_error[:52]}", icon="INFO")

        col = layout.column(align=True)
        if not st.running:
            col.prop(scn, "transport_mode", text="模式")
            if scn.transport_mode in {"DUAL", "BT_RFCOMM"}:
                col.prop(scn, "bt_service_name")
            if scn.transport_mode in {"DUAL", "TCP"}:
                col.prop(scn, "tcp_port")
            col.scale_y = 1.3
            col.operator("blenjoy.start_server", text="启动蓝牙手柄服务", icon="PLAY")
        else:
            row = col.row(align=True)
            row.scale_y = 1.25
            row.operator("blenjoy.stop_server", text="停止服务", icon="PAUSE")
            row.operator("blenjoy.test_haptic", text="震动测试", icon="FORCE_HARMONIC")

        opt_box = layout.box()
        r1 = opt_box.row(align=True)
        r1.prop(scn, "record_keyframes", toggle=True, icon="REC")
        r1.prop(scn, "show_viewport_hud", toggle=True, icon="OVERLAY")
        r2 = opt_box.row(align=True)
        r2.prop(scn, "stick_deadzone", slider=True)
        r2.prop(scn, "poll_hz")
        opt_box.prop(scn, "sync_hud_to_phone")

        if st.running:
            snap = get_runtime().latest_snapshot
            mon = layout.box()
            mon.label(text="PS5 手柄与陀螺仪实时监控", icon="VIEW_PAN")
            grid = mon.grid_flow(columns=2, even_columns=True, align=True)
            grid.label(text=f"左摇杆: {snap.lx:+.2f}, {snap.ly:+.2f}")
            grid.label(text=f"右摇杆: {snap.rx:+.2f}, {snap.ry:+.2f}")
            grid.label(text=f"扳机 L2:{snap.l2:.2f} R2:{snap.r2:.2f}")
            grid.label(text=f"角速度: {snap.gyro_x:+.1f},{snap.gyro_y:+.1f}")
            if snap.gyro_active:
                mon.label(
                    text=f"体感姿态: 俯仰 {snap.orient_pitch:+.1f}°  偏航 {snap.orient_yaw:+.1f}°  翻滚 {snap.orient_roll:+.1f}°",
                    icon="ORIENTATION_GIMBAL",
                )
            else:
                mon.label(text="体感陀螺仪: 未开启（在手机顶部点击「陀螺仪」）", icon="ORIENTATION_GIMBAL")
            pressed = [b.name for b in ButtonBit if snap.buttons & (1 << b.value)]
            mon.label(text="当前按键: " + ("、".join(pressed) if pressed else "无"))


class BLENJOY_PT_logic_trees(Panel):
    bl_label = "BlenJoy 逻辑节点树"
    bl_idname = "BLENJOY_PT_logic_trees"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlenJoy"

    def draw(self, context):
        layout = self.layout
        trees = [ng for ng in bpy.data.node_groups if ng.bl_idname == "BlenJoyNodeTree"]

        box = layout.box()
        box.label(text="编辑器类型 → BlenJoy 逻辑编辑器", icon="NODETREE")
        if not trees:
            box.label(text="尚无逻辑树，可点击下方一键生成模板：", icon="INFO")
        else:
            for tr in trees:
                row = box.row(align=True)
                row.prop(tr, "blenjoy_enabled", text="")
                row.label(text=f"{tr.name} ({len(tr.nodes)} 节点)", icon="NODETREE")
                row.prop(tr, "blenjoy_lightbar_color", text="")
            box.operator("blenjoy.reset_logic_state", text="重置逻辑树运行状态", icon="LOOP_BACK")

        col = layout.column(align=True)
        col.label(text="一键生成逻辑树模板：", icon="PRESET")
        r1 = col.row(align=True)
        op1 = r1.operator("blenjoy.create_logic_tree_template", text="遥控载具逻辑")
        op1.template = "RC_CONTROLLER"
        op2 = r1.operator("blenjoy.create_logic_tree_template", text="多物体+灯光")
        op2.template = "MULTI_OBJECT_DEMO"
        r2 = col.row(align=True)
        op3 = r2.operator("blenjoy.create_logic_tree_template", text="陀螺仪摄像机")
        op3.template = "GYRO_CAMERA"
        op4 = r2.operator("blenjoy.create_logic_tree_template", text="材质与计数特效")
        op4.template = "SHADER_MATERIAL_FX"


class BLENJOY_PT_object_events(Panel):
    bl_label = "快捷单物体控制事件"
    bl_idname = "BLENJOY_PT_object_events"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "BlenJoy"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        if obj is None:
            layout.label(text="请先选中一个物体以添加快捷控制事件。", icon="INFO")
            return
        _draw_binding_editor(layout, context, obj)


class BLENJOY_PT_object_properties_tab(Panel):
    bl_label = "BlenJoy PS5 手柄控制事件"
    bl_idname = "BLENJOY_PT_object_properties_tab"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        obj = context.object
        if obj is None:
            return
        _draw_binding_editor(self.layout, context, obj)


CLASSES = (
    BLENJOY_PT_connection,
    BLENJOY_PT_logic_trees,
    BLENJOY_PT_object_events,
    BLENJOY_PT_object_properties_tab,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
