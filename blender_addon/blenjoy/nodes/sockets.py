"""Typed color-coded custom NodeSockets for BlenJoy Logic Trees (zh-CN display via tr_socket)."""

from __future__ import annotations

import bpy
from bpy.props import (
    BoolProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
)
from bpy.types import NodeSocket

from ..core.i18n import tr_socket


class BlenJoySocketEvent(NodeSocket):
    """Execution / Trigger Pulse socket (Orange)."""

    bl_idname = "BlenJoySocketEvent"
    bl_label = "事件脉冲"

    COLOR = (1.0, 0.52, 0.10, 1.0)

    def draw(self, _context, layout, _node, text):
        layout.label(text=tr_socket(text))

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


class BlenJoySocketFloat(NodeSocket):
    """Scalar Float socket (Light Grey)."""

    bl_idname = "BlenJoySocketFloat"
    bl_label = "浮点数值"

    COLOR = (0.63, 0.63, 0.63, 1.0)

    default_value: FloatProperty(name="数值", default=0.0)

    def draw(self, _context, layout, _node, text):
        label = tr_socket(text)
        if self.is_output or self.is_linked:
            layout.label(text=label)
        else:
            layout.prop(self, "default_value", text=label)

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


class BlenJoySocketVector(NodeSocket):
    """3D Vector socket (Periwinkle Blue)."""

    bl_idname = "BlenJoySocketVector"
    bl_label = "三维向量"

    COLOR = (0.39, 0.39, 0.80, 1.0)

    default_value: FloatVectorProperty(name="向量", size=3, default=(0.0, 0.0, 0.0))

    def draw(self, _context, layout, _node, text):
        label = tr_socket(text)
        if self.is_output or self.is_linked:
            layout.label(text=label)
        else:
            col = layout.column(align=True)
            col.label(text=label)
            col.prop(self, "default_value", text="")

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


class BlenJoySocketBool(NodeSocket):
    """Boolean socket (Magenta-Pink)."""

    bl_idname = "BlenJoySocketBool"
    bl_label = "布尔值"

    COLOR = (0.80, 0.42, 0.78, 1.0)

    default_value: BoolProperty(name="开关", default=False)

    def draw(self, _context, layout, _node, text):
        label = tr_socket(text)
        if self.is_output or self.is_linked:
            layout.label(text=label)
        else:
            layout.prop(self, "default_value", text=label)

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


class BlenJoySocketColor(NodeSocket):
    """RGBA Color socket (Gold)."""

    bl_idname = "BlenJoySocketColor"
    bl_label = "颜色"

    COLOR = (0.82, 0.82, 0.18, 1.0)

    default_value: FloatVectorProperty(
        name="颜色",
        subtype="COLOR",
        size=4,
        min=0.0,
        max=1.0,
        default=(0.0, 0.75, 1.0, 1.0),
    )

    def draw(self, _context, layout, _node, text):
        label = tr_socket(text)
        if self.is_output or self.is_linked:
            layout.label(text=label)
        else:
            layout.prop(self, "default_value", text=label)

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


class BlenJoySocketObject(NodeSocket):
    """Blender Object reference socket (Warm Orange-Coral)."""

    bl_idname = "BlenJoySocketObject"
    bl_label = "目标物体"

    COLOR = (0.93, 0.62, 0.36, 1.0)

    default_value: PointerProperty(name="物体", type=bpy.types.Object)

    def draw(self, _context, layout, _node, text):
        label = tr_socket(text)
        if self.is_output or self.is_linked:
            layout.label(text=label)
        else:
            layout.prop(self, "default_value", text=label)

    def draw_color(self, _context, _node):
        return self.COLOR

    @classmethod
    def draw_color_simple(cls):
        return cls.COLOR


CLASSES = (
    BlenJoySocketEvent,
    BlenJoySocketFloat,
    BlenJoySocketVector,
    BlenJoySocketBool,
    BlenJoySocketColor,
    BlenJoySocketObject,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
