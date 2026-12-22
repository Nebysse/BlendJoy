"""End-to-end headless Blender integration test for BlenJoy Addon + Native C DLL.

Run via:
  blender --background --factory-startup --python tests/test_blender_addon.py
"""

from __future__ import annotations

import json
import math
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
from blenjoy.core.native_bridge import get_bridge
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
        raise AssertionError(f"TEST FAILED: {msg}")


def send_input_packet(
    sock: socket.socket,
    seq: int,
    buttons: int = 0,
    lx: float = 0.0,
    ly: float = 0.0,
    rx: float = 0.0,
    ry: float = 0.0,
    l2: float = 0.0,
    r2: float = 0.0,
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
        0,
        0,
        0,
        0,
        0,
        0,
        1000,
        0,
        0,
        0,
        92,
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
        expected_crc = crc16_ccitt(body)
        actual_crc = struct.unpack_from("<H", raw, i + 8 + plen)[0]
        if expected_crc == actual_crc:
            frames.append((mtype, seq, raw[i + 8 : i + 8 + plen]))
            i += 10 + plen
        else:
            i += 1
    return frames


def main() -> None:
    print(f"=== BlenJoy Blender E2E Test (Blender {bpy.app.version_string}) ===")

    # 1. Register Addon & verify native DLL
    blenjoy.register()
    bridge = get_bridge()
    st = bridge.get_status()
    assert_true(st.dll_loaded, f"DLL failed to load: {st.last_error}")
    print(f"[1] Loaded blenjoy_bt.dll v{st.dll_version} | PC BT: {st.local_bt_name} ({st.local_bt_addr})")

    # 2. Start DUAL server (BT RFCOMM + TCP port 19557)
    scene = bpy.context.scene
    scene.blenjoy.transport_mode = "DUAL"
    scene.blenjoy.tcp_port = 19557
    scene.blenjoy.sync_hud_to_phone = True
    res = bpy.ops.blenjoy.start_server()
    assert_true(res == {"FINISHED"}, "start_server operator failed")
    st = bridge.get_status()
    assert_true(st.running and st.tcp_listening, "server not listening")
    print(f"[2] Server running: BT={st.bt_listening} (Ch {st.bt_rfcomm_channel}), TCP={st.tcp_listening} (:{st.tcp_port})")

    # 3. Configure Cube with multi-event bindings (Location, Rotation, Custom Prop, Shape Key, Visibility)
    cube = bpy.data.objects["Cube"]
    cube.location = (0.0, 0.0, 0.0)
    cube.rotation_euler = (0.0, 0.0, 0.0)
    cube.hide_viewport = False
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)

    # Add Shape Key "Smile"
    cube.shape_key_add(name="Basis", from_mix=False)
    sk_smile = cube.shape_key_add(name="Smile", from_mix=False)
    sk_smile.value = 0.0

    # Apply RC preset first to test preset operator
    assert_true(bpy.ops.blenjoy.apply_preset(preset="RC_MOVER") == {"FINISHED"}, "RC_MOVER preset failed")
    assert_true(len(cube.blenjoy.bindings) >= 6, "RC_MOVER should add bindings")

    # Add custom property event (CROSS -> jump_count += 1)
    b_cp = cube.blenjoy.bindings.add()
    b_cp.name = "Jump Counter"
    b_cp.input_source = "CROSS"
    b_cp.trigger_mode = "ON_PRESS"
    b_cp.target_type = "CUSTOM_PROP"
    b_cp.custom_prop_name = "jump_count"
    b_cp.action_op = "ADD"
    b_cp.value_step = 1.0
    b_cp.haptic_on_trigger = True

    # Add Shape Key binding (L2 -> Smile 0..1)
    b_sk = cube.blenjoy.bindings.add()
    b_sk.name = "Smile Morph"
    b_sk.input_source = "L2"
    b_sk.trigger_mode = "ANALOG_MAP"
    b_sk.target_type = "SHAPE_KEY"
    b_sk.shape_key_name = "Smile"
    b_sk.action_op = "MAP_RANGE"
    b_sk.value_min = 0.0
    b_sk.value_max = 1.0

    # Add Visibility toggle (TRIANGLE -> hide/show)
    b_vis = cube.blenjoy.bindings.add()
    b_vis.name = "Toggle Hide"
    b_vis.input_source = "TRIANGLE"
    b_vis.trigger_mode = "ON_PRESS"
    b_vis.target_type = "VISIBILITY"
    b_vis.action_op = "TOGGLE"

    # Configure Light with RNA Data Path binding (R2 -> data.energy 0..1000)
    light = bpy.data.objects["Light"]
    light.data.energy = 100.0
    light.blenjoy.enabled = True
    light.blenjoy.only_when_selected = False
    b_energy = light.blenjoy.bindings.add()
    b_energy.name = "Light Dimmer"
    b_energy.input_source = "R2"
    b_energy.trigger_mode = "ANALOG_MAP"
    b_energy.target_type = "DATA_PATH"
    b_energy.data_path = "data.energy"
    b_energy.action_op = "MAP_RANGE"
    b_energy.value_min = 0.0
    b_energy.value_max = 1000.0
    print("[3] Configured Cube + Light multi-object PS5 event bindings")

    # 4. Connect simulated Android PS5 phone client
    cli = socket.create_connection(("127.0.0.1", 19557), timeout=2.0)
    cli.setblocking(False)
    hello = json.dumps({"device": "Simulated PS5 Android", "protocol": 1}).encode("utf-8")
    cli.sendall(encode_frame(MsgType.HELLO, 1, hello))

    # Enable live keyframe recording!
    scene.blenjoy.record_keyframes = True
    scene.frame_set(10)

    # Send PS5 input: Left Stick X=1.0, R2=0.75, L2=0.60, CROSS + TRIANGLE pressed!
    btn_mask = (1 << ButtonBit.CROSS.value) | (1 << ButtonBit.TRIANGLE.value)
    send_input_packet(cli, seq=2, buttons=btn_mask, lx=1.0, ly=0.5, rx=-0.5, l2=0.60, r2=0.75)
    time.sleep(0.08)

    rt = get_runtime()
    changed = rt.tick_once(scene, dt_override=0.25)
    assert_true(changed, "tick_once should modify scene objects")

    print(
        f"[4] Post-tick state: Cube.loc={tuple(round(v, 3) for v in cube.location)}, "
        f"rotZ={math.degrees(cube.rotation_euler.z):.1f}deg, "
        f"jump_count={cube.get('jump_count')}, "
        f"Smile={sk_smile.value:.2f}, "
        f"hidden={cube.hide_viewport}, "
        f"Light.energy={light.data.energy:.1f}"
    )

    assert_true(cube.location.x > 0.8, "Cube should move along +X from LX")
    assert_true(cube.location.y > 0.3, "Cube should move along +Y from LY")
    assert_true(math.degrees(cube.rotation_euler.z) > 10.0, "Cube should rotate from RX")
    assert_true(abs(cube.get("jump_count", 0.0) - 1.0) < 1e-4, "Custom prop jump_count should be 1.0")
    assert_true(abs(sk_smile.value - 0.60) < 0.03, "Shape key Smile should map to L2=0.60")
    assert_true(cube.hide_viewport is True, "TRIANGLE should toggle Cube hide_viewport to True")
    assert_true(abs(light.data.energy - 750.0) < 10.0, "Light data.energy should map to R2=0.75 -> 750W")
    assert_true(cube.animation_data is not None and cube.animation_data.action is not None, "Auto-keyframe should create Action!")

    # 5. Test Interactive Input Learning (press SQUARE on phone -> binds automatically!)
    b_learn = cube.blenjoy.bindings.add()
    b_learn.name = "Learned Action"
    b_learn.input_source = "CROSS"
    cube.blenjoy.active_binding_index = len(cube.blenjoy.bindings) - 1
    assert_true(bpy.ops.blenjoy.learn_input() == {"FINISHED"}, "learn_input failed")
    assert_true(scene.blenjoy.learning_active, "learning_active should be True")

    send_input_packet(cli, seq=3, buttons=(1 << ButtonBit.SQUARE.value))
    time.sleep(0.06)
    rt.tick_once(scene, dt_override=0.016)
    assert_true(not scene.blenjoy.learning_active, "learning should complete automatically")
    assert_true(b_learn.input_source == "SQUARE", f"expected SQUARE, got {b_learn.input_source}")
    print("[5] Interactive Input Learning verified (auto-captured SQUARE button!)")

    # 6. Verify outbound HAPTIC + HUD_SYNC frames received by Android phone
    time.sleep(0.05)
    rx_bytes = b""
    try:
        rx_bytes = cli.recv(4096)
    except BlockingIOError:
        pass
    frames = parse_frames(rx_bytes)
    msg_types = [f[0] for f in frames]
    print(f"[6] Phone received {len(frames)} outbound frames from Blender: types={[hex(m) for m in msg_types]}")
    assert_true(MsgType.HAPTIC in msg_types, "Phone did not receive MSG_HAPTIC from Blender")
    assert_true(MsgType.HUD_SYNC in msg_types, "Phone did not receive MSG_HUD_SYNC from Blender")

    for mtype, _, payload in frames:
        if mtype == MsgType.HUD_SYNC:
            hud = json.loads(payload.decode("utf-8"))
            print(f"    HUD_SYNC payload: object='{hud['object']}', recording={hud['recording']}, hints={len(hud['hints'])}")
            assert_true(hud["object"] == "Cube", "HUD_SYNC object mismatch")
            assert_true("CROSS" in hud["hints"], "HUD_SYNC missing CROSS hint")

    cli.close()
    bpy.ops.blenjoy.stop_server()
    blenjoy.unregister()
    print("=== ALL BLENDER E2E INTEGRATION TESTS PASSED ===")


if __name__ == "__main__":
    main()
