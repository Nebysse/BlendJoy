"""End-to-end headless Blender test for BlenJoy Custom Logic Node Tree (`BlenJoyNodeTree`).

Run via:
  blender --background --factory-startup --python-exit-code 1 --python tests/test_logic_nodes.py
"""

from __future__ import annotations

import json
import socket
import struct
import sys
import time
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
ADDON_PARENT = ROOT / "blender_addon"
if str(ADDON_PARENT) not in sys.path:
    sys.path.insert(0, str(ADDON_PARENT))

import blenjoy
from blenjoy.core.protocol import (
    ButtonBit,
    MsgType,
    WIRE_HEADER_STRUCT,
    WIRE_INPUT_STRUCT,
    crc16_ccitt,
    encode_frame,
)
from blenjoy.core.runtime import get_runtime


def assert_true(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(f"LOGIC NODE TEST FAILED: {msg}")


def send_input(
    sock: socket.socket,
    seq: int,
    buttons: int = 0,
    lx: float = 0.0,
    ly: float = 0.0,
    rx: float = 0.0,
    ry: float = 0.0,
    l2: float = 0.0,
    r2: float = 0.0,
    gyro_on: bool = False,
    gx: float = 0.0,
    orient_pitch: float = 0.0,
    orient_yaw: float = 0.0,
    orient_roll: float = 0.0,
) -> None:
    payload = WIRE_INPUT_STRUCT.pack(
        buttons,
        int(max(-32767, min(32767, lx * 32767))),
        int(max(-32767, min(32767, ly * 32767))),
        int(max(-32767, min(32767, rx * 32767))),
        int(max(-32767, min(32767, ry * 32767))),
        int(max(0, min(65535, l2 * 65535))),
        int(max(0, min(65535, r2 * 65535))),
        0,
        0,
        0,
        1 if gyro_on else 0,
        int(max(-32767, min(32767, (gx / 5.0) * 32767))),
        0,
        0,
        0,
        0,
        1000,
        int(max(-18000, min(18000, orient_pitch * 100.0))),
        int(max(-18000, min(18000, orient_yaw * 100.0))),
        int(max(-18000, min(18000, orient_roll * 100.0))),
        95,
        0,
        int(time.monotonic() * 1000) & 0xFFFFFFFF,
    )
    sock.sendall(encode_frame(MsgType.INPUT_STATE, seq, payload))


def parse_frames(raw: bytes):
    frames = []
    i = 0
    while i + 10 <= len(raw):
        if raw[i] != 0x42 or raw[i + 1] != 0x4A:
            i += 1
            continue
        _, _, ver, mtype, seq, plen = WIRE_HEADER_STRUCT.unpack_from(raw, i)
        if ver != 1 or i + 10 + plen > len(raw):
            break
        body = raw[i : i + 8 + plen]
        if crc16_ccitt(body) == struct.unpack_from("<H", raw, i + 8 + plen)[0]:
            frames.append((mtype, seq, raw[i + 8 : i + 8 + plen]))
            i += 10 + plen
        else:
            i += 1
    return frames


def main() -> None:
    print(f"=== BlenJoy Logic Node Tree E2E Test (Blender {bpy.app.version_string}) ===")

    blenjoy.register()
    scene = bpy.context.scene
    cube = bpy.data.objects["Cube"]
    light = bpy.data.objects["Light"]
    cam = bpy.data.objects["Camera"]
    bpy.context.view_layer.objects.active = cube

    # 1. Verify all 4 1-Click Logic Tree Templates build cleanly
    for tpl in ("RC_CONTROLLER", "MULTI_OBJECT_DEMO", "GYRO_CAMERA", "SHADER_MATERIAL_FX"):
        res = bpy.ops.blenjoy.create_logic_tree_template(template=tpl)
        assert_true(res == {"FINISHED"}, f"Template {tpl} failed")
    created_trees = [ng for ng in bpy.data.node_groups if ng.bl_idname == "BlenJoyNodeTree"]
    assert_true(len(created_trees) == 4, f"Expected 4 templates, got {len(created_trees)}")
    print(f"[1] All 4 Logic Tree templates created cleanly ({sum(len(t.nodes) for t in created_trees)} total nodes)")

    # Disable template trees so we test our custom multi-object Logic Tree cleanly
    for ng in created_trees:
        ng.blenjoy_enabled = False

    # 2. Build a custom Multi-Object Closed-Loop Logic Tree
    tree = bpy.data.node_groups.new("Custom PS5 Master Logic", "BlenJoyNodeTree")
    tree.blenjoy_enabled = True
    tree.blenjoy_lightbar_color = (0.1, 0.9, 0.5)
    links = tree.links

    cube.location = (0.0, 0.0, 0.0)
    light.data.energy = 10.0
    cam.data.lens = 50.0

    # Ensure Cube has a Principled BSDF material
    mat = bpy.data.materials.new("BlenJoyTestMat")
    mat.use_nodes = True
    cube.data.materials.clear()
    cube.data.materials.append(mat)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Strength"].default_value = 0.0

    # (A) Left Stick -> Move Cube locally
    n_ls = tree.nodes.new("BlenJoyNodePS5Stick")
    n_ls.label = "Drive Cube"
    n_ls.stick = "LEFT"
    n_move = tree.nodes.new("BlenJoyNodeObjectTransform")
    n_move.transform_type = "LOCATION"
    n_move.mode = "ADD_DT"
    n_move.inputs["Object"].default_value = cube
    n_move.inputs["Speed"].default_value = 4.0
    links.new(n_ls.outputs["Vector"], n_move.inputs["Vector"])

    # (B) R2 Trigger -> Map Range(0..1 -> 0..1000) -> Smooth(0.0 instant) -> Light data.energy
    n_r2 = tree.nodes.new("BlenJoyNodePS5Trigger")
    n_r2.label = "Light Power"
    n_r2.trigger = "R2"
    n_map = tree.nodes.new("BlenJoyNodeMapRange")
    n_map.inputs["To Min"].default_value = 0.0
    n_map.inputs["To Max"].default_value = 1000.0
    n_smooth = tree.nodes.new("BlenJoyNodeSmooth")
    n_smooth.smoothing = 0.0
    n_light_prop = tree.nodes.new("BlenJoyNodeObjectProperty")
    n_light_prop.target_type = "DATA_PATH"
    n_light_prop.prop_path = "data.energy"
    n_light_prop.inputs["Object"].default_value = light
    links.new(n_r2.outputs["Value"], n_map.inputs["Value"])
    links.new(n_map.outputs["Result"], n_smooth.inputs["Float In"])
    links.new(n_smooth.outputs["Float Out"], n_light_prop.inputs["Value"])

    # (C) Button Chord: L1 AND CROSS -> On Rising -> Counter (+2) -> Cube["chord_score"] + Debug Monitor
    n_l1 = tree.nodes.new("BlenJoyNodePS5Button")
    n_l1.button = "L1"
    n_l1.label = "Chord Mod"
    n_cross = tree.nodes.new("BlenJoyNodePS5Button")
    n_cross.button = "CROSS"
    n_cross.label = "Boost Score"
    n_and = tree.nodes.new("BlenJoyNodeLogicGate")
    n_and.gate = "AND"
    n_cnt = tree.nodes.new("BlenJoyNodeCounter")
    n_cnt.inputs["Step"].default_value = 2.0
    n_cp = tree.nodes.new("BlenJoyNodeObjectProperty")
    n_cp.target_type = "CUSTOM_PROP"
    n_cp.prop_path = "chord_score"
    n_cp.inputs["Object"].default_value = cube
    n_dbg = tree.nodes.new("BlenJoyNodeDebug")

    links.new(n_l1.outputs["Held"], n_and.inputs["A"])
    links.new(n_cross.outputs["Held"], n_and.inputs["B"])
    links.new(n_and.outputs["On Rising"], n_cnt.inputs["Increment"])
    links.new(n_cnt.outputs["Value"], n_cp.inputs["Value"])
    links.new(n_cnt.outputs["Value"], n_dbg.inputs["Float"])

    # (D) CIRCLE -> Toggle (0.0 <-> 5.0) -> Cube Principled BSDF Emission Strength!
    n_circle = tree.nodes.new("BlenJoyNodePS5Button")
    n_circle.button = "CIRCLE"
    n_circle.label = "Toggle Glow"
    n_tog = tree.nodes.new("BlenJoyNodeToggle")
    n_tog.inputs["Value A (Off)"].default_value = 0.0
    n_tog.inputs["Value B (On)"].default_value = 5.0
    n_mat = tree.nodes.new("BlenJoyNodeObjectProperty")
    n_mat.target_type = "MATERIAL_BSDF"
    n_mat.bsdf_input = "Emission Strength"
    n_mat.inputs["Object"].default_value = cube
    links.new(n_circle.outputs["On Press"], n_tog.inputs["Toggle"])
    links.new(n_tog.outputs["Value"], n_mat.inputs["Value"])

    # (E) Closed-Loop Read: Get Cube Location -> Separate XYZ (X) -> Compare (> 0.5) -> Send Phone Haptic!
    n_get = tree.nodes.new("BlenJoyNodeGetObjectProp")
    n_get.source_type = "LOCATION"
    n_get.inputs["Object"].default_value = cube
    n_sep = tree.nodes.new("BlenJoyNodeSeparateXYZ")
    n_cmp = tree.nodes.new("BlenJoyNodeCompare")
    n_cmp.operator = "GT"
    n_cmp.inputs["B"].default_value = 0.5
    n_hap = tree.nodes.new("BlenJoyNodeSendHaptic")
    n_hap.pattern = "DOUBLE_PULSE"
    links.new(n_get.outputs["Vector"], n_sep.inputs["Vector"])
    links.new(n_sep.outputs["X"], n_cmp.inputs["A"])
    links.new(n_cmp.outputs["On True"], n_hap.inputs["Trigger"])

    # (E2) 6-DoF Gyro Orientation -> Camera Rotation (SET)
    n_gyro = tree.nodes.new("BlenJoyNodePS5Gyro")
    n_gyro.label = "体感姿态"
    n_cam_rot = tree.nodes.new("BlenJoyNodeObjectTransform")
    n_cam_rot.transform_type = "ROTATION_DEG"
    n_cam_rot.mode = "SET"
    n_cam_rot.inputs["Object"].default_value = cam
    n_cam_rot.inputs["Speed"].default_value = 1.0
    links.new(n_gyro.outputs["Orientation (Deg)"], n_cam_rot.inputs["Vector"])

    # (F) Cycle Guard Test: Math node wired back into itself should never crash!
    n_cyc = tree.nodes.new("BlenJoyNodeMath")
    n_cyc.operation = "ADD"
    links.new(n_cyc.outputs["Result"], n_cyc.inputs["A"])
    print(f"[2] Built Custom Multi-Object Closed-Loop Logic Tree ({len(tree.nodes)} nodes, {len(tree.links)} links)")

    # 3. Start Native C DLL Server & connect simulated Android phone
    scene.blenjoy.transport_mode = "DUAL"
    scene.blenjoy.tcp_port = 19558
    scene.blenjoy.sync_hud_to_phone = True
    assert_true(bpy.ops.blenjoy.start_server() == {"FINISHED"}, "start_server failed")

    cli = socket.create_connection(("127.0.0.1", 19558), timeout=2.0)
    cli.setblocking(False)
    cli.sendall(encode_frame(MsgType.HELLO, 1, b'{"device":"PS5 Logic Tester","protocol":1}'))

    rt = get_runtime()
    # Tick 0 baseline (Cube X = 0.0 so Compare starts False)
    send_input(cli, seq=2)
    time.sleep(0.05)
    rt.tick_once(scene, dt_override=0.05)

    # Tick 1: Move LX=1.0, R2=0.80, Chord L1+CROSS, press CIRCLE, Gyro ON with Orientation (30.5, -45.0, 12.0)
    mask = (1 << ButtonBit.L1.value) | (1 << ButtonBit.CROSS.value) | (1 << ButtonBit.CIRCLE.value)
    send_input(
        cli,
        seq=3,
        buttons=mask,
        lx=1.0,
        r2=0.80,
        gyro_on=True,
        gx=1.5,
        orient_pitch=30.5,
        orient_yaw=-45.0,
        orient_roll=12.0,
    )
    time.sleep(0.06)
    rt.tick_once(scene, dt_override=0.25)

    # Tick 2: Compare reads updated Cube X (> 0.5) and triggers Phone Haptic!
    rt.tick_once(scene, dt_override=0.05)

    import math as _math
    cam_deg = tuple(round(_math.degrees(a), 1) for a in cam.rotation_euler)
    print(
        f"[3] Post-eval: Cube.loc.x={cube.location.x:.3f}, Light.energy={light.data.energy:.1f}, "
        f"chord_score={cube.get('chord_score')}, BSDF.Emission={bsdf.inputs['Emission Strength'].default_value:.1f}, "
        f"CamRot={cam_deg}deg, Debug='{n_dbg.last_display}'"
    )

    assert_true(cube.location.x > 0.85, f"Expected Cube.x > 0.85, got {cube.location.x}")
    assert_true(abs(light.data.energy - 800.0) < 10.0, f"Expected Light energy ~800, got {light.data.energy}")
    assert_true(abs(cube.get("chord_score", 0.0) - 2.0) < 1e-4, f"Expected chord_score == 2.0, got {cube.get('chord_score')}")
    assert_true(abs(bsdf.inputs["Emission Strength"].default_value - 5.0) < 1e-4, "BSDF Emission Strength should toggle to 5.0")
    assert_true(abs(cam_deg[0] - 30.5) < 0.2 and abs(cam_deg[1] - 12.0) < 0.2 and abs(cam_deg[2] - (-45.0)) < 0.2, f"Camera Gyro Orientation mismatch: {cam_deg}")
    assert_true("2.000" in n_dbg.last_display, f"Debug node should show 2.000, got '{n_dbg.last_display}'")

    # 4. Verify outbound HUD_SYNC (with Logic Tree name & hints) + HAPTIC received on phone
    time.sleep(0.05)
    rx = b""
    try:
        rx = cli.recv(4096)
    except BlockingIOError:
        pass
    frames = parse_frames(rx)
    mtypes = [f[0] for f in frames]
    print(f"[4] Phone received {len(frames)} outbound frames from Logic Tree: {[hex(m) for m in mtypes]}")
    assert_true(MsgType.HAPTIC in mtypes, "Closed-loop Compare -> Send Haptic packet not received!")
    assert_true(MsgType.HUD_SYNC in mtypes, "Logic Tree HUD_SYNC packet not received!")

    for mtype, _, payload in frames:
        if mtype == MsgType.HUD_SYNC:
            hud = json.loads(payload.decode("utf-8"))
            print(f"    Logic Tree HUD: object='{hud['object']}', led={hud['led']}, hints={hud['hints']}")
            assert_true(hud["object"] == "Custom PS5 Master Logic", f"Expected tree name in HUD, got {hud['object']}")
            assert_true(hud["hints"].get("CROSS") == "Boost Score", "Missing CROSS label from Logic Node")
            assert_true(hud["hints"].get("R2") == "Light Power", "Missing R2 label from Logic Node")

    cli.close()
    bpy.ops.blenjoy.stop_server()
    blenjoy.unregister()
    print("=== ALL BLENJOY LOGIC NODE TREE TESTS PASSED ===")


if __name__ == "__main__":
    main()
