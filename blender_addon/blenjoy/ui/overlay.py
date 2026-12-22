"""3D Viewport GPU HUD overlay showing live PS5 DualSense & 6-DoF Gyro telemetry (zh-CN)."""

from __future__ import annotations

import math
import time

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from ..core.native_bridge import get_bridge
from ..core.protocol import ButtonBit
from ..core.runtime import get_runtime

_DRAW_HANDLE = None


def _draw_rect(shader, x: float, y: float, w: float, h: float, color):
    verts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    indices = [(0, 1, 2), (2, 3, 0)]
    batch = batch_for_shader(shader, "TRIS", {"pos": verts}, indices=indices)
    shader.bind()
    shader.uniform_float("color", color)
    batch.draw(shader)


def _draw_circle_outline(shader, cx: float, cy: float, r: float, color, segs: int = 24):
    verts = [
        (cx + math.cos(2.0 * math.pi * i / segs) * r, cy + math.sin(2.0 * math.pi * i / segs) * r)
        for i in range(segs + 1)
    ]
    batch = batch_for_shader(shader, "LINE_STRIP", {"pos": verts})
    shader.bind()
    shader.uniform_float("color", color)
    batch.draw(shader)


def _draw_hud() -> None:
    scene = getattr(bpy.context, "scene", None)
    if scene is None or not hasattr(scene, "blenjoy"):
        return
    if not scene.blenjoy.show_viewport_hud:
        return

    bridge = get_bridge()
    if not bridge.is_loaded:
        return
    st = bridge.get_status()
    if not st.running and not scene.blenjoy.learning_active:
        return

    rt = get_runtime()
    snap = rt.latest_snapshot

    x0, y0 = 24.0, 24.0
    w, h = 310.0, 102.0

    gpu.state.blend_set("ALPHA")
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")

    _draw_rect(shader, x0, y0, w, h, (0.06, 0.08, 0.12, 0.84))

    accent = (0.0, 0.72, 1.0, 0.95)
    if scene.blenjoy.learning_active:
        accent = (1.0, 0.75, 0.1, 1.0)
    elif scene.blenjoy.record_keyframes:
        accent = (0.95, 0.2, 0.25, 1.0)
    elif st.client_connected:
        obj = getattr(bpy.context, "active_object", None)
        if obj and hasattr(obj, "blenjoy"):
            c = obj.blenjoy.lightbar_color
            accent = (c[0], c[1], c[2], 1.0)
    else:
        accent = (0.45, 0.5, 0.58, 0.85)
    _draw_rect(shader, x0, y0 + h - 3.0, w, 3.0, accent)

    # Mini Left & Right Stick circles
    ls_cx, ls_cy = x0 + w - 76.0, y0 + 40.0
    rs_cx, rs_cy = x0 + w - 28.0, y0 + 40.0
    stick_r = 16.0
    _draw_circle_outline(shader, ls_cx, ls_cy, stick_r, (0.6, 0.7, 0.85, 0.55))
    _draw_circle_outline(shader, rs_cx, rs_cy, stick_r, (0.6, 0.7, 0.85, 0.55))
    _draw_rect(shader, ls_cx + snap.lx * stick_r - 3.0, ls_cy + snap.ly * stick_r - 3.0, 6.0, 6.0, accent)
    _draw_rect(shader, rs_cx + snap.rx * stick_r - 3.0, rs_cy + snap.ry * stick_r - 3.0, 6.0, 6.0, accent)

    # Trigger bars L2 / R2
    _draw_rect(shader, x0 + w - 92.0, y0 + 66.0, 32.0, 5.0, (0.2, 0.24, 0.3, 0.8))
    _draw_rect(shader, x0 + w - 92.0, y0 + 66.0, 32.0 * snap.l2, 5.0, accent)
    _draw_rect(shader, x0 + w - 44.0, y0 + 66.0, 32.0, 5.0, (0.2, 0.24, 0.3, 0.8))
    _draw_rect(shader, x0 + w - 44.0, y0 + 66.0, 32.0 * snap.r2, 5.0, accent)

    gpu.state.blend_set("NONE")

    font_id = 0
    blf.size(font_id, 13)
    blf.color(font_id, 0.95, 0.97, 1.0, 1.0)
    blf.position(font_id, x0 + 12.0, y0 + h - 22.0, 0)
    if scene.blenjoy.learning_active:
        blf.draw(font_id, "BlenJoy: 请按下手机任意按键...")
    elif st.client_connected:
        link = "蓝牙" if st.client_is_bt else "TCP"
        blf.draw(font_id, f"BlenJoy [{link}] {st.client_name[:14]}")
    else:
        blf.draw(font_id, "BlenJoy: 等待手机连接...")

    blf.size(font_id, 11)
    blf.color(font_id, 0.72, 0.80, 0.92, 0.95)
    blf.position(font_id, x0 + 12.0, y0 + h - 43.0, 0)
    if st.client_connected:
        rec = " | 录制中" if scene.blenjoy.record_keyframes else ""
        gyro = " | 陀螺仪" if snap.gyro_active else ""
        blf.draw(font_id, f"{st.packets_per_sec:3.0f}Hz | 电量{snap.battery_pct}%{gyro}{rec}")
    else:
        ch_info = f"蓝牙通道{st.bt_rfcomm_channel}" if st.bt_listening else "蓝牙未启"
        tcp_info = f"TCP:{st.tcp_port}" if st.tcp_listening else ""
        blf.draw(font_id, f"{ch_info}  {tcp_info}")

    # Gyro / Pressed buttons / Last triggered action
    pressed = [b.name for b in ButtonBit if snap.buttons & (1 << b.value)]
    blf.position(font_id, x0 + 12.0, y0 + 16.0, 0)
    now = time.monotonic()
    if rt.logic_engine.last_triggered_time >= rt.evaluator.last_triggered_time:
        last_summary = rt.logic_engine.last_triggered_summary
        last_ts = rt.logic_engine.last_triggered_time
    else:
        last_summary = rt.evaluator.last_triggered_summary
        last_ts = rt.evaluator.last_triggered_time

    if pressed:
        blf.color(font_id, 0.35, 0.95, 0.65, 1.0)
        blf.draw(font_id, "按键: " + "+".join(pressed[:3]))
    elif snap.gyro_active:
        blf.color(font_id, 0.45, 0.88, 1.0, 1.0)
        blf.draw(font_id, f"姿态 P:{snap.orient_pitch:+.0f}° Y:{snap.orient_yaw:+.0f}° R:{snap.orient_roll:+.0f}°")
    elif last_summary and (now - last_ts) < 2.0:
        blf.color(font_id, 0.95, 0.85, 0.4, 1.0)
        blf.draw(font_id, last_summary[:24])
    else:
        blf.color(font_id, 0.55, 0.62, 0.72, 0.85)
        blf.draw(font_id, "就绪，等待手柄操作")


def register() -> None:
    global _DRAW_HANDLE
    if _DRAW_HANDLE is None and not bpy.app.background:
        _DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_hud, (), "WINDOW", "POST_PIXEL")


def unregister() -> None:
    global _DRAW_HANDLE
    if _DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_DRAW_HANDLE, "WINDOW")
        _DRAW_HANDLE = None
