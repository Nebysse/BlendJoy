"""Blender operators for controlling the native C Bluetooth/TCP DLL server (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.types import Operator

from ..core.native_bridge import get_bridge
from ..core.protocol import HapticPattern, TransportMode
from ..core.runtime import get_runtime


class BLENJOY_OT_start_server(Operator):
    bl_idname = "blenjoy.start_server"
    bl_label = "启动手柄蓝牙服务"
    bl_description = "启动原生 C DLL 蓝牙 RFCOMM 与 TCP 监听，等待安卓 PS5 手柄连接"

    def execute(self, context):
        settings = context.scene.blenjoy
        bridge = get_bridge()
        if not bridge.load():
            self.report({"ERROR"}, bridge.load_error)
            return {"CANCELLED"}

        bridge.set_config(settings.stick_deadzone, settings.double_tap_ms)

        mode_map = {
            "DUAL": TransportMode.DUAL,
            "BT_RFCOMM": TransportMode.BT_RFCOMM,
            "TCP": TransportMode.TCP,
        }
        mode = mode_map.get(settings.transport_mode, TransportMode.DUAL)
        ok, err = bridge.start_server(
            mode=mode,
            bt_service_name=settings.bt_service_name,
            tcp_port=settings.tcp_port,
        )
        if not ok:
            self.report({"ERROR"}, f"BlenJoy 服务启动失败: {err}")
            return {"CANCELLED"}

        get_runtime().start_timer()
        st = bridge.get_status()
        parts = []
        if st.bt_listening:
            parts.append(f"蓝牙 RFCOMM 通道 {st.bt_rfcomm_channel}")
        if st.tcp_listening:
            parts.append(f"TCP :{st.tcp_port}")
        self.report({"INFO"}, "BlenJoy 已启动监听：" + " + ".join(parts))
        return {"FINISHED"}


class BLENJOY_OT_stop_server(Operator):
    bl_idname = "blenjoy.stop_server"
    bl_label = "停止手柄服务"
    bl_description = "停止原生蓝牙/TCP 服务并注销 Windows 蓝牙 SDP 记录"

    def execute(self, context):
        get_runtime().stop_timer()
        get_bridge().stop_server()
        context.scene.blenjoy.learning_active = False
        self.report({"INFO"}, "BlenJoy 手柄服务已停止")
        return {"FINISHED"}


class BLENJOY_OT_test_haptic(Operator):
    bl_idname = "blenjoy.test_haptic"
    bl_label = "测试手柄震动"
    bl_description = "向已连接的安卓手机发送 DualSense 双震动与灯条脉冲"

    def execute(self, context):
        obj = context.active_object
        led = (0, 180, 255)
        if obj and hasattr(obj, "blenjoy"):
            c = obj.blenjoy.lightbar_color
            led = (int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))

        ok = get_bridge().send_haptic(
            left_motor=210,
            right_motor=180,
            duration_ms=140,
            led_rgb=led,
            pattern=HapticPattern.DOUBLE_PULSE,
        )
        if not ok:
            self.report({"WARNING"}, "当前未连接安卓手柄")
            return {"CANCELLED"}
        self.report({"INFO"}, "已向手机发送 DualSense 震动测试")
        return {"FINISHED"}


class BLENJOY_OT_sync_hud(Operator):
    bl_idname = "blenjoy.sync_hud"
    bl_label = "同步手机按键提示"
    bl_description = "将当前逻辑树或物体的绑定标签与灯条颜色立即同步到安卓手柄屏幕"

    def execute(self, context):
        rt = get_runtime()
        rt.mark_hud_dirty()
        rt.tick_once(context.scene, dt_override=0.016)
        self.report({"INFO"}, "已同步按键绑定标签至手机 HUD")
        return {"FINISHED"}


CLASSES = (
    BLENJOY_OT_start_server,
    BLENJOY_OT_stop_server,
    BLENJOY_OT_test_haptic,
    BLENJOY_OT_sync_hud,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
