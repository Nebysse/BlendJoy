"""Per-object controller event & continuous property evaluator."""

from __future__ import annotations

import math
import re
import time
from typing import Any, List, Optional, Tuple

import bpy
from mathutils import Euler, Vector

from .native_bridge import ControllerSnapshot, InputEvent, get_bridge
from .protocol import ANALOG_INPUT_IDS, EventKind, HapticPattern

# Regex tokenizer for arbitrary Blender RNA paths like:
#   data.energy
#   modifiers["Array"].count
#   active_material.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value
#   location[2]
_PATH_TOKEN_RE = re.compile(
    r'(?:\.?([A-Za-z_][A-Za-z0-9_]*))|(?:\["([^"]+)"\])|(?:\[\'([^\']+)\'\])|(?:\[(\d+)\])'
)


def _resolve_rna_parent(root: Any, data_path: str) -> Tuple[Any, Any, bool]:
    """Resolve (parent_container, leaf_key_or_attr, is_item_subscript) for an RNA path."""
    path = data_path.strip()
    if not path:
        raise ValueError("Empty RNA data path")

    tokens: List[Tuple[str, Any]] = []
    pos = 0
    for m in _PATH_TOKEN_RE.finditer(path):
        if m.start() != pos:
            raise ValueError(f"Unsupported syntax in data path '{path}' at index {pos}")
        pos = m.end()
        if m.group(1) is not None:
            tokens.append(("attr", m.group(1)))
        elif m.group(2) is not None:
            tokens.append(("key", m.group(2)))
        elif m.group(3) is not None:
            tokens.append(("key", m.group(3)))
        elif m.group(4) is not None:
            tokens.append(("idx", int(m.group(4))))

    if pos != len(path) or not tokens:
        raise ValueError(f"Could not parse data path '{path}'")

    curr = root
    for kind, key in tokens[:-1]:
        if kind == "attr":
            curr = getattr(curr, key)
        else:
            curr = curr[key]

    last_kind, last_key = tokens[-1]
    return curr, last_key, (last_kind != "attr")


def read_rna_value(root: Any, data_path: str) -> Any:
    parent, key, is_sub = _resolve_rna_parent(root, data_path)
    return parent[key] if is_sub else getattr(parent, key)


def write_rna_value(root: Any, data_path: str, value: Any) -> bool:
    parent, key, is_sub = _resolve_rna_parent(root, data_path)
    current = parent[key] if is_sub else getattr(parent, key)
    if isinstance(current, bool):
        coerced = bool(round(float(value))) if not isinstance(value, bool) else value
    elif isinstance(current, int):
        coerced = int(round(float(value)))
    elif isinstance(current, float):
        coerced = float(value)
    else:
        coerced = value

    if is_sub:
        parent[key] = coerced
    else:
        setattr(parent, key, coerced)
    return True


def _axis_index(comp: str) -> int:
    return {"X": 0, "Y": 1, "Z": 2}.get(comp, 0)


def _clamp(val: float, binding) -> float:
    if binding.use_clamp:
        lo = min(binding.value_min, binding.value_max)
        hi = max(binding.value_min, binding.value_max)
        return max(lo, min(hi, val))
    return val


def _apply_smoothing(binding, target_val: float, dt: float) -> float:
    s = float(binding.smoothing)
    if s <= 0.001 or not binding.runtime_initialized:
        binding.runtime_smoothed = target_val
        binding.runtime_initialized = True
        return target_val
    # Frame-rate independent exponential smoothing
    alpha = 1.0 - math.pow(s, max(dt, 0.001) * 60.0)
    alpha = max(0.01, min(1.0, alpha))
    smoothed = binding.runtime_smoothed + (target_val - binding.runtime_smoothed) * alpha
    binding.runtime_smoothed = smoothed
    return smoothed


class BindingEvaluator:
    """Executes all active per-object bindings on each polled controller tick."""

    def __init__(self) -> None:
        self._last_haptic_ts: float = 0.0
        self.last_triggered_summary: str = ""
        self.last_triggered_time: float = 0.0

    def evaluate_scene(
        self,
        scene: bpy.types.Scene,
        snap: ControllerSnapshot,
        events: List[InputEvent],
        dt: float,
    ) -> bool:
        """Evaluate all enabled object bindings. Returns True if any scene data changed."""
        if scene is None:
            return False

        # Index discrete edge events by (button_id, EventKind)
        pressed_set = set()
        released_set = set()
        double_tapped_set = set()
        for ev in events:
            btn_id = ev.button_id
            if not btn_id:
                continue
            if ev.kind == EventKind.PRESS:
                pressed_set.add(btn_id)
            elif ev.kind == EventKind.RELEASE:
                released_set.add(btn_id)
            elif ev.kind == EventKind.DOUBLE_TAP:
                double_tapped_set.add(btn_id)

        record_kf = bool(getattr(scene.blenjoy, "record_keyframes", False))
        frame_current = scene.frame_current
        selected_names = {o.name for o in scene.objects if o.select_get()}
        any_changed = False

        for obj in scene.objects:
            cfg = getattr(obj, "blenjoy", None)
            if cfg is None or not cfg.enabled or len(cfg.bindings) == 0:
                continue
            if cfg.only_when_selected and obj.name not in selected_names:
                continue

            led_rgb = (
                int(cfg.lightbar_color[0] * 255),
                int(cfg.lightbar_color[1] * 255),
                int(cfg.lightbar_color[2] * 255),
            )

            for binding in cfg.bindings:
                if not binding.enabled:
                    continue

                # Check optional chord modifier
                mod = binding.modifier_button
                if mod != "NONE" and not snap.is_pressed(mod):
                    continue

                changed, trigger_haptic = self._eval_binding(
                    obj=obj,
                    scene=scene,
                    binding=binding,
                    snap=snap,
                    pressed_set=pressed_set,
                    released_set=released_set,
                    double_tapped_set=double_tapped_set,
                    dt=dt,
                    record_kf=record_kf,
                    frame_current=frame_current,
                )
                if changed:
                    any_changed = True
                    self.last_triggered_summary = f"{obj.name}: {binding.name}"
                    self.last_triggered_time = time.monotonic()

                if trigger_haptic and binding.haptic_on_trigger:
                    self._fire_haptic(binding, led_rgb)

        return any_changed

    def _fire_haptic(self, binding, led_rgb: Tuple[int, int, int]) -> None:
        now = time.monotonic()
        if (now - self._last_haptic_ts) < 0.06:
            return
        self._last_haptic_ts = now
        strength = int(max(0.0, min(1.0, binding.haptic_intensity)) * 255)
        get_bridge().send_haptic(
            left_motor=strength,
            right_motor=min(255, int(strength * 0.85)),
            duration_ms=int(binding.haptic_duration_ms),
            led_rgb=led_rgb,
            pattern=HapticPattern.CLICK,
        )

    def _eval_binding(
        self,
        obj: bpy.types.Object,
        scene: bpy.types.Scene,
        binding,
        snap: ControllerSnapshot,
        pressed_set: set,
        released_set: set,
        double_tapped_set: set,
        dt: float,
        record_kf: bool,
        frame_current: int,
    ) -> Tuple[bool, bool]:
        src = binding.input_source
        mode = binding.trigger_mode
        op = binding.action_op
        sign = -1.0 if binding.invert_input else 1.0

        is_analog = src in ANALOG_INPUT_IDS

        # Special case: SPRING_HOLD continuously tracks held state on digital buttons
        if op == "SPRING_HOLD" and not is_analog:
            held = snap.is_pressed(src)
            desired = binding.value_target if held else binding.value_rest
            if binding.smoothing > 0.001:
                new_val = _apply_smoothing(binding, desired, dt)
            else:
                new_val = desired
            current = self._read_target_scalar(obj, binding)
            if current is not None and abs(new_val - current) < 1e-4:
                return False, False
            changed = self._write_target_scalar(obj, binding, _clamp(new_val, binding), record_kf, frame_current)
            return changed, (src in pressed_set)

        # Analog modes
        if mode == "ANALOG_DELTA":
            raw = snap.get_axis(src) if is_analog else (1.0 if snap.is_pressed(src) else 0.0)
            if abs(raw) < 1e-4:
                return False, False
            delta = raw * sign * binding.value_step * dt
            changed = self._apply_delta(obj, scene, binding, delta, raw, dt, snap, record_kf, frame_current)
            return changed, False

        if mode == "ANALOG_MAP":
            if is_analog:
                raw = snap.get_axis(src)
                # Triggers are 0..1; sticks/touchpad/gyro are -1..1
                if src in {"L2", "R2"}:
                    t = raw
                else:
                    t = (raw + 1.0) * 0.5
                if binding.invert_input:
                    t = 1.0 - t
                t = max(0.0, min(1.0, t))
            else:
                t = 1.0 if snap.is_pressed(src) else 0.0
                if binding.invert_input:
                    t = 1.0 - t

            mapped = binding.value_min + t * (binding.value_max - binding.value_min)
            mapped = _apply_smoothing(binding, mapped, dt)
            mapped = _clamp(mapped, binding)

            current = self._read_target_scalar(obj, binding)
            if current is not None and abs(mapped - current) < 1e-4:
                return False, False
            changed = self._write_target_scalar(obj, binding, mapped, record_kf, frame_current)
            return changed, False

        # Continuous button held
        if mode == "WHILE_HELD":
            if is_analog:
                active = abs(snap.get_axis(src)) > 0.15
            else:
                active = snap.is_pressed(src)
            if not active:
                return False, False
            delta = sign * binding.value_step * dt
            changed = self._apply_discrete_or_delta(
                obj, scene, binding, delta, 1.0, dt, snap, record_kf, frame_current, is_continuous=True
            )
            return changed, False

        # Discrete edge modes
        triggered = False
        if mode == "ON_PRESS":
            triggered = src in pressed_set
        elif mode == "ON_RELEASE":
            triggered = src in released_set
        elif mode == "ON_DOUBLE_TAP":
            triggered = src in double_tapped_set

        if not triggered:
            return False, False

        step = sign * binding.value_step
        changed = self._apply_discrete_or_delta(
            obj, scene, binding, step, sign, dt, snap, record_kf, frame_current, is_continuous=False
        )
        return changed, changed

    def _apply_discrete_or_delta(
        self,
        obj: bpy.types.Object,
        scene: bpy.types.Scene,
        binding,
        delta: float,
        val: float,
        dt: float,
        snap: ControllerSnapshot,
        record_kf: bool,
        frame_current: int,
        is_continuous: bool,
    ) -> bool:
        target = binding.target_type
        op = binding.action_op

        if target == "TIMELINE":
            return self._exec_timeline(scene, binding)

        if target == "PYTHON_EXPR":
            return self._exec_python_expr(obj, scene, binding, val, dt, snap)

        if target == "VISIBILITY":
            if op == "TOGGLE":
                new_hide = not obj.hide_viewport
            elif op == "SET":
                new_hide = not bool(round(binding.value_target))
            elif op == "RESET":
                new_hide = False
            else:
                new_hide = not obj.hide_viewport
            obj.hide_viewport = new_hide
            obj.hide_render = new_hide
            if record_kf:
                obj.keyframe_insert(data_path="hide_viewport", frame=frame_current)
                obj.keyframe_insert(data_path="hide_render", frame=frame_current)
            return True

        if op == "ADD":
            return self._apply_delta(obj, scene, binding, delta, val, dt, snap, record_kf, frame_current)

        if op == "SET":
            return self._write_target_scalar(obj, binding, _clamp(binding.value_target, binding), record_kf, frame_current)

        if op == "RESET":
            return self._write_target_scalar(obj, binding, binding.value_rest, record_kf, frame_current)

        if op == "TOGGLE":
            if is_continuous:
                return False
            binding.runtime_toggle_state = not binding.runtime_toggle_state
            out_val = binding.value_max if binding.runtime_toggle_state else binding.value_min
            return self._write_target_scalar(obj, binding, out_val, record_kf, frame_current)

        if op == "MAP_RANGE":
            out_val = binding.value_max if val > 0 else binding.value_min
            return self._write_target_scalar(obj, binding, _clamp(out_val, binding), record_kf, frame_current)

        return False

    def _apply_delta(
        self,
        obj: bpy.types.Object,
        scene: bpy.types.Scene,
        binding,
        delta: float,
        raw_val: float,
        dt: float,
        snap: ControllerSnapshot,
        record_kf: bool,
        frame_current: int,
    ) -> bool:
        target = binding.target_type

        if target == "PYTHON_EXPR":
            return self._exec_python_expr(obj, scene, binding, raw_val, dt, snap)

        if target == "LOCATION":
            idx = _axis_index(binding.axis_component)
            if binding.use_local_space:
                local_vec = Vector((0.0, 0.0, 0.0))
                local_vec[idx] = delta
                world_delta = obj.matrix_world.to_3x3().normalized() @ local_vec
                obj.location += world_delta
            else:
                obj.location[idx] += delta
            if binding.use_clamp:
                obj.location[idx] = _clamp(obj.location[idx], binding)
            if record_kf:
                obj.keyframe_insert(data_path="location", frame=frame_current)
            return True

        if target == "ROTATION":
            idx = _axis_index(binding.axis_component)
            rad_delta = math.radians(delta)
            if binding.use_local_space:
                local_rot = Euler((0.0, 0.0, 0.0), obj.rotation_mode if obj.rotation_mode != "QUATERNION" else "XYZ")
                local_rot[idx] = rad_delta
                obj.rotation_euler = (obj.rotation_euler.to_matrix() @ local_rot.to_matrix()).to_euler(
                    obj.rotation_euler.order
                )
            else:
                obj.rotation_euler[idx] += rad_delta
            if binding.use_clamp:
                deg = math.degrees(obj.rotation_euler[idx])
                obj.rotation_euler[idx] = math.radians(_clamp(deg, binding))
            if record_kf:
                obj.keyframe_insert(data_path="rotation_euler", frame=frame_current)
            return True

        if target == "SCALE":
            if binding.axis_component == "UNIFORM":
                for i in range(3):
                    obj.scale[i] = _clamp(obj.scale[i] + delta, binding)
            else:
                idx = _axis_index(binding.axis_component)
                obj.scale[idx] = _clamp(obj.scale[idx] + delta, binding)
            if record_kf:
                obj.keyframe_insert(data_path="scale", frame=frame_current)
            return True

        current = self._read_target_scalar(obj, binding)
        if current is None:
            current = 0.0
        return self._write_target_scalar(obj, binding, _clamp(current + delta, binding), record_kf, frame_current)

    def _read_target_scalar(self, obj: bpy.types.Object, binding) -> Optional[float]:
        target = binding.target_type
        try:
            if target == "LOCATION":
                return float(obj.location[_axis_index(binding.axis_component)])
            if target == "ROTATION":
                return float(math.degrees(obj.rotation_euler[_axis_index(binding.axis_component)]))
            if target == "SCALE":
                idx = 0 if binding.axis_component == "UNIFORM" else _axis_index(binding.axis_component)
                return float(obj.scale[idx])
            if target == "CUSTOM_PROP":
                key = binding.custom_prop_name.strip()
                if not key:
                    return None
                return float(obj.get(key, 0.0))
            if target == "SHAPE_KEY":
                sk = getattr(obj.data, "shape_keys", None)
                if sk and binding.shape_key_name in sk.key_blocks:
                    return float(sk.key_blocks[binding.shape_key_name].value)
                return None
            if target == "DATA_PATH":
                val = read_rna_value(obj, binding.data_path)
                return float(val)
            if target == "VISIBILITY":
                return 0.0 if obj.hide_viewport else 1.0
        except Exception:
            return None
        return None

    def _write_target_scalar(
        self,
        obj: bpy.types.Object,
        binding,
        value: float,
        record_kf: bool,
        frame_current: int,
    ) -> bool:
        target = binding.target_type
        try:
            if target == "LOCATION":
                idx = _axis_index(binding.axis_component)
                obj.location[idx] = value
                if record_kf:
                    obj.keyframe_insert(data_path="location", index=idx, frame=frame_current)
                return True

            if target == "ROTATION":
                idx = _axis_index(binding.axis_component)
                obj.rotation_euler[idx] = math.radians(value)
                if record_kf:
                    obj.keyframe_insert(data_path="rotation_euler", index=idx, frame=frame_current)
                return True

            if target == "SCALE":
                if binding.axis_component == "UNIFORM":
                    obj.scale = (value, value, value)
                    if record_kf:
                        obj.keyframe_insert(data_path="scale", frame=frame_current)
                else:
                    idx = _axis_index(binding.axis_component)
                    obj.scale[idx] = value
                    if record_kf:
                        obj.keyframe_insert(data_path="scale", index=idx, frame=frame_current)
                return True

            if target == "CUSTOM_PROP":
                key = binding.custom_prop_name.strip()
                if not key:
                    return False
                obj[key] = float(value)
                obj.update_tag()
                if record_kf:
                    obj.keyframe_insert(data_path=f'["{key}"]', frame=frame_current)
                return True

            if target == "SHAPE_KEY":
                sk = getattr(obj.data, "shape_keys", None)
                if sk and binding.shape_key_name in sk.key_blocks:
                    kb = sk.key_blocks[binding.shape_key_name]
                    kb.value = max(kb.slider_min, min(kb.slider_max, float(value)))
                    if record_kf:
                        kb.keyframe_insert(data_path="value", frame=frame_current)
                    return True
                return False

            if target == "DATA_PATH":
                ok = write_rna_value(obj, binding.data_path, value)
                if ok:
                    obj.update_tag()
                    if record_kf:
                        try:
                            obj.keyframe_insert(data_path=binding.data_path, frame=frame_current)
                        except Exception:
                            pass
                return ok

            if target == "VISIBILITY":
                hide = not bool(round(value))
                obj.hide_viewport = hide
                obj.hide_render = hide
                return True
        except Exception as exc:
            print(f"[BlenJoy] Write failed on {obj.name}.{target}: {exc}")
            return False
        return False

    def _exec_timeline(self, scene: bpy.types.Scene, binding) -> bool:
        act = binding.timeline_action
        if act == "PLAY_PAUSE":
            try:
                bpy.ops.screen.animation_play()
            except Exception:
                pass
            return True
        if act == "FRAME_NEXT":
            scene.frame_set(scene.frame_current + 1)
            return True
        if act == "FRAME_PREV":
            scene.frame_set(max(scene.frame_start, scene.frame_current - 1))
            return True
        if act == "JUMP_START":
            scene.frame_set(scene.frame_start)
            return True
        if act == "TOGGLE_RECORD":
            scene.blenjoy.record_keyframes = not scene.blenjoy.record_keyframes
            return True
        return False

    def _exec_python_expr(
        self,
        obj: bpy.types.Object,
        scene: bpy.types.Scene,
        binding,
        val: float,
        dt: float,
        snap: ControllerSnapshot,
    ) -> bool:
        expr = binding.python_expr.strip()
        if not expr:
            return False
        env = {
            "bpy": bpy,
            "math": math,
            "Vector": Vector,
            "Euler": Euler,
            "obj": obj,
            "scene": scene,
            "val": val,
            "dt": dt,
            "state": snap,
        }
        try:
            exec(expr, {"__builtins__": __builtins__}, env)
            return True
        except Exception as exc:
            print(f"[BlenJoy] Python expression error on '{obj.name}': {exc}")
            return False
