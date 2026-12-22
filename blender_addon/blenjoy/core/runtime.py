"""Non-blocking bpy.app.timers controller polling loop & bidirectional Android HUD sync."""

from __future__ import annotations

import time
from typing import Optional

import bpy

from .evaluator import BindingEvaluator
from .native_bridge import ControllerSnapshot, get_bridge
from .protocol import ANALOG_INPUT_IDS, EventKind, HapticPattern
from ..nodes.engine import LogicTreeEngine


class BlenJoyRuntime:
    """Singleton runtime coordinating DLL polling, Logic Tree & Binding evaluation, and phone HUD sync."""

    def __init__(self) -> None:
        self.evaluator = BindingEvaluator()
        self.logic_engine = LogicTreeEngine()
        self.latest_snapshot: ControllerSnapshot = ControllerSnapshot()
        self._timer_running: bool = False
        self._last_tick_ts: float = 0.0
        self._last_hud_hash: str = ""
        self._last_hud_push_ts: float = 0.0
        self._hud_dirty: bool = True

    @property
    def is_timer_running(self) -> bool:
        return self._timer_running

    def start_timer(self) -> None:
        if self._timer_running:
            return
        self._timer_running = True
        self._last_tick_ts = time.monotonic()
        self._hud_dirty = True
        if not bpy.app.timers.is_registered(_timer_callback):
            bpy.app.timers.register(_timer_callback, first_interval=0.016, persistent=True)

    def stop_timer(self) -> None:
        self._timer_running = False
        if bpy.app.timers.is_registered(_timer_callback):
            bpy.app.timers.unregister(_timer_callback)

    def mark_hud_dirty(self) -> None:
        self._hud_dirty = True

    def tick_once(self, scene: Optional[bpy.types.Scene] = None, dt_override: Optional[float] = None) -> bool:
        """Execute a single poll + evaluate pass (callable from timer or automated tests)."""
        bridge = get_bridge()
        if not bridge.is_loaded:
            return False

        now = time.monotonic()
        dt = dt_override if dt_override is not None else min(0.1, max(0.001, now - self._last_tick_ts))
        self._last_tick_ts = now

        snap, events = bridge.poll()
        prev_seq = self.latest_snapshot.seq
        prev_btn = self.latest_snapshot.buttons
        self.latest_snapshot = snap

        if scene is None:
            scene = getattr(bpy.context, "scene", None)
        if scene is None:
            return False

        # Trigger HUD sync immediately when a phone connects
        for ev in events:
            if ev.kind == EventKind.CONNECTED:
                self._hud_dirty = True

        # Interactive "Learn Input from Phone" mode
        if scene.blenjoy.learning_active:
            learned = self._try_learn_input(scene, snap, events)
            if learned:
                self._hud_dirty = True
                self._tag_redraw()
                return True

        changed_nodes = self.logic_engine.evaluate_all_trees(scene, snap, events, dt)
        changed_bindings = self.evaluator.evaluate_scene(scene, snap, events, dt)
        changed = changed_nodes or changed_bindings

        # Sync active Logic Tree / Object HUD hints + DualSense LED color back to Android phone
        if scene.blenjoy.sync_hud_to_phone and snap.connected:
            self._maybe_sync_hud(scene, now)

        if changed or len(events) > 0 or snap.seq != prev_seq or snap.buttons != prev_btn:
            self._tag_redraw()

        return changed

    def _try_learn_input(self, scene: bpy.types.Scene, snap: ControllerSnapshot, events) -> bool:
        detected: Optional[str] = None
        for ev in events:
            if ev.kind == EventKind.PRESS and ev.button_id:
                detected = ev.button_id
                break

        if detected is None:
            # Check strong analog deflection (> 0.55)
            for axis_id in ("LX", "LY", "RX", "RY", "L2", "R2", "TOUCH_X", "TOUCH_Y"):
                if abs(snap.get_axis(axis_id)) > 0.55:
                    detected = axis_id
                    break

        if detected is None:
            return False

        obj = scene.objects.get(scene.blenjoy.learning_object_name)
        idx = scene.blenjoy.learning_binding_index
        if obj is not None and 0 <= idx < len(obj.blenjoy.bindings):
            binding = obj.blenjoy.bindings[idx]
            binding.input_source = detected
            if detected in ANALOG_INPUT_IDS:
                if binding.trigger_mode not in {"ANALOG_DELTA", "ANALOG_MAP"}:
                    binding.trigger_mode = "ANALOG_DELTA"
            else:
                if binding.trigger_mode in {"ANALOG_DELTA", "ANALOG_MAP"}:
                    binding.trigger_mode = "ON_PRESS"
            # Crisp haptic confirmation on phone!
            get_bridge().send_haptic(
                left_motor=120,
                right_motor=220,
                duration_ms=70,
                led_rgb=(50, 255, 130),
                pattern=HapticPattern.DOUBLE_PULSE,
            )

        scene.blenjoy.learning_active = False
        scene.blenjoy.learning_object_name = ""
        scene.blenjoy.learning_binding_index = -1
        return True

    def _maybe_sync_hud(self, scene: bpy.types.Scene, now: float) -> None:
        if not self._hud_dirty and (now - self._last_hud_push_ts) < 1.0:
            return

        active_obj = getattr(bpy.context, "active_object", None)
        if active_obj is None and len(scene.objects) > 0:
            active_obj = scene.objects[0]

        hints = {}
        led = [0, 184, 255]
        obj_name = "No Active Object"

        # 1. Prioritize active BlenJoy Logic Node Trees for HUD hints & LED color
        tree_name, tree_led, tree_hints = self.logic_engine.collect_hud_info()
        if tree_name:
            obj_name = tree_name
            if tree_led:
                led = tree_led
            hints.update(tree_hints)

        # 2. Merge active object quick bindings (and fall back to active object name if no Logic Tree)
        if active_obj is not None and hasattr(active_obj, "blenjoy"):
            if not tree_name:
                obj_name = active_obj.name
                c = active_obj.blenjoy.lightbar_color
                led = [int(c[0] * 255), int(c[1] * 255), int(c[2] * 255)]
            for b in active_obj.blenjoy.bindings:
                if b.enabled and b.input_source not in hints:
                    hints[b.input_source] = b.name[:24]

        # Also include global non-selected-only bindings from other scene objects if slot is free
        for obj in scene.objects:
            if obj == active_obj or not hasattr(obj, "blenjoy"):
                continue
            if not obj.blenjoy.enabled or obj.blenjoy.only_when_selected:
                continue
            for b in obj.blenjoy.bindings:
                if b.enabled and b.input_source not in hints:
                    hints[b.input_source] = f"{obj.name}:{b.name}"[:24]

        payload = {
            "object": obj_name,
            "scene": scene.name,
            "recording": bool(scene.blenjoy.record_keyframes),
            "led": led,
            "hints": hints,
        }
        sig = repr(payload)
        if sig != self._last_hud_hash or self._hud_dirty:
            if get_bridge().send_hud_sync(payload):
                self._last_hud_hash = sig
                self._last_hud_push_ts = now
                self._hud_dirty = False

    def _tag_redraw(self) -> None:
        wm = getattr(bpy.context, "window_manager", None)
        if wm is None:
            return
        for win in wm.windows:
            scr = win.screen
            if scr is None:
                continue
            for area in scr.areas:
                if area.type in {"VIEW_3D", "PROPERTIES", "NODE_EDITOR"}:
                    area.tag_redraw()


_RUNTIME = BlenJoyRuntime()


def get_runtime() -> BlenJoyRuntime:
    return _RUNTIME


def request_hud_sync(_context=None) -> None:
    _RUNTIME.mark_hud_dirty()


def _timer_callback() -> Optional[float]:
    rt = get_runtime()
    if not rt.is_timer_running:
        return None
    try:
        scene = getattr(bpy.context, "scene", None)
        rt.tick_once(scene)
        hz = int(getattr(scene.blenjoy, "poll_hz", 60)) if scene else 60
        return 1.0 / max(15, min(120, hz))
    except Exception as exc:
        print(f"[BlenJoy] Timer error: {exc}")
        return 0.05
