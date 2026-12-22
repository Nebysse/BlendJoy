"""Base Node class for all BlenJoy Logic Tree nodes."""

from __future__ import annotations

from bpy.types import Node

# Subtle node header tint colors by category for clear visual scanning
COLOR_INPUT = (0.14, 0.34, 0.48)
COLOR_LOGIC = (0.24, 0.28, 0.36)
COLOR_OBJECT = (0.45, 0.25, 0.14)
COLOR_FEEDBACK = (0.34, 0.18, 0.42)


class BlenJoyNode(Node):
    """Shared base class for nodes belonging to `BlenJoyNodeTree`."""

    bl_width_default = 200.0
    bj_category = "LOGIC"

    @classmethod
    def poll(cls, ntree) -> bool:
        return ntree.bl_idname == "BlenJoyNodeTree"

    def apply_category_color(self, rgb) -> None:
        self.use_custom_color = True
        self.color = rgb

    def copy(self, _node) -> None:
        pass
