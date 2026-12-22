"""Shift+A Add Node menus and Node Editor N-Panel for BlenJoy Logic Trees (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.types import Menu, Operator, Panel

from ..core.native_bridge import get_bridge
from ..core.protocol import ButtonBit


def _add_node_op(layout, node_idname: str, label: str):
    op = layout.operator("node.add_node", text=label)
    op.type = node_idname
    op.use_transform = True
    return op


class BLENJOY_MT_add_input(Menu):
    bl_idname = "BLENJOY_MT_add_input"
    bl_label = "PS5 手柄与陀螺仪输入"

    def draw(self, _context):
        layout = self.layout
        _add_node_op(layout, "BlenJoyNodePS5Button", "PS5 按键输入 (× ○ □ △ / 十字键 / 肩键)")
        _add_node_op(layout, "BlenJoyNodePS5Stick", "PS5 摇杆输入 (左摇杆 / 右摇杆)")
        _add_node_op(layout, "BlenJoyNodePS5Trigger", "PS5 线性扳机 (L2 / R2)")
        _add_node_op(layout, "BlenJoyNodePS5Touchpad", "PS5 中央触控板")
        _add_node_op(layout, "BlenJoyNodePS5Gyro", "PS5 6 轴陀螺仪 / 体感姿态")
        layout.separator()
        _add_node_op(layout, "BlenJoyNodeTick", "每帧时钟 / 帧间隔 dt")
        _add_node_op(layout, "BlenJoyNodeObjectRef", "物体引用")
        _add_node_op(layout, "BlenJoyNodeConstant", "常量数值")


class BLENJOY_MT_add_logic(Menu):
    bl_idname = "BLENJOY_MT_add_logic"
    bl_label = "逻辑、数学与状态"

    def draw(self, _context):
        layout = self.layout
        _add_node_op(layout, "BlenJoyNodeMath", "数学运算")
        _add_node_op(layout, "BlenJoyNodeMapRange", "区间映射 (Map Range)")
        _add_node_op(layout, "BlenJoyNodeSmooth", "平滑阻尼 (Smooth)")
        layout.separator()
        _add_node_op(layout, "BlenJoyNodeToggle", "切换触发器 (Toggle)")
        _add_node_op(layout, "BlenJoyNodeCounter", "计数器 / 累加器")
        _add_node_op(layout, "BlenJoyNodeCompare", "条件比较 / 阈值事件")
        _add_node_op(layout, "BlenJoyNodeLogicGate", "逻辑门 (按键组合)")
        _add_node_op(layout, "BlenJoyNodeSwitch", "条件选择 (Switch)")
        _add_node_op(layout, "BlenJoyNodeCooldown", "冷却限频 (Cooldown)")
        layout.separator()
        _add_node_op(layout, "BlenJoyNodeCombineXYZ", "合并 XYZ 向量")
        _add_node_op(layout, "BlenJoyNodeSeparateXYZ", "拆分 XYZ 向量")


class BLENJOY_MT_add_object(Menu):
    bl_idname = "BLENJOY_MT_add_object"
    bl_label = "物体与场景控制"

    def draw(self, _context):
        layout = self.layout
        _add_node_op(layout, "BlenJoyNodeGetObjectProp", "读取物体属性")
        _add_node_op(layout, "BlenJoyNodeObjectTransform", "控制物体变换 (位置 / 旋转 / 缩放)")
        _add_node_op(layout, "BlenJoyNodeObjectProperty", "控制物体属性 (RNA / 自定义 / 材质 / 形态键)")
        layout.separator()
        _add_node_op(layout, "BlenJoyNodeTimeline", "时间轴控制")


class BLENJOY_MT_add_feedback(Menu):
    bl_idname = "BLENJOY_MT_add_feedback"
    bl_label = "手机震动反馈与调试"

    def draw(self, _context):
        layout = self.layout
        _add_node_op(layout, "BlenJoyNodeSendHaptic", "发送手机震动 / 灯条颜色")
        _add_node_op(layout, "BlenJoyNodeDebug", "实时调试监视器")


def _draw_node_add_menu(self, context):
    space = getattr(context, "space_data", None)
    if space is None or getattr(space, "tree_type", "") != "BlenJoyNodeTree":
        return
    layout = self.layout
    layout.menu("BLENJOY_MT_add_input", icon="EVENT_SPACEKEY")
    layout.menu("BLENJOY_MT_add_logic", icon="DRIVER")
    layout.menu("BLENJOY_MT_add_object", icon="OBJECT_DATA")
    layout.menu("BLENJOY_MT_add_feedback", icon="FORCE_HARMONIC")


class BLENJOY_OT_reset_logic_state(Operator):
    bl_idname = "blenjoy.reset_logic_state"
    bl_label = "重置逻辑树状态"
    bl_description = "重置所有切换器、计数器、平滑阻尼与冷却节点的运行状态"

    def execute(self, _context):
        from ..core.runtime import get_runtime

        get_runtime().logic_engine.reset_state()
        self.report({"INFO"}, "已重置 BlenJoy 逻辑树运行状态")
        return {"FINISHED"}


class BLENJOY_PT_node_editor_sidebar(Panel):
    bl_label = "BlenJoy 逻辑节点树"
    bl_idname = "BLENJOY_PT_node_editor_sidebar"
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "BlenJoy"

    @classmethod
    def poll(cls, context):
        space = getattr(context, "space_data", None)
        return space is not None and getattr(space, "tree_type", "") == "BlenJoyNodeTree"

    def draw(self, context):
        layout = self.layout
        space = context.space_data
        tree = getattr(space, "edit_tree", None) or getattr(space, "node_tree", None)
        bridge = get_bridge()
        st = bridge.get_status()

        srv = layout.box()
        row = srv.row(align=True)
        if not st.running:
            row.operator("blenjoy.start_server", text="启动蓝牙手柄服务", icon="PLAY")
        else:
            row.operator("blenjoy.stop_server", text="停止服务", icon="PAUSE")
            row.operator("blenjoy.test_haptic", text="震动测试", icon="FORCE_HARMONIC")

        if st.client_connected:
            link = "蓝牙" if st.client_is_bt else "TCP"
            srv.label(text=f"{st.client_name} [{link}] {st.packets_per_sec:.0f}Hz", icon="LINKED")
        elif st.running:
            srv.label(text=f"监听中 蓝牙Ch{st.bt_rfcomm_channel} | TCP:{st.tcp_port}", icon="RADIOBUT_ON")
        else:
            srv.label(text="服务未启动", icon="RADIOBUT_OFF")

        if tree is not None and tree.bl_idname == "BlenJoyNodeTree":
            tbox = layout.box()
            tbox.label(text=f"当前逻辑树: {tree.name}", icon="NODETREE")
            r = tbox.row(align=True)
            r.prop(tree, "blenjoy_enabled", toggle=True, icon="PLAY")
            r.prop(tree, "blenjoy_lightbar_color", text="")
            r2 = tbox.row(align=True)
            r2.prop(context.scene.blenjoy, "record_keyframes", toggle=True, icon="REC")
            r2.operator("blenjoy.reset_logic_state", text="重置状态", icon="LOOP_BACK")

        pbox = layout.box()
        pbox.label(text="一键生成逻辑树模板：", icon="PRESET")
        col = pbox.column(align=True)
        for tid, title in (
            ("RC_CONTROLLER", "遥控载具 / 角色逻辑树"),
            ("MULTI_OBJECT_DEMO", "多物体 + 灯光 + 震动预警逻辑树"),
            ("GYRO_CAMERA", "陀螺仪体感摄像机逻辑树"),
            ("SHADER_MATERIAL_FX", "材质发光 + 计数器特效逻辑树"),
        ):
            op = col.operator("blenjoy.create_logic_tree_template", text=title, icon="ADD")
            op.template = tid

        if st.running:
            from ..core.runtime import get_runtime

            snap = get_runtime().latest_snapshot
            mon = layout.box()
            mon.label(text="实时手柄与陀螺仪输入", icon="VIEW_PAN")
            mon.label(text=f"左摇杆 ({snap.lx:+.2f},{snap.ly:+.2f})  右摇杆 ({snap.rx:+.2f},{snap.ry:+.2f})")
            mon.label(text=f"L2: {snap.l2:.2f}  |  R2: {snap.r2:.2f}")
            if snap.gyro_active:
                mon.label(text=f"姿态 P:{snap.orient_pitch:+.1f}° Y:{snap.orient_yaw:+.1f}° R:{snap.orient_roll:+.1f}°")
            pressed = [b.name for b in ButtonBit if snap.buttons & (1 << b.value)]
            mon.label(text="按键: " + ("、".join(pressed) if pressed else "无"))


CLASSES = (
    BLENJOY_MT_add_input,
    BLENJOY_MT_add_logic,
    BLENJOY_MT_add_object,
    BLENJOY_MT_add_feedback,
    BLENJOY_OT_reset_logic_state,
    BLENJOY_PT_node_editor_sidebar,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.NODE_MT_add.append(_draw_node_add_menu)


def unregister() -> None:
    bpy.types.NODE_MT_add.remove(_draw_node_add_menu)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
