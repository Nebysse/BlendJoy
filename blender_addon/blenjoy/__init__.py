"""BlenJoy Blender Extension / Add-on entry point.

Layered architecture:
  bin/blenjoy_bt.dll  -> Native C11 Windows Bluetooth RFCOMM + TCP DLL
  core/native_bridge  -> ctypes ABI wrapper
  core/evaluator      -> Per-object property event engine
  core/runtime        -> Non-blocking bpy.app.timers polling loop & HUD sync
  model/properties    -> Per-object & scene PropertyGroups persisted in .blend
  operators/          -> Server, Learn-Input, Data-Path Picker, and 1-Click Presets
  ui/                 -> 3D Viewport N-Panel, Object Properties tab, and GPU HUD
"""

from __future__ import annotations

bl_info = {
    "name": "BlenJoy - PS5 手机蓝牙手柄与逻辑节点",
    "author": "BlenJoy Team",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D 视口侧栏 > BlenJoy / 编辑器 > BlenJoy 逻辑编辑器",
    "description": "通过原生 C DLL 蓝牙连接安卓 PS5 手柄与 6 轴陀螺仪，以可视化逻辑节点树控制任意 Blender 物体属性",
    "category": "System",
}

from .core.native_bridge import get_bridge
from .core.runtime import get_runtime
from .model import properties
from . import nodes
from .operators import binding_ops, quick_presets, server_ops
from .ui import lists, overlay, panels

_MODULES = (
    properties,
    nodes,
    server_ops,
    binding_ops,
    quick_presets,
    lists,
    panels,
    overlay,
)


def register() -> None:
    for mod in _MODULES:
        mod.register()
    # Preload native C DLL so PC Bluetooth radio info is immediately visible in UI
    get_bridge().load()


def unregister() -> None:
    get_runtime().stop_timer()
    get_bridge().shutdown()
    for mod in reversed(_MODULES):
        mod.unregister()


if __name__ == "__main__":
    register()
