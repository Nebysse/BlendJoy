"""BlenJoy Custom Node Tree (`BlenJoyNodeTree`) — visual PS5 gamepad logic graph (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, FloatVectorProperty
from bpy.types import NodeTree


def _on_tree_changed(self, context):
    from ..core.runtime import request_hud_sync

    request_hud_sync(context)


class BlenJoyNodeTree(NodeTree):
    """Visual Logic Tree for routing PS5 DualSense controller & 6-DoF Gyro inputs to Blender objects."""

    bl_idname = "BlenJoyNodeTree"
    bl_label = "BlenJoy 逻辑编辑器"
    bl_icon = "NODETREE"

    blenjoy_enabled: BoolProperty(
        name="启用逻辑树",
        description="开启或暂停此 BlenJoy 逻辑树的实时运行",
        default=True,
        update=_on_tree_changed,
    )
    blenjoy_lightbar_color: FloatVectorProperty(
        name="DualSense 灯条颜色",
        description="此逻辑树激活时自动同步到安卓手机手柄的 RGB 灯条颜色",
        subtype="COLOR",
        size=3,
        min=0.0,
        max=1.0,
        default=(0.0, 0.75, 1.0),
        update=_on_tree_changed,
    )

    @classmethod
    def poll(cls, _context) -> bool:
        return True

    def update(self) -> None:
        from ..core.runtime import request_hud_sync

        request_hud_sync()


CLASSES = (BlenJoyNodeTree,)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
