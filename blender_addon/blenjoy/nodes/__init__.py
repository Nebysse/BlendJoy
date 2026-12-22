"""BlenJoy Custom Logic Node Tree subsystem registration."""

from __future__ import annotations

from . import input_nodes, logic_nodes, menus, object_nodes, sockets, templates, tree

_SUBMODULES = (
    tree,
    sockets,
    input_nodes,
    logic_nodes,
    object_nodes,
    templates,
    menus,
)


def register() -> None:
    for mod in _SUBMODULES:
        mod.register()


def unregister() -> None:
    for mod in reversed(_SUBMODULES):
        mod.unregister()
