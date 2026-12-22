"""ctypes FFI bridge to native C11 DLL (blenjoy_bt.dll)."""

from __future__ import annotations

import ctypes
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from .protocol import ButtonBit, EventKind, HapticPattern, TransportMode


class BJControllerStateC(ctypes.Structure):
    _fields_ = [
        ("buttons", ctypes.c_uint32),
        ("prev_buttons", ctypes.c_uint32),
        ("lx", ctypes.c_float),
        ("ly", ctypes.c_float),
        ("rx", ctypes.c_float),
        ("ry", ctypes.c_float),
        ("l2", ctypes.c_float),
        ("r2", ctypes.c_float),
        ("touch_x", ctypes.c_float),
        ("touch_y", ctypes.c_float),
        ("touch_active", ctypes.c_uint8),
        ("gyro_active", ctypes.c_uint8),
        ("battery_pct", ctypes.c_uint8),
        ("connected", ctypes.c_uint8),
        ("gyro_x", ctypes.c_float),
        ("gyro_y", ctypes.c_float),
        ("gyro_z", ctypes.c_float),
        ("accel_x", ctypes.c_float),
        ("accel_y", ctypes.c_float),
        ("accel_z", ctypes.c_float),
        ("orient_pitch", ctypes.c_float),
        ("orient_yaw", ctypes.c_float),
        ("orient_roll", ctypes.c_float),
        ("seq", ctypes.c_uint32),
        ("timestamp_ms", ctypes.c_uint32),
        ("host_rx_time_ms", ctypes.c_uint64),
    ]


class BJInputEventC(ctypes.Structure):
    _fields_ = [
        ("kind", ctypes.c_uint32),
        ("button_bit", ctypes.c_uint32),
        ("timestamp_ms", ctypes.c_uint64),
    ]


class BJStatusC(ctypes.Structure):
    _fields_ = [
        ("running", ctypes.c_int32),
        ("transport_mode", ctypes.c_int32),
        ("bt_listening", ctypes.c_int32),
        ("bt_rfcomm_channel", ctypes.c_int32),
        ("tcp_listening", ctypes.c_int32),
        ("tcp_port", ctypes.c_int32),
        ("client_connected", ctypes.c_int32),
        ("client_is_bt", ctypes.c_int32),
        ("packets_rx", ctypes.c_uint64),
        ("packets_tx", ctypes.c_uint64),
        ("crc_errors", ctypes.c_uint64),
        ("packets_per_sec", ctypes.c_float),
        ("local_bt_name", ctypes.c_char * 64),
        ("local_bt_addr", ctypes.c_char * 32),
        ("client_name", ctypes.c_char * 64),
        ("client_addr", ctypes.c_char * 64),
        ("last_error", ctypes.c_char * 256),
    ]


class BJWireInputStateC(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("buttons", ctypes.c_uint32),
        ("lx", ctypes.c_int16),
        ("ly", ctypes.c_int16),
        ("rx", ctypes.c_int16),
        ("ry", ctypes.c_int16),
        ("l2", ctypes.c_uint16),
        ("r2", ctypes.c_uint16),
        ("touch_x", ctypes.c_int16),
        ("touch_y", ctypes.c_int16),
        ("touch_active", ctypes.c_uint8),
        ("flags", ctypes.c_uint8),
        ("gyro_x", ctypes.c_int16),
        ("gyro_y", ctypes.c_int16),
        ("gyro_z", ctypes.c_int16),
        ("accel_x", ctypes.c_int16),
        ("accel_y", ctypes.c_int16),
        ("accel_z", ctypes.c_int16),
        ("orient_pitch", ctypes.c_int16),
        ("orient_yaw", ctypes.c_int16),
        ("orient_roll", ctypes.c_int16),
        ("battery_pct", ctypes.c_uint8),
        ("reserved", ctypes.c_uint8),
        ("timestamp_ms", ctypes.c_uint32),
    ]


@dataclass
class ControllerSnapshot:
    buttons: int = 0
    prev_buttons: int = 0
    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    l2: float = 0.0
    r2: float = 0.0
    touch_x: float = 0.0
    touch_y: float = 0.0
    touch_active: int = 0
    gyro_active: bool = False
    battery_pct: int = 100
    connected: bool = False
    gyro_x: float = 0.0
    gyro_y: float = 0.0
    gyro_z: float = 0.0
    accel_x: float = 0.0
    accel_y: float = 0.0
    accel_z: float = 0.0
    orient_pitch: float = 0.0
    orient_yaw: float = 0.0
    orient_roll: float = 0.0
    seq: int = 0
    timestamp_ms: int = 0
    host_rx_time_ms: int = 0

    def is_pressed(self, button_id: str) -> bool:
        try:
            bit = ButtonBit[button_id].value
            return bool(self.buttons & (1 << bit))
        except KeyError:
            return False

    def get_axis(self, axis_id: str) -> float:
        mapping = {
            "LX": self.lx,
            "LY": self.ly,
            "RX": self.rx,
            "RY": self.ry,
            "L2": self.l2,
            "R2": self.r2,
            "TOUCH_X": self.touch_x if self.touch_active else 0.0,
            "TOUCH_Y": self.touch_y if self.touch_active else 0.0,
            "GYRO_X": self.gyro_x if self.gyro_active else 0.0,
            "GYRO_Y": self.gyro_y if self.gyro_active else 0.0,
            "GYRO_Z": self.gyro_z if self.gyro_active else 0.0,
            "ACCEL_X": self.accel_x if self.gyro_active else 0.0,
            "ACCEL_Y": self.accel_y if self.gyro_active else 0.0,
            "ACCEL_Z": self.accel_z if self.gyro_active else 0.0,
            "ORIENT_PITCH": self.orient_pitch if self.gyro_active else 0.0,
            "ORIENT_YAW": self.orient_yaw if self.gyro_active else 0.0,
            "ORIENT_ROLL": self.orient_roll if self.gyro_active else 0.0,
        }
        return mapping.get(axis_id, 0.0)


@dataclass
class InputEvent:
    kind: EventKind
    button_bit: int
    timestamp_ms: int

    @property
    def button_id(self) -> Optional[str]:
        if self.button_bit == 0xFFFFFFFF:
            return None
        try:
            return ButtonBit(self.button_bit).name
        except ValueError:
            return None


@dataclass
class BridgeStatus:
    dll_loaded: bool = False
    dll_version: str = ""
    dll_path: str = ""
    running: bool = False
    transport_mode: int = 0
    bt_listening: bool = False
    bt_rfcomm_channel: int = 0
    tcp_listening: bool = False
    tcp_port: int = 0
    client_connected: bool = False
    client_is_bt: bool = False
    packets_rx: int = 0
    packets_tx: int = 0
    crc_errors: int = 0
    packets_per_sec: float = 0.0
    local_bt_name: str = ""
    local_bt_addr: str = ""
    client_name: str = ""
    client_addr: str = ""
    last_error: str = ""


class BlenJoyNativeBridge:
    """Thread-safe Python facade around blenjoy_bt.dll."""

    def __init__(self) -> None:
        self._lib: Optional[ctypes.CDLL] = None
        self._dll_path: Path = Path(__file__).resolve().parent.parent / "bin" / "blenjoy_bt.dll"
        self._dll_dir_handle = None
        self._load_error: str = ""
        self._events_buf = (BJInputEventC * 64)()
        self._state_buf = BJControllerStateC()
        self._status_buf = BJStatusC()

    @property
    def is_loaded(self) -> bool:
        return self._lib is not None

    @property
    def load_error(self) -> str:
        return self._load_error

    def load(self) -> bool:
        if self._lib is not None:
            return True

        if not self._dll_path.exists():
            self._load_error = f"Native DLL missing: {self._dll_path}"
            return False

        try:
            if hasattr(os, "add_dll_directory"):
                self._dll_dir_handle = os.add_dll_directory(str(self._dll_path.parent))
            lib = ctypes.CDLL(str(self._dll_path))
            self._bind_signatures(lib)
            rc = lib.bj_init()
            if rc != 0:
                self._load_error = f"bj_init() failed with code {rc}"
                return False
            self._lib = lib
            self._load_error = ""
            return True
        except Exception as exc:
            self._load_error = f"Failed to load blenjoy_bt.dll: {exc}"
            self._lib = None
            return False

    def _bind_signatures(self, lib: ctypes.CDLL) -> None:
        lib.bj_get_version.argtypes = []
        lib.bj_get_version.restype = ctypes.c_char_p

        lib.bj_init.argtypes = []
        lib.bj_init.restype = ctypes.c_int

        lib.bj_shutdown.argtypes = []
        lib.bj_shutdown.restype = None

        lib.bj_set_config.argtypes = [ctypes.c_float, ctypes.c_uint32]
        lib.bj_set_config.restype = None

        lib.bj_start_server.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint16]
        lib.bj_start_server.restype = ctypes.c_int

        lib.bj_stop_server.argtypes = []
        lib.bj_stop_server.restype = None

        lib.bj_get_status.argtypes = [ctypes.POINTER(BJStatusC)]
        lib.bj_get_status.restype = ctypes.c_int

        lib.bj_poll_state.argtypes = [
            ctypes.POINTER(BJControllerStateC),
            ctypes.POINTER(BJInputEventC),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
        ]
        lib.bj_poll_state.restype = ctypes.c_int

        lib.bj_send_haptic.argtypes = [
            ctypes.c_uint8,
            ctypes.c_uint8,
            ctypes.c_uint16,
            ctypes.c_uint8,
            ctypes.c_uint8,
            ctypes.c_uint8,
            ctypes.c_uint8,
        ]
        lib.bj_send_haptic.restype = ctypes.c_int

        lib.bj_send_hud_sync.argtypes = [ctypes.c_char_p]
        lib.bj_send_hud_sync.restype = ctypes.c_int

        lib.bj_inject_state.argtypes = [ctypes.POINTER(BJWireInputStateC)]
        lib.bj_inject_state.restype = ctypes.c_int

        lib.bj_get_last_error.argtypes = [ctypes.c_char_p, ctypes.c_int]
        lib.bj_get_last_error.restype = ctypes.c_int

    def shutdown(self) -> None:
        if self._lib is not None:
            try:
                self._lib.bj_shutdown()
            except Exception:
                pass
        if self._dll_dir_handle is not None:
            try:
                self._dll_dir_handle.close()
            except Exception:
                pass
            self._dll_dir_handle = None

    def set_config(self, stick_deadzone: float, double_tap_ms: int) -> None:
        if self._lib is None and not self.load():
            return
        self._lib.bj_set_config(float(stick_deadzone), int(double_tap_ms))

    def start_server(
        self,
        mode: TransportMode = TransportMode.DUAL,
        bt_service_name: str = "BlenJoy PS5 Controller",
        tcp_port: int = 19555,
    ) -> Tuple[bool, str]:
        if not self.load():
            return False, self._load_error
        rc = self._lib.bj_start_server(
            int(mode),
            bt_service_name.encode("utf-8"),
            int(tcp_port),
        )
        if rc != 0:
            return False, self.get_last_error() or f"bj_start_server returned {rc}"
        return True, ""

    def stop_server(self) -> None:
        if self._lib is not None:
            self._lib.bj_stop_server()

    def get_last_error(self) -> str:
        if self._lib is None:
            return self._load_error
        buf = ctypes.create_string_buffer(256)
        self._lib.bj_get_last_error(buf, 256)
        return buf.value.decode("utf-8", errors="replace")

    def get_status(self) -> BridgeStatus:
        if self._lib is None:
            return BridgeStatus(
                dll_loaded=False,
                dll_path=str(self._dll_path),
                last_error=self._load_error,
            )

        rc = self._lib.bj_get_status(ctypes.byref(self._status_buf))
        if rc != 0:
            return BridgeStatus(dll_loaded=True, dll_path=str(self._dll_path), last_error="bj_get_status failed")

        s = self._status_buf
        ver_raw = self._lib.bj_get_version()
        return BridgeStatus(
            dll_loaded=True,
            dll_version=ver_raw.decode("utf-8", errors="replace") if ver_raw else "",
            dll_path=str(self._dll_path),
            running=bool(s.running),
            transport_mode=int(s.transport_mode),
            bt_listening=bool(s.bt_listening),
            bt_rfcomm_channel=int(s.bt_rfcomm_channel),
            tcp_listening=bool(s.tcp_listening),
            tcp_port=int(s.tcp_port),
            client_connected=bool(s.client_connected),
            client_is_bt=bool(s.client_is_bt),
            packets_rx=int(s.packets_rx),
            packets_tx=int(s.packets_tx),
            crc_errors=int(s.crc_errors),
            packets_per_sec=float(s.packets_per_sec),
            local_bt_name=s.local_bt_name.decode("utf-8", errors="replace"),
            local_bt_addr=s.local_bt_addr.decode("utf-8", errors="replace"),
            client_name=s.client_name.decode("utf-8", errors="replace"),
            client_addr=s.client_addr.decode("utf-8", errors="replace"),
            last_error=s.last_error.decode("utf-8", errors="replace"),
        )

    def poll(self) -> Tuple[ControllerSnapshot, List[InputEvent]]:
        if self._lib is None:
            return ControllerSnapshot(), []

        ev_count = ctypes.c_int(0)
        rc = self._lib.bj_poll_state(
            ctypes.byref(self._state_buf),
            self._events_buf,
            len(self._events_buf),
            ctypes.byref(ev_count),
        )
        if rc != 0:
            return ControllerSnapshot(), []

        c = self._state_buf
        snap = ControllerSnapshot(
            buttons=int(c.buttons),
            prev_buttons=int(c.prev_buttons),
            lx=float(c.lx),
            ly=float(c.ly),
            rx=float(c.rx),
            ry=float(c.ry),
            l2=float(c.l2),
            r2=float(c.r2),
            touch_x=float(c.touch_x),
            touch_y=float(c.touch_y),
            touch_active=int(c.touch_active),
            gyro_active=bool(c.gyro_active),
            battery_pct=int(c.battery_pct),
            connected=bool(c.connected),
            gyro_x=float(c.gyro_x),
            gyro_y=float(c.gyro_y),
            gyro_z=float(c.gyro_z),
            accel_x=float(c.accel_x),
            accel_y=float(c.accel_y),
            accel_z=float(c.accel_z),
            orient_pitch=float(c.orient_pitch),
            orient_yaw=float(c.orient_yaw),
            orient_roll=float(c.orient_roll),
            seq=int(c.seq),
            timestamp_ms=int(c.timestamp_ms),
            host_rx_time_ms=int(c.host_rx_time_ms),
        )

        events: List[InputEvent] = []
        for i in range(ev_count.value):
            ev = self._events_buf[i]
            try:
                kind = EventKind(ev.kind)
            except ValueError:
                continue
            events.append(InputEvent(kind=kind, button_bit=int(ev.button_bit), timestamp_ms=int(ev.timestamp_ms)))

        return snap, events

    def send_haptic(
        self,
        left_motor: int = 160,
        right_motor: int = 120,
        duration_ms: int = 80,
        led_rgb: Tuple[int, int, int] = (0, 180, 255),
        pattern: HapticPattern = HapticPattern.CLICK,
    ) -> bool:
        if self._lib is None:
            return False
        rc = self._lib.bj_send_haptic(
            max(0, min(255, int(left_motor))),
            max(0, min(255, int(right_motor))),
            max(0, min(5000, int(duration_ms))),
            max(0, min(255, int(led_rgb[0]))),
            max(0, min(255, int(led_rgb[1]))),
            max(0, min(255, int(led_rgb[2]))),
            int(pattern),
        )
        return rc == 0

    def send_hud_sync(self, payload: dict) -> bool:
        if self._lib is None:
            return False
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > 2000:
            raw = raw[:2000]
        return self._lib.bj_send_hud_sync(raw) == 0

    def inject_state(self, wire: BJWireInputStateC) -> bool:
        if self._lib is None and not self.load():
            return False
        return self._lib.bj_inject_state(ctypes.byref(wire)) == 0


# Module-level singleton bridge
_BRIDGE = BlenJoyNativeBridge()


def get_bridge() -> BlenJoyNativeBridge:
    return _BRIDGE
