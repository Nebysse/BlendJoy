"""UIList for per-object BlenJoy PS5 event bindings (zh-CN)."""

from __future__ import annotations

import bpy
from bpy.types import UIList

from ..core.protocol import INPUT_LABEL_MAP


def _short_target(item) -> str:
    t = item.target_type
    names = {"LOCATION": "位置", "ROTATION": "旋转", "SCALE": "缩放"}
    if t in names:
        axis = "等比" if item.axis_component == "UNIFORM" else item.axis_component
        return f"{names[t]}.{axis}"
    if t == "CUSTOM_PROP":
        return f'属性["{item.custom_prop_name}"]'
    if t == "DATA_PATH":
        p = item.data_path
        return p if len(p) <= 20 else ("…" + p[-19:])
    if t == "SHAPE_KEY":
        return f"形态键:{item.shape_key_name}"
    if t == "TIMELINE":
        return "时间轴"
    if t == "VISIBILITY":
        return "可见性"
    return "Python"


class BLENJOY_UL_bindings(UIList):
    bl_idname = "BLENJOY_UL_bindings"

    def draw_item(
        self, _context, layout, _data, item, _icon, _active_data, _active_propname, _index
    ):
        if self.layout_type in {"DEFAULT", "COMPACT"}:
            row = layout.row(align=True)
            row.prop(item, "enabled", text="")
            inp_label = INPUT_LABEL_MAP.get(item.input_source, item.input_source)
            short_inp = inp_label.split(" ")[0] if len(inp_label) > 10 else inp_label
            if item.modifier_button != "NONE":
                short_inp = f"{item.modifier_button}+{short_inp}"
            row.label(text=short_inp, icon="EVENT_SPACEKEY")
            row.label(text=f"→ {_short_target(item)}")
            row.prop(item, "name", text="", emboss=False)
        elif self.layout_type == "GRID":
            layout.alignment = "CENTER"
            layout.label(text=item.name)


CLASSES = (BLENJOY_UL_bindings,)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
