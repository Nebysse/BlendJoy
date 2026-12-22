"""Execution Engine for BlenJoy Custom Logic Node Trees (`BlenJoyNodeTree`).

Features:
- Memoized pull evaluation with cycle detection (safe against arbitrary feedback wires)
- Smart cross-type coercion (Bool <-> Float, Event <-> Bool, Float <-> Vector)
- Persistent per-node runtime memory for Smooth/Toggle/Counter/Compare/Cooldown nodes
- Auto-extraction of Android HUD button labels & LED color directly from Logic Trees
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Set, Tuple

import bpy
from mathutils import Vector

from ..core.native_bridge import ControllerSnapshot, InputEvent
from ..core.protocol import EventKind


def _coerce_float(val: Any) -> float:
    if isinstance(val, bool):
        return 1.0 if val else 0.0
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, Vector):
        return float(val.length)
    if isinstance(val, (tuple, list)) and len(val) > 0:
        return float(val[0])
    return 0.0


def _coerce_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return abs(float(val)) > 0.5
    if isinstance(val, Vector):
        return val.length > 0.5
    return bool(val)


def _coerce_vector(val: Any) -> Vector:
    if isinstance(val, Vector):
        return val.copy()
    if isinstance(val, (int, float, bool)):
        f = 1.0 if (isinstance(val, bool) and val) else (0.0 if isinstance(val, bool) else float(val))
        return Vector((f, f, f))
    if isinstance(val, (tuple, list)):
        x = float(val[0]) if len(val) > 0 else 0.0
        y = float(val[1]) if len(val) > 1 else 0.0
        z = float(val[2]) if len(val) > 2 else 0.0
        return Vector((x, y, z))
    return Vector((0.0, 0.0, 0.0))


def _coerce_color(val: Any) -> Tuple[float, float, float, float]:
    if isinstance(val, (tuple, list)) and len(val) >= 3:
        a = float(val[3]) if len(val) >= 4 else 1.0
        return (
            max(0.0, min(1.0, float(val[0]))),
            max(0.0, min(1.0, float(val[1]))),
            max(0.0, min(1.0, float(val[2]))),
            max(0.0, min(1.0, a)),
        )
    if isinstance(val, Vector):
        return (
            max(0.0, min(1.0, float(val.x))),
            max(0.0, min(1.0, float(val.y))),
            max(0.0, min(1.0, float(val.z))),
            1.0,
        )
    f = max(0.0, min(1.0, _coerce_float(val)))
    return (f, f, f, 1.0)


class TreeEvalContext:
    """Single-tick evaluation context for one `BlenJoyNodeTree`."""

    def __init__(
        self,
        tree: bpy.types.NodeTree,
        scene: bpy.types.Scene,
        snap: ControllerSnapshot,
        pressed_set: Set[str],
        released_set: Set[str],
        double_tapped_set: Set[str],
        dt: float,
        persistent_store: Dict[Tuple[str, str], Dict[str, Any]],
        engine: "LogicTreeEngine",
    ) -> None:
        self.tree = tree
        self.scene = scene
        self.snap = snap
        self.pressed_set = pressed_set
        self.released_set = released_set
        self.double_tapped_set = double_tapped_set
        self.dt = dt
        self.record_keyframes = bool(getattr(scene.blenjoy, "record_keyframes", False))
        self.frame_current = scene.frame_current
        self._store = persistent_store
        self._engine = engine

        self._cache: Dict[Tuple[str, str], Any] = {}
        self._visiting: Set[Tuple[str, str]] = set()
        self._state_updated: Set[str] = set()

    def node_state(self, node: bpy.types.Node) -> Dict[str, Any]:
        key = (self.tree.name, node.name)
        st = self._store.get(key)
        if st is None:
            st = {}
            self._store[key] = st
        return st

    def note_trigger(self, summary: str) -> None:
        self._engine.last_triggered_summary = summary
        self._engine.last_triggered_time = time.monotonic()

    def ensure_node_state_updated(self, node: bpy.types.Node) -> None:
        if node.name in self._state_updated:
            return
        self._state_updated.add(node.name)
        if hasattr(node, "update_state"):
            node.update_state(self)

    def _eval_output_socket(self, out_socket: bpy.types.NodeSocket) -> Any:
        node = out_socket.node
        key = (node.name, out_socket.name)
        if key in self._cache:
            return self._cache[key]
        if key in self._visiting:
            return 0.0  # Cycle guard

        self._visiting.add(key)
        try:
            self.ensure_node_state_updated(node)
            if hasattr(node, "evaluate_output"):
                val = node.evaluate_output(self, out_socket.name)
            else:
                val = 0.0
        finally:
            self._visiting.discard(key)

        self._cache[key] = val
        return val

    def _read_linked_raw(self, in_socket: bpy.types.NodeSocket) -> Tuple[bool, Any]:
        if not in_socket.is_linked:
            return False, None
        for link in in_socket.links:
            if link.is_valid and not link.is_muted:
                return True, self._eval_output_socket(link.from_socket)
        return False, None

    def read_float(self, in_socket: bpy.types.NodeSocket) -> float:
        linked, val = self._read_linked_raw(in_socket)
        if linked:
            return _coerce_float(val)
        return float(getattr(in_socket, "default_value", 0.0))

    def read_bool(self, in_socket: bpy.types.NodeSocket) -> bool:
        linked, val = self._read_linked_raw(in_socket)
        if linked:
            return _coerce_bool(val)
        return bool(getattr(in_socket, "default_value", False))

    def read_event(self, in_socket: bpy.types.NodeSocket) -> bool:
        if not in_socket.is_linked:
            return False
        # Event sockets support multi-input OR semantics if multiple triggers connect
        for link in in_socket.links:
            if not link.is_valid or link.is_muted:
                continue
            val = self._eval_output_socket(link.from_socket)
            if _coerce_bool(val):
                return True
        return False

    def read_vector(self, in_socket: bpy.types.NodeSocket) -> Vector:
        linked, val = self._read_linked_raw(in_socket)
        if linked:
            return _coerce_vector(val)
        dv = getattr(in_socket, "default_value", (0.0, 0.0, 0.0))
        return Vector((float(dv[0]), float(dv[1]), float(dv[2])))

    def read_color(self, in_socket: bpy.types.NodeSocket) -> Tuple[float, float, float, float]:
        linked, val = self._read_linked_raw(in_socket)
        if linked:
            return _coerce_color(val)
        dv = getattr(in_socket, "default_value", (0.0, 0.75, 1.0, 1.0))
        return (float(dv[0]), float(dv[1]), float(dv[2]), float(dv[3]))

    def read_object(self, in_socket: bpy.types.NodeSocket) -> Optional[bpy.types.Object]:
        linked, val = self._read_linked_raw(in_socket)
        if linked and isinstance(val, bpy.types.Object):
            return val
        dv = getattr(in_socket, "default_value", None)
        return dv if isinstance(dv, bpy.types.Object) else None


class LogicTreeEngine:
    """Evaluates all active `BlenJoyNodeTree` graphs on every polled controller tick."""

    def __init__(self) -> None:
        self._persistent_store: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.last_triggered_summary: str = ""
        self.last_triggered_time: float = 0.0

    def reset_state(self) -> None:
        self._persistent_store.clear()

    def evaluate_all_trees(
        self,
        scene: bpy.types.Scene,
        snap: ControllerSnapshot,
        events: List[InputEvent],
        dt: float,
    ) -> bool:
        if scene is None:
            return False

        pressed_set: Set[str] = set()
        released_set: Set[str] = set()
        double_tapped_set: Set[str] = set()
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

        any_changed = False
        for tree in bpy.data.node_groups:
            if tree.bl_idname != "BlenJoyNodeTree":
                continue
            if not getattr(tree, "blenjoy_enabled", True):
                continue

            ctx = TreeEvalContext(
                tree=tree,
                scene=scene,
                snap=snap,
                pressed_set=pressed_set,
                released_set=released_set,
                double_tapped_set=double_tapped_set,
                dt=dt,
                persistent_store=self._persistent_store,
                engine=self,
            )

            # 1. Update stateful logic nodes once per tick
            for node in tree.nodes:
                if node.mute:
                    continue
                if hasattr(node, "update_state"):
                    ctx.ensure_node_state_updated(node)

            # 2. Execute all action / output nodes
            for node in tree.nodes:
                if node.mute:
                    continue
                if getattr(node, "bj_is_action", False) and hasattr(node, "execute_action"):
                    if node.execute_action(ctx):
                        any_changed = True

        return any_changed

    def collect_hud_info(self) -> Tuple[Optional[str], Optional[List[int]], Dict[str, str]]:
        """Extract active Logic Tree name, DualSense LED color, and button hints for Android HUD."""
        hints: Dict[str, str] = {}
        active_tree_name: Optional[str] = None
        led: Optional[List[int]] = None

        for tree in bpy.data.node_groups:
            if tree.bl_idname != "BlenJoyNodeTree" or not getattr(tree, "blenjoy_enabled", True):
                continue
            if active_tree_name is None:
                active_tree_name = tree.name
                c = tree.blenjoy_lightbar_color
                led = [int(c[0] * 255), int(c[1] * 255), int(c[2] * 255)]

            for node in tree.nodes:
                if node.mute:
                    continue
                label = (node.label or "").strip()
                if node.bl_idname == "BlenJoyNodePS5Button":
                    key = node.button
                    if key not in hints:
                        hints[key] = (label or self._infer_downstream_label(node) or node.name)[:24]
                elif node.bl_idname == "BlenJoyNodePS5Stick":
                    key = "LX" if node.stick == "LEFT" else "RX"
                    if key not in hints:
                        hints[key] = (label or self._infer_downstream_label(node) or f"{node.stick} Stick")[:24]
                elif node.bl_idname == "BlenJoyNodePS5Trigger":
                    key = node.trigger
                    if key not in hints:
                        hints[key] = (label or self._infer_downstream_label(node) or key)[:24]

        return active_tree_name, led, hints

    def _infer_downstream_label(self, start_node: bpy.types.Node) -> str:
        """Follow links up to 4 hops to infer a friendly label (e.g. 'Cube Location')."""
        visited = {start_node.name}
        frontier = [start_node]
        for _ in range(4):
            nxt = []
            for n in frontier:
                for out_s in n.outputs:
                    for lk in out_s.links:
                        if not lk.is_valid or lk.is_muted:
                            continue
                        tn = lk.to_node
                        if tn.name in visited:
                            continue
                        visited.add(tn.name)
                        if getattr(tn, "bj_is_action", False):
                            if tn.label:
                                return tn.label
                            obj_sock = tn.inputs.get("Object")
                            obj = getattr(obj_sock, "default_value", None) if obj_sock else None
                            prefix = f"{obj.name} " if obj else ""
                            if tn.bl_idname == "BlenJoyNodeObjectTransform":
                                return f"{prefix}{tn.transform_type.title()}"
                            if tn.bl_idname == "BlenJoyNodeObjectProperty":
                                return f"{prefix}{tn.prop_path or tn.target_type}"
                            return tn.bl_label
                        nxt.append(tn)
            frontier = nxt
        return ""
