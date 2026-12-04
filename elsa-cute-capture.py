#!/usr/bin/env python3
import datetime
import glob
import math
import os
import re
import shutil
import subprocess
import threading
import time

# Use GTK4's OpenGL renderer so it doesn't print the harmless Intel Vulkan warning
os.environ.setdefault("GSK_RENDERER", "gl")

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Graphene", "1.0")
gi.require_version("Gst", "1.0")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gst, Gtk

Gst.init(None)

APP_NAME = "Elsa-Cute-Capture"
APP_VERSION = "v1.1"
AUTHOR_URL = "https://elsaballerina.github.io/"

ELGATO_VID = "0fd9"
HD60X_PID = "0082"

CONFIG_DIR = os.path.expanduser("~/.config/elsa-cute-capture")
FACTORY_EDID_BACKUP = os.path.join(CONFIG_DIR, "factory_edid_backup.bin")

STREAM_LINK_URL = (
    "https://help.elgato.com/hc/en-us/articles/"
    "360028241631-Elgato-4K-Capture-Utility-How-to-use-Stream-Link"
)
HDR_RECORDING_URL = (
    "https://help.elgato.com/hc/en-us/articles/"
    "360039722952-Elgato-4K-Capture-Utility-Recording-and-playback-of-HDR-video"
)

FORMAT_OPTIONS = [
    "720p30", "720p60", "1080p30", "1080p60",
    "1440p30", "1440p60", "2160p30", "2160p60",
]

# Maps UI format choices to exact NV12 capture modes exposed by the HD60 X
FORMAT_CAPS_MAP = {
    "720p30": (1280, 720, 30),
    "720p60": (1280, 720, 60),
    "1080p30": (1920, 1080, 30),
    "1080p60": (1920, 1080, 60),
    "1440p30": (2560, 1440, 30),
    "1440p60": (2560, 1440, 60),
    "2160p30": (3840, 2160, 30),
    "2160p60": (3840, 2160, 30),  # HD60 X passes through 4K60 and captures 4K30 over USB
}

AUDIO_INPUT_OPTIONS = ["HDMI Audio", "Analog Audio"]
COLOR_RANGE_OPTIONS = ["Bypass (Same as input)", "Expand", "Shrink"]
EDID_MODE_OPTIONS = ["Internal", "Display", "Merged"]
EDID_INTERNAL_OPTIONS = [
    "Default",
    "1080p",
    "1080p120 for mobile",
    "1080p for Steam Deck",
    "1280x800 for Steam Deck",
    "1440p",
    "3440x1440",
    "Custom",
]

APP_CSS = """
.elgato-topbar {
    padding: 4px 12px 0 12px;
    border-bottom: 1px solid alpha(@window_fg_color, 0.10);
}

.mode-tab {
    padding: 7px 16px;
    border-radius: 6px 6px 0 0;
    font-weight: 600;
    font-size: 13px;
    background: transparent;
    border: 1px solid transparent;
    border-bottom: none;
    margin-bottom: -1px;
    opacity: 0.72;
}

.mode-tab:hover {
    opacity: 0.95;
    background: alpha(@window_fg_color, 0.05);
}

.mode-tab.active-tab {
    opacity: 1.0;
    background: alpha(@window_fg_color, 0.11);
    border-color: alpha(@window_fg_color, 0.14);
}

.hdr-badge {
    border: 1px solid alpha(@window_fg_color, 0.45);
    border-radius: 3px;
    padding: 1px 5px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
    opacity: 0.85;
}

.status-meta {
    font-size: 12px;
    opacity: 0.78;
}

.preview-canvas {
    background-color: #090a0e;
}

.transport-bar {
    padding: 8px 16px;
    border-top: 1px solid alpha(@window_fg_color, 0.10);
}

.capture-title-entry {
    background: transparent;
    border: 1px solid transparent;
    box-shadow: none;
    font-weight: 500;
    font-size: 13px;
    min-width: 245px;
    padding: 4px 8px;
}

.capture-title-entry:focus {
    background: alpha(@window_fg_color, 0.06);
    border-color: alpha(@window_fg_color, 0.18);
}

.record-outer {
    min-width: 28px;
    min-height: 28px;
    padding: 0;
    border-radius: 999px;
    border: 2px solid alpha(@window_fg_color, 0.55);
    background-color: #b8222e;
    transition: all 140ms ease;
}

.record-outer:hover {
    background-color: #e02b3a;
    border-color: alpha(@window_fg_color, 0.85);
}

.record-outer.recording {
    background-color: #ff2638;
    border-color: #ff6b78;
    box-shadow: 0 0 12px alpha(#ff2638, 0.75);
}

.timer-label {
    font-family: monospace;
    font-size: 16px;
    font-weight: 600;
    letter-spacing: 0.8px;
}

.transport-icon-btn {
    padding: 5px 8px;
    border-radius: 5px;
    min-width: 32px;
    min-height: 28px;
}

.transport-icon-btn.active-toggle {
    background-color: alpha(@accent_bg_color, 0.25);
    color: @accent_color;
}

.transport-icon-btn.muted-toggle {
    opacity: 0.55;
}

/* Library */
.lib-sidebar {
    border-right: 1px solid alpha(@window_fg_color, 0.10);
    background-color: alpha(@window_fg_color, 0.025);
}

.lib-sidebar-row {
    padding: 6px 12px;
    border-radius: 6px;
    margin: 1px 6px;
}

.count-pill {
    background-color: alpha(@window_fg_color, 0.22);
    border-radius: 999px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 700;
    min-width: 18px;
}

.lib-bottom-bar {
    padding: 4px 8px;
    border-top: 1px solid alpha(@window_fg_color, 0.10);
}

.lib-toolbar {
    padding: 10px 16px;
    border-bottom: 1px solid alpha(@window_fg_color, 0.08);
}

.seg-btn {
    padding: 4px 12px;
    font-size: 12px;
    min-height: 26px;
}

/* Preferences Dialog */
.prefs-tab-bar {
    padding: 8px 14px 0 14px;
    border-bottom: 1px solid alpha(@window_fg_color, 0.12);
}

.prefs-tab-btn {
    padding: 6px 14px;
    border-radius: 5px 5px 0 0;
    font-size: 13px;
    font-weight: 500;
    background: alpha(@window_fg_color, 0.03);
    border: 1px solid alpha(@window_fg_color, 0.10);
    border-bottom: none;
    margin-bottom: -1px;
    opacity: 0.72;
}

.prefs-tab-btn:hover {
    opacity: 0.95;
}

.prefs-tab-btn.active-pref-tab {
    opacity: 1.0;
    font-weight: 600;
    background: alpha(@window_fg_color, 0.12);
    border-color: alpha(@window_fg_color, 0.18);
}

.prefs-footer {
    padding: 12px 18px;
    border-top: 1px solid alpha(@window_fg_color, 0.10);
}

.pref-label {
    font-size: 13px;
    opacity: 0.92;
}

.pref-dim {
    font-size: 12px;
    opacity: 0.65;
}

button.info-circle-btn {
    min-width: 20px;
    min-height: 20px;
    padding: 0;
    margin: 0;
    border-radius: 999px;
    border: 1px solid alpha(@window_fg_color, 0.45);
    background: transparent;
    font-size: 11px;
    font-weight: 700;
    opacity: 0.8;
}

button.info-circle-btn:hover {
    opacity: 1.0;
    background: alpha(@window_fg_color, 0.10);
}

.video-card {
    padding: 10px;
    border-radius: 8px;
    background-color: alpha(@window_fg_color, 0.05);
    border: 1px solid alpha(@window_fg_color, 0.10);
}

/* About Tab */
.about-title {
    font-size: 24px;
    font-weight: 700;
    letter-spacing: 0.3px;
}

.about-credit {
    font-size: 15px;
    font-weight: 500;
}

.about-card {
    padding: 14px 20px;
    border-radius: 10px;
    background-color: alpha(@window_fg_color, 0.04);
    border: 1px solid alpha(@window_fg_color, 0.10);
}
"""


# ---------------------------------------------------------------------------
# EDID Builder & Linux DRM Display EDID Helpers
# ---------------------------------------------------------------------------
def _edid_checksum(block128: bytearray) -> int:
    return (256 - (sum(block128[:127]) % 256)) % 256


def _build_dtd(
    pixel_clock_10khz: int,
    h_active: int,
    h_blank: int,
    v_active: int,
    v_blank: int,
    h_sync_off: int,
    h_sync_pulse: int,
    v_sync_off: int,
    v_sync_pulse: int,
) -> bytes:
    dtd = bytearray(18)
    dtd[0] = pixel_clock_10khz & 0xFF
    dtd[1] = (pixel_clock_10khz >> 8) & 0xFF
    dtd[2] = h_active & 0xFF
    dtd[3] = h_blank & 0xFF
    dtd[4] = (((h_active >> 8) & 0x0F) << 4) | ((h_blank >> 8) & 0x0F)
    dtd[5] = v_active & 0xFF
    dtd[6] = v_blank & 0xFF
    dtd[7] = (((v_active >> 8) & 0x0F) << 4) | ((v_blank >> 8) & 0x0F)
    dtd[8] = h_sync_off & 0xFF
    dtd[9] = h_sync_pulse & 0xFF
    dtd[10] = ((v_sync_off & 0x0F) << 4) | (v_sync_pulse & 0x0F)
    dtd[11] = (
        (((h_sync_off >> 8) & 0x03) << 6)
        | (((h_sync_pulse >> 8) & 0x03) << 4)
        | (((v_sync_off >> 4) & 0x03) << 2)
        | ((v_sync_pulse >> 4) & 0x03)
    )
    dtd[12:18] = bytes([0x56, 0x50, 0x21, 0x00, 0x00, 0x1E])
    return bytes(dtd)


def build_internal_edid(preset_name: str) -> bytes:
    """Construct a valid 256-byte VESA + CEA-861 EDID matching the Internal EDID dropdown."""
    dtd_4k60 = _build_dtd(59400, 3840, 560, 2160, 90, 176, 88, 8, 10)
    dtd_3440x1440 = _build_dtd(31975, 3440, 160, 1440, 41, 48, 32, 3, 10)
    dtd_1440p120 = _build_dtd(49775, 2560, 160, 1440, 85, 48, 32, 3, 5)
    dtd_1080p120 = _build_dtd(29700, 1920, 280, 1080, 45, 88, 44, 4, 5)
    dtd_1080p60 = _build_dtd(14850, 1920, 280, 1080, 45, 88, 44, 4, 5)
    dtd_1280x800 = _build_dtd(8350, 1280, 400, 800, 31, 72, 128, 3, 6)
    dtd_720p60 = _build_dtd(7425, 1280, 370, 720, 30, 110, 40, 5, 5)

    presets = {
        "Default": (dtd_4k60, dtd_1440p120, [97, 96, 63, 16, 31, 4], True),
        "1080p": (dtd_1080p60, dtd_720p60, [16, 31, 4, 19, 3], False),
        "1080p120 for mobile": (dtd_1080p120, dtd_1080p60, [63, 16, 31, 4], False),
        "1080p for Steam Deck": (dtd_1080p60, dtd_1280x800, [16, 31, 4, 19], False),
        "1280x800 for Steam Deck": (dtd_1280x800, dtd_1080p60, [16, 4, 19], False),
        "1440p": (dtd_1440p120, dtd_1080p120, [63, 16, 31, 4], False),
        "3440x1440": (dtd_3440x1440, dtd_1440p120, [97, 16, 31, 4], False),
    }
    primary_dtd, secondary_dtd, vics, enable_hdr = presets.get(
        preset_name, presets["Default"]
    )

    b0 = bytearray(128)
    b0[0:8] = b"\x00\xff\xff\xff\xff\xff\xff\x00"
    b0[8:12] = b"\x15\x87\x82\x00"  # Manufacturer ELG, Product 0x0082
    b0[12:16] = b"\x01\x00\x00\x00"
    b0[16:25] = bytes([1, 32, 1, 4, 0xA5, 60, 34, 120, 0x06])
    b0[25:35] = bytes([0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54])
    b0[35:38] = b"\x21\x08\x00"
    b0[38:54] = b"\xd1\xc0\x81\xc0\x01\x01\x01\x01\x01\x01\x01\x01\x01\x01\x01\x01"
    b0[54:72] = primary_dtd
    b0[72:90] = secondary_dtd
    b0[90:108] = bytes([
        0x00, 0x00, 0x00, 0xFD, 0x00,
        48, 120, 30, 255, 60, 0x00, 0x0A, 0x20, 0x20, 0x20, 0x20, 0x20, 0x20,
    ])
    b0[108:126] = b"\x00\x00\x00\xfc\x00HD60 X\x0a\x20\x20\x20\x20\x20\x20"
    b0[126] = 1
    b0[127] = _edid_checksum(b0)

    b1 = bytearray(128)
    b1[0:4] = bytes([0x02, 0x03, 0x00, 0xF1])
    off = 4

    b1[off] = (0x02 << 5) | len(vics)
    off += 1
    for i, vic in enumerate(vics):
        b1[off] = (vic | 0x80) if i == 0 else vic
        off += 1

    # LPCM 2ch Audio + Speaker Allocation
    b1[off:off + 4] = bytes([(0x01 << 5) | 3, 0x09, 0x07, 0x07])
    off += 4
    b1[off:off + 4] = bytes([(0x04 << 5) | 3, 0x01, 0x00, 0x00])
    off += 4

    # HDMI 1.4 VSDB + HDMI 2.0 HF-VSDB
    vsdb = bytes([0x03, 0x0C, 0x00, 0x10, 0x00, 0xB8, 0x3C])
    b1[off] = (0x03 << 5) | len(vsdb)
    b1[off + 1:off + 1 + len(vsdb)] = vsdb
    off += 1 + len(vsdb)

    hf_vsdb = bytes([0xD8, 0x5D, 0xC4, 0x01, 0x78, 0x80, 0x03])
    b1[off] = (0x03 << 5) | len(hf_vsdb)
    b1[off + 1:off + 1 + len(hf_vsdb)] = hf_vsdb
    off += 1 + len(hf_vsdb)

    if enable_hdr:
        hdr_block = bytes([0x06, 0x05, 0x01, 0x00, 0x00, 0x00])
        b1[off] = (0x07 << 5) | len(hdr_block)
        b1[off + 1:off + 1 + len(hdr_block)] = hdr_block
        off += 1 + len(hdr_block)

    b1[2] = off
    if off + 18 <= 126:
        b1[off:off + 18] = dtd_1080p60
    b1[127] = _edid_checksum(b1)

    return bytes(b0 + b1)


def read_connected_display_edid() -> bytes | None:
    """Read a connected monitor's EDID from Linux DRM sysfs for Display EDID mode."""
    connectors = sorted(glob.glob("/sys/class/drm/card*-*"))
    ordered = sorted(connectors, key=lambda p: ("eDP" in os.path.basename(p), p))
    for conn in ordered:
        status_file = os.path.join(conn, "status")
        edid_file = os.path.join(conn, "edid")
        try:
            with open(status_file, "r", encoding="utf-8") as sf:
                if sf.read().strip().lower() != "connected":
                    continue
            with open(edid_file, "rb") as ef:
                data = ef.read()
            if len(data) >= 128:
                if len(data) == 128:
                    return data + (b"\x00" * 128)
                return data[:256]
        except OSError:
            continue
    return None


# ---------------------------------------------------------------------------
# Hardware & System Detection Helpers (Linux Cross-Distro)
# ---------------------------------------------------------------------------
def is_hd60x_connected() -> bool:
    for dev_dir in glob.glob("/sys/bus/usb/devices/*"):
        vid_path = os.path.join(dev_dir, "idVendor")
        pid_path = os.path.join(dev_dir, "idProduct")
        if os.path.isfile(vid_path) and os.path.isfile(pid_path):
            try:
                with open(vid_path, "r", encoding="utf-8") as vf:
                    vid = vf.read().strip().lower()
                with open(pid_path, "r", encoding="utf-8") as pf:
                    pid = pf.read().strip().lower()
                if vid == ELGATO_VID and pid == HD60X_PID:
                    return True
            except OSError:
                continue
    return False


def detect_hd60x_video_node() -> str | None:
    """Find the lowest-index V4L2 video capture node for the HD60 X."""
    nodes = sorted(
        glob.glob("/sys/class/video4linux/video*"),
        key=lambda p: int(re.sub(r"\D", "", os.path.basename(p)) or 0),
    )
    for node in nodes:
        name_file = os.path.join(node, "name")
        try:
            with open(name_file, "r", encoding="utf-8") as f:
                name = f.read().strip().lower()
            if "hd60 x" in name or "elgato" in name:
                return f"/dev/{os.path.basename(node)}"
        except OSError:
            continue
    return None


def detect_hd60x_hidraw_node() -> str | None:
    """Find the /dev/hidrawX control node for the Elgato HD60 X (0fd9:0082)."""
    nodes = sorted(
        glob.glob("/sys/class/hidraw/hidraw*"),
        key=lambda p: int(re.sub(r"\D", "", os.path.basename(p)) or 0),
    )
    for node in nodes:
        uevent = os.path.join(node, "device", "uevent")
        try:
            with open(uevent, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read().lower()
            if ELGATO_VID in txt and HD60X_PID in txt:
                return f"/dev/{os.path.basename(node)}"
        except OSError:
            continue
    return None


def detect_hd60x_audio_source() -> str | None:
    """Find the PipeWire/PulseAudio source name for the HD60 X."""
    try:
        out = subprocess.check_output(
            ["pactl", "list", "short", "sources"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                src = parts[1].strip()
                low = src.lower()
                if ("elgato" in low or "hd60_x" in low) and not low.endswith(".monitor"):
                    return src
    except Exception:
        pass
    return None


def get_free_space_gb(path: str) -> str:
    check = os.path.expanduser(path)
    while check and not os.path.exists(check):
        parent = os.path.dirname(check)
        if parent == check:
            break
        check = parent
    try:
        usage = shutil.disk_usage(check or os.path.expanduser("~"))
        return f"{usage.free / (1024**3):.1f} GB"
    except OSError:
        return "0.0 GB"


def detect_linux_gpus() -> list[str]:
    gpus: list[str] = []
    try:
        out = subprocess.check_output(
            ["lspci", "-mm"], text=True, stderr=subprocess.DEVNULL, timeout=2
        )
        for line in out.splitlines():
            if any(k in line for k in ("VGA compatible controller", "3D controller", "Display controller")):
                fields = re.findall(r'"([^"]*)"', line)
                if len(fields) >= 3:
                    vendor, device = fields[1], fields[2]
                    bracket = re.search(r"\[([^\]]+)\]", device)
                    clean_dev = bracket.group(1) if bracket else device
                    if "AMD" in vendor or "ATI" in vendor:
                        name = f"AMD {clean_dev}" if not clean_dev.startswith("AMD") else clean_dev
                    elif "NVIDIA" in vendor:
                        name = f"NVIDIA {clean_dev}" if not clean_dev.startswith("NVIDIA") else clean_dev
                    elif "Intel" in vendor:
                        name = f"Intel {clean_dev}" if not clean_dev.startswith("Intel") else clean_dev
                    else:
                        name = f"{vendor} {clean_dev}".strip()
                    if name not in gpus:
                        gpus.append(name)
    except Exception:
        pass

    options: list[str] = []
    if gpus:
        options.append(f"Automatic - {gpus[0]}")
        options.extend(gpus)
    options.append("Software (Built-in)")
    return options


def pick_best_gst_encoder(encoder_choice: str, bitrate_mbps: float, prefer_hdr: bool) -> tuple[str, str]:
    """Return (gstreamer_encoder_fragment, codec_label) matching installed system plugins."""
    kbps = max(2000, int(bitrate_mbps * 1000))
    use_hw = not encoder_choice.startswith("Software")

    if use_hw:
        hw_candidates = [
            ("vah265enc", f"vah265enc bitrate={kbps} ! h265parse", "HEVC VA-API") if prefer_hdr else None,
            ("vaav1enc", f"vaav1enc bitrate={kbps} ! av1parse", "AV1 VA-API"),
            ("vah264enc", f"vah264enc bitrate={kbps} ! h264parse", "H.264 VA-API"),
            ("vavp9enc", f"vavp9enc bitrate={kbps} ! vp9parse", "VP9 VA-API"),
            ("nvh265enc", f"nvh265enc bitrate={kbps} ! h265parse", "HEVC NVENC") if prefer_hdr else None,
            ("nvh264enc", f"nvh264enc bitrate={kbps} ! h264parse", "H.264 NVENC"),
        ]
        for item in hw_candidates:
            if item and Gst.ElementFactory.find(item[0]):
                return item[1], item[2]

    sw_candidates = [
        ("x264enc", f"x264enc bitrate={kbps} speed-preset=veryfast tune=zerolatency ! h264parse", "H.264 Software"),
        ("openh264enc", f"openh264enc bitrate={kbps * 1000} ! h264parse", "OpenH264"),
        ("vp9enc", f"vp9enc target-bitrate={kbps * 1000} deadline=1 cpu-used=6", "VP9 Software"),
        ("vp8enc", f"vp8enc target-bitrate={kbps * 1000} deadline=1 cpu-used=6", "VP8 Software"),
    ]
    for name, frag, label in sw_candidates:
        if Gst.ElementFactory.find(name):
            return frag, label
    return "jpegenc", "MJPEG"


def detect_linux_audio_inputs() -> tuple[list[str], dict[str, str]]:
    """Return (display_names, display_name -> pactl_source_name)."""
    devices: list[tuple[str, str]] = []
    default_source = ""

    try:
        default_source = subprocess.check_output(
            ["pactl", "get-default-source"], text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip()
        out = subprocess.check_output(
            ["pactl", "list", "sources"], text=True, stderr=subprocess.DEVNULL, timeout=2
        )
        cur_name = None
        cur_desc = None
        for line in out.splitlines():
            s = line.strip()
            if s.startswith("Name:"):
                cur_name = s.split("Name:", 1)[1].strip()
                cur_desc = None
            elif s.startswith("Description:"):
                cur_desc = s.split("Description:", 1)[1].strip()
                if cur_name and not cur_name.endswith(".monitor"):
                    devices.append((cur_name, cur_desc))
    except Exception:
        pass

    if not devices:
        return ["Default (System Microphone)"], {"Default (System Microphone)": ""}

    default_pair = next(((n, d) for n, d in devices if n == default_source), devices[0])
    default_label = f"Default ({default_pair[1]})"
    names = [default_label]
    mapping = {default_label: default_pair[0]}
    for src_name, desc in devices:
        if desc not in mapping:
            names.append(desc)
            mapping[desc] = src_name
    return names, mapping


def db_to_meter(db_val: float) -> float:
    if db_val is None or math.isnan(db_val) or db_val <= -60.0:
        return 0.0
    return max(0.0, min(1.0, (db_val + 60.0) / 60.0))


def open_url(url: str):
    try:
        Gio.AppInfo.launch_default_for_uri(url, None)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# HD60 X Hardware Controller (Real USB + V4L2 + PipeWire + /dev/hidraw*)
# ---------------------------------------------------------------------------
class HD60XController:
    """
    Controls Elgato HD60 X hardware settings over /dev/hidraw* using the
    256-byte HID report protocol captured via Wireshark:
      - Read Register:  06 06 07 55 01 <reg> <len>
      - Write Register: 06 06 06 55 02 <reg> <val>
        * HDR Tonemapping (reg 0x0a): 0x00 = Off, 0x01 = On
        * Audio Input (reg 0x0b): 0x00 = HDMI Audio, 0x02 = Analog Audio
      - Read EDID (8B): 06 06 07 a0 01 <offset> 08
      - Write EDID(8B): 06 0d 06 a0 09 <offset> <8 bytes>
    """

    REPORT_ID = 0x06
    REPORT_SIZE = 256
    UDEV_RULE_PATH = "/etc/udev/rules.d/70-elgato-hd60x.rules"
    UDEV_RULE_CONTENT = (
        'KERNEL=="hidraw*", ATTRS{idVendor}=="0fd9", ATTRS{idProduct}=="0082", '
        'MODE="0660", TAG+="uaccess"\n'
    )

    def __init__(self):
        self.is_connected = False
        self.video_node: str | None = None
        self.hidraw_node: str | None = None
        self.audio_source: str | None = None
        self.device_name = "Game Capture HD60 X"
        self.firmware_version = "—"
        self.video_signal = "No Signal"
        self.video_hdr = False
        self.last_error: str | None = None
        self._io_lock = threading.Lock()
        self.refresh_connection()

    def refresh_connection(self) -> bool:
        self.is_connected = is_hd60x_connected()
        if self.is_connected:
            self.video_node = detect_hd60x_video_node()
            self.hidraw_node = detect_hd60x_hidraw_node()
            self.audio_source = detect_hd60x_audio_source()
            hid_txt = self.hidraw_node or "no hidraw"
            self.firmware_version = (
                f"USB 3.0 ({ELGATO_VID}:{HD60X_PID}) • {self.video_node or 'probing'} • {hid_txt}"
            )
        else:
            self.video_node = None
            self.hidraw_node = None
            self.audio_source = None
            self.firmware_version = "—"
            self.video_signal = "No Signal"
            self.video_hdr = False
        return self.is_connected

    def needs_hid_permission(self) -> bool:
        """Return True if HD60 X hidraw node exists but current user lacks R/W permission."""
        if not self.hidraw_node:
            self.hidraw_node = detect_hd60x_hidraw_node()
        if not self.hidraw_node or not os.path.exists(self.hidraw_node):
            return False
        return not os.access(self.hidraw_node, os.R_OK | os.W_OK)

    def install_udev_rule_async(self, on_done):
        """Install 70-elgato-hd60x.rules via pkexec and reload udev in a background thread."""

        def worker():
            cmd = [
                "pkexec",
                "sh",
                "-c",
                (
                    f'printf %s "$1" > "{self.UDEV_RULE_PATH}" && '
                    "udevadm control --reload-rules && "
                    "udevadm trigger --action=add --subsystem-match=hidraw"
                ),
                "sh",
                self.UDEV_RULE_CONTENT,
            ]
            try:
                res = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=60
                )
                if res.returncode != 0:
                    err = (res.stderr or "Authorization cancelled").strip()
                    GLib.idle_add(on_done, False, False, err)
                    return

                time.sleep(0.25)
                self.refresh_connection()
                ready_now = not self.needs_hid_permission()
                GLib.idle_add(on_done, True, ready_now, "")
            except Exception as exc:
                GLib.idle_add(on_done, False, False, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    @classmethod
    def _pack_report(cls, payload: bytes) -> bytes:
        buf = bytearray(cls.REPORT_SIZE)
        buf[0] = cls.REPORT_ID
        buf[1] = len(payload) + 1
        buf[2:2 + len(payload)] = payload
        return bytes(buf)

    def _hid_transact(self, payload: bytes, expect_reply: bool = True, timeout_s: float = 0.25) -> bytes | None:
        if not self.hidraw_node:
            self.hidraw_node = detect_hd60x_hidraw_node()
        if not self.hidraw_node:
            self.last_error = "HD60 X HID node (/dev/hidraw*) not found"
            return None

        packet = self._pack_report(payload)
        with self._io_lock:
            fd = None
            try:
                fd = os.open(self.hidraw_node, os.O_RDWR | os.O_NONBLOCK)
                while True:
                    try:
                        os.read(fd, self.REPORT_SIZE)
                    except BlockingIOError:
                        break

                os.write(fd, packet)
                if not expect_reply:
                    return b""

                deadline = time.monotonic() + timeout_s
                while time.monotonic() < deadline:
                    try:
                        resp = os.read(fd, self.REPORT_SIZE)
                        if resp and len(resp) >= 8 and resp[0] == self.REPORT_ID:
                            return resp
                    except BlockingIOError:
                        time.sleep(0.002)
                self.last_error = "Timed out waiting for HD60 X HID reply"
                return None
            except PermissionError:
                self.last_error = f"Permission denied on {self.hidraw_node}"
                return None
            except OSError as exc:
                self.last_error = f"HID I/O error: {exc}"
                return None
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    def get_audio_input(self) -> str | None:
        """Query register 0x0b (0x00 = HDMI Audio, 0x02 = Analog Audio)."""
        resp = self._hid_transact(bytes([0x07, 0x55, 0x01, 0x0B, 0x01]))
        if resp and len(resp) >= 8:
            return "Analog Audio" if resp[7] == 0x02 else "HDMI Audio"
        return None

    def set_audio_input(self, audio_label: str) -> bool:
        """Write register 0x0b (0x00 = HDMI Audio, 0x02 = Analog Audio)."""
        val = 0x02 if audio_label == "Analog Audio" else 0x00
        res = self._hid_transact(bytes([0x06, 0x55, 0x02, 0x0B, val]), expect_reply=False)
        return res is not None

    def get_hdr_tonemapping(self) -> bool | None:
        """Query register 0x0a (0x00 = Disabled, 0x01 = Enabled)."""
        resp = self._hid_transact(bytes([0x07, 0x55, 0x01, 0x0A, 0x01]))
        if resp and len(resp) >= 8:
            return resp[7] == 0x01
        return None

    def set_hdr_tonemapping(self, enabled: bool) -> bool:
        """Write register 0x0a (0x00 = Disabled, 0x01 = Enabled)."""
        val = 0x01 if enabled else 0x00
        res = self._hid_transact(bytes([0x06, 0x55, 0x02, 0x0A, val]), expect_reply=False)
        return res is not None

    def read_edid(self) -> bytes | None:
        """Read all 256 bytes of the HD60 X EDID EEPROM in 8-byte chunks."""
        edid = bytearray(256)
        for offset in range(0, 256, 8):
            resp = self._hid_transact(bytes([0x07, 0xA0, 0x01, offset, 0x08]))
            if not resp or len(resp) < 15:
                return None
            edid[offset:offset + 8] = resp[7:15]
            time.sleep(0.004)
        return bytes(edid)

    def ensure_factory_edid_backup(self):
        """Save the card's initial 256-byte EDID once before making any modifications."""
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            if os.path.isfile(FACTORY_EDID_BACKUP) and os.path.getsize(FACTORY_EDID_BACKUP) == 256:
                return
            current = self.read_edid()
            if current and len(current) == 256:
                with open(FACTORY_EDID_BACKUP, "wb") as f:
                    f.write(current)
        except OSError:
            pass

    def flash_edid(self, target_edid: bytes) -> tuple[bool, int]:
        """Compare 256-byte target EDID to EEPROM and write only changed 8-byte blocks."""
        if len(target_edid) == 128:
            target_edid = target_edid + (b"\x00" * 128)
        if len(target_edid) != 256:
            self.last_error = "EDID must be 128 or 256 bytes"
            return False, 0

        current = self.read_edid()
        if not current:
            return False, 0

        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            if not os.path.isfile(FACTORY_EDID_BACKUP):
                with open(FACTORY_EDID_BACKUP, "wb") as f:
                    f.write(current)
        except OSError:
            pass

        changed_offsets = [
            off for off in range(0, 256, 8)
            if current[off:off + 8] != target_edid[off:off + 8]
        ]
        for off in changed_offsets:
            chunk = target_edid[off:off + 8]
            payload = bytes([0x06, 0xA0, 0x09, off]) + chunk
            if self._hid_transact(payload, expect_reply=False) is None:
                return False, 0
            time.sleep(0.012)  # Matches 4K Capture Utility ~11-12 ms EEPROM pacing

        return True, len(changed_offsets)

    def apply_device_settings_async(self, cfg: dict, on_done=None):
        """Apply Audio Input, HDR Tonemapping, and EDID hardware settings in a background thread."""
        if not self.is_connected:
            return

        def worker():
            audio_ok = self.set_audio_input(cfg["audio_input"])
            if not audio_ok:
                if on_done:
                    GLib.idle_add(on_done, False, self.last_error or "Failed to set Audio Input")
                return

            hdr_tm_ok = self.set_hdr_tonemapping(cfg.get("hdr_tonemapping", True))
            if not hdr_tm_ok:
                if on_done:
                    GLib.idle_add(on_done, False, self.last_error or "Failed to set HDR Tonemapping")
                return

            mode = cfg["edid_mode"]
            internal_preset = cfg["edid_internal"]
            target_edid: bytes | None = None

            if mode == "Display":
                target_edid = read_connected_display_edid()
                if not target_edid and os.path.isfile(FACTORY_EDID_BACKUP):
                    with open(FACTORY_EDID_BACKUP, "rb") as f:
                        target_edid = f.read()
            elif mode == "Merged":
                if os.path.isfile(FACTORY_EDID_BACKUP):
                    with open(FACTORY_EDID_BACKUP, "rb") as f:
                        target_edid = f.read()
                else:
                    target_edid = build_internal_edid("Default")
            else:  # "Internal"
                if internal_preset == "Custom":
                    custom_path = cfg.get("custom_edid_path", "")
                    if custom_path and os.path.isfile(custom_path):
                        with open(custom_path, "rb") as f:
                            target_edid = f.read()
                    else:
                        if on_done:
                            GLib.idle_add(on_done, True, f"Audio: {cfg['audio_input']} (select a Custom EDID file to flash)")
                        return
                else:
                    target_edid = build_internal_edid(internal_preset)

            if target_edid:
                ok, blocks = self.flash_edid(target_edid)
                if not ok:
                    if on_done:
                        GLib.idle_add(on_done, False, self.last_error or "Failed writing EDID EEPROM")
                    return
                msg = f"HD60 X updated ({cfg['audio_input']}, {blocks} EDID block(s) written)"
            else:
                msg = f"HD60 X updated ({cfg['audio_input']})"

            if on_done:
                GLib.idle_add(on_done, True, msg)

        threading.Thread(target=worker, daemon=True).start()


# ---------------------------------------------------------------------------
# Live GStreamer Media Engine (Preview, Stereo VU Meter, Hardware Recording)
# ---------------------------------------------------------------------------
class CaptureMediaEngine:
    def __init__(self, on_stereo_level, on_status_change):
        self.on_stereo_level = on_stereo_level
        self.on_status_change = on_status_change
        self.video_pipeline: Gst.Pipeline | None = None
        self.audio_pipeline: Gst.Pipeline | None = None
        self.vrange_element = None
        self.vbal_element = None
        self.avol_element = None
        self.is_recording = False
        self.current_record_path: str | None = None
        self._muted = False

    def start_preview(self, video_node: str, audio_source: str | None, config: dict) -> Gdk.Paintable | None:
        self.stop_video()
        paintable = self._build_video_pipeline(video_node, config, record_path=None, audio_source=None)
        if audio_source and self.audio_pipeline is None:
            self._start_audio_preview(audio_source)
        return paintable

    def start_recording(self, video_node: str, audio_source: str | None, config: dict, output_path: str) -> tuple[Gdk.Paintable | None, str]:
        self.stop_video()
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        _, codec_label = pick_best_gst_encoder(
            config["video_encoder"], config["bitrate_mbps"], config["hdr_recording"]
        )
        paintable = self._build_video_pipeline(
            video_node, config, record_path=output_path, audio_source=audio_source
        )
        self.is_recording = paintable is not None
        self.current_record_path = output_path if self.is_recording else None
        return paintable, codec_label

    def stop_recording(self, video_node: str | None, audio_source: str | None, config: dict) -> Gdk.Paintable | None:
        if self.video_pipeline and self.is_recording:
            self.video_pipeline.send_event(Gst.Event.new_eos())
            bus = self.video_pipeline.get_bus()
            if bus:
                bus.timed_pop_filtered(2 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        self.is_recording = False
        self.stop_video()
        if video_node:
            return self.start_preview(video_node, audio_source, config)
        return None

    def _build_video_pipeline(self, video_node: str, config: dict, record_path: str | None, audio_source: str | None):
        w, h, fps = FORMAT_CAPS_MAP.get(config["rec_format"], (1920, 1080, 60))
        caps = f"video/x-raw,format=NV12,width={w},height={h},framerate={fps}/1"

        if record_path:
            enc_frag, _ = pick_best_gst_encoder(
                config["video_encoder"], config["bitrate_mbps"], config["hdr_recording"]
            )
            escaped_path = record_path.replace('"', '\\"')
            audio_branch = ""
            if audio_source:
                audio_branch = (
                    f' pulsesrc device="{audio_source}" ! audio/x-raw,channels=2,rate=48000 '
                    f"! queue ! audioconvert ! audioresample ! opusenc bitrate=192000 ! mux."
                )
            desc = (
                f'v4l2src device="{video_node}" io-mode=2 ! {caps} '
                f"! videobalance name=vrange ! videobalance name=vbal ! tee name=vt "
                f"vt. ! queue leaky=downstream max-size-buffers=2 ! videoconvert ! gtk4paintablesink name=vsink sync=false "
                f"vt. ! queue ! videoconvert ! {enc_frag} ! mux. "
                f'matroskamux name=mux ! filesink location="{escaped_path}"'
                f"{audio_branch}"
            )
        else:
            desc = (
                f'v4l2src device="{video_node}" io-mode=2 ! {caps} '
                f"! videobalance name=vrange ! videobalance name=vbal ! videoconvert ! gtk4paintablesink name=vsink sync=false"
            )

        try:
            pipeline = Gst.parse_launch(desc)
        except Exception as exc:
            print(f"[GStreamer Video Error] {exc}")
            return None

        self.video_pipeline = pipeline
        self.vrange_element = pipeline.get_by_name("vrange")
        self.vbal_element = pipeline.get_by_name("vbal")
        self.apply_color_range(config["hdmi_color_range"])
        self.apply_picture_settings(config)

        vsink = pipeline.get_by_name("vsink")
        paintable = vsink.props.paintable if vsink else None

        bus = pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_video_bus_msg)

        pipeline.set_state(Gst.State.PLAYING)
        self.on_status_change(f"{w}x{h} @ {fps}fps")
        return paintable

    def _start_audio_preview(self, audio_source: str):
        self.stop_audio()
        desc = (
            f'pulsesrc device="{audio_source}" ! audio/x-raw,channels=2,rate=48000 '
            f"! level name=alevel interval=50000000 post-messages=true "
            f"! volume name=avol ! autoaudiosink sync=false"
        )
        try:
            pipeline = Gst.parse_launch(desc)
        except Exception as exc:
            print(f"[GStreamer Audio Error] {exc}")
            return

        self.audio_pipeline = pipeline
        self.avol_element = pipeline.get_by_name("avol")
        if self.avol_element:
            self.avol_element.set_property("mute", self._muted)

        bus = pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_audio_bus_msg)
        pipeline.set_state(Gst.State.PLAYING)

    def _on_video_bus_msg(self, _bus, msg):
        if msg.type == Gst.MessageType.ERROR:
            err, _dbg = msg.parse_error()
            print(f"[Video Pipeline Error] {err.message}")
            GLib.idle_add(self.on_status_change, "Signal Interrupted")

    def _on_audio_bus_msg(self, _bus, msg):
        if msg.type == Gst.MessageType.ELEMENT:
            st = msg.get_structure()
            if st and st.get_name() == "level":
                rms = st.get_value("rms")
                if rms:
                    l_db = rms[0]
                    r_db = rms[1] if len(rms) > 1 else rms[0]
                    GLib.idle_add(self.on_stereo_level, db_to_meter(l_db), db_to_meter(r_db))

    def apply_color_range(self, mode: str):
        if not self.vrange_element:
            return
        if mode == "Expand":
            self.vrange_element.set_property("contrast", 255.0 / 219.0)
            self.vrange_element.set_property("brightness", 0.00913)
        elif mode == "Shrink":
            self.vrange_element.set_property("contrast", 219.0 / 255.0)
            self.vrange_element.set_property("brightness", -0.00784)
        else:
            self.vrange_element.set_property("contrast", 1.0)
            self.vrange_element.set_property("brightness", 0.0)

    def apply_picture_settings(self, config: dict):
        if not self.vbal_element:
            return
        self.vbal_element.set_property("brightness", max(-1.0, min(1.0, config["brightness"] / 100.0)))
        self.vbal_element.set_property("contrast", max(0.0, min(2.0, 1.0 + config["contrast"] / 100.0)))
        self.vbal_element.set_property("saturation", max(0.0, min(2.0, 1.0 + config["saturation"] / 100.0)))
        self.vbal_element.set_property("hue", max(-1.0, min(1.0, config["hue"] / 180.0)))

    def set_muted(self, muted: bool):
        self._muted = muted
        if self.avol_element:
            self.avol_element.set_property("mute", muted)

    def stop_video(self):
        if self.video_pipeline:
            self.video_pipeline.set_state(Gst.State.NULL)
            self.video_pipeline = None
            self.vrange_element = None
            self.vbal_element = None

    def stop_audio(self):
        if self.audio_pipeline:
            self.audio_pipeline.set_state(Gst.State.NULL)
            self.audio_pipeline = None
            self.avol_element = None
            GLib.idle_add(self.on_stereo_level, 0.0, 0.0)

    def stop_all(self):
        self.is_recording = False
        self.stop_video()
        self.stop_audio()


# ---------------------------------------------------------------------------
# Custom Crisp Cairo Icons for Picture & Mic Sliders
# ---------------------------------------------------------------------------
def make_slider_icon(kind: str, high: bool) -> Gtk.DrawingArea:
    area = Gtk.DrawingArea()
    area.set_content_width(20)
    area.set_content_height(20)
    area.set_valign(Gtk.Align.CENTER)

    def draw(_area, cr, w, h):
        cx, cy = w / 2, h / 2
        if kind == "brightness":
            cr.set_source_rgba(0.85, 0.87, 0.90, 0.95 if high else 0.65)
            cr.set_line_width(1.3)
            r = 4.2
            cr.arc(cx, cy, r, 0, math.tau)
            if high:
                cr.fill()
            else:
                cr.stroke()
            for i in range(8):
                ang = i * math.tau / 8
                cr.move_to(cx + math.cos(ang) * 6.2, cy + math.sin(ang) * 6.2)
                cr.line_to(cx + math.cos(ang) * 8.6, cy + math.sin(ang) * 8.6)
            cr.stroke()
        elif kind == "contrast":
            r = 7.0
            cr.set_source_rgba(0.85, 0.87, 0.90, 0.9)
            cr.set_line_width(1.3)
            cr.arc(cx, cy, r, 0, math.tau)
            cr.stroke()
            cr.set_source_rgba(0.95, 0.96, 0.98, 0.95) if high else cr.set_source_rgba(0.55, 0.58, 0.62, 0.85)
            cr.arc(cx, cy, r - 0.8, math.pi / 2, 3 * math.pi / 2)
            cr.fill()
        elif kind == "saturation":
            r = 7.0
            cr.set_source_rgba(0.85, 0.87, 0.90, 0.9)
            cr.set_line_width(1.3)
            cr.arc(cx, cy, r, 0, math.tau)
            cr.stroke()
            cr.set_source_rgba(0.95, 0.25, 0.30, 0.95) if high else cr.set_source_rgba(0.58, 0.32, 0.24, 0.9)
            cr.arc(cx, cy, r - 0.8, -math.pi / 2, math.pi / 2)
            cr.fill()
        elif kind == "hue":
            alpha = 0.95 if high else 0.72
            r = 4.2
            pts = [
                (cx, cy - 3.2, (0.95, 0.22, 0.25) if high else (0.72, 0.30, 0.30)),
                (cx - 3.2, cy + 2.4, (0.28, 0.38, 0.95) if high else (0.35, 0.38, 0.75)),
                (cx + 3.2, cy + 2.4, (0.32, 0.88, 0.28) if high else (0.38, 0.72, 0.32)),
            ]
            for px, py, (rr, gg, bb) in pts:
                cr.set_source_rgba(rr, gg, bb, alpha)
                cr.arc(px, py, r, 0, math.tau)
                cr.fill()
        elif kind == "gain":
            cr.set_source_rgba(0.85, 0.87, 0.90, 0.85)
            cr.set_line_width(1.2)
            cr.move_to(2, h - 5)
            cr.line_to(w - 2, h - 5)
            cr.line_to(w - 2, 5)
            cr.close_path()
            if high:
                cr.fill()
            else:
                cr.stroke()

    area.set_draw_func(draw)
    return area


# ---------------------------------------------------------------------------
# Preferences Modal Window (General | Device | Picture | Recording | Mic | About)
# ---------------------------------------------------------------------------
class PreferencesWindow(Adw.Window):
    def __init__(self, parent_win):
        super().__init__(
            transient_for=parent_win,
            modal=True,
            title="Preferences",
            default_width=690,
            default_height=520,
            resizable=False,
        )
        self.parent_win = parent_win
        self.working = dict(parent_win.config)
        self.gpus = detect_linux_gpus()
        self.mics, self.mic_source_map = detect_linux_audio_inputs()
        self.mic_level = 0.0
        self.mic_pipeline: Gst.Pipeline | None = None
        self._dirty = False
        self.apply_btn = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_content(root)

        hb = Adw.HeaderBar()
        hb.set_show_end_title_buttons(True)
        hb.set_title_widget(Gtk.Label(label="Preferences"))
        root.append(hb)

        tab_bar = Gtk.Box(spacing=2)
        tab_bar.add_css_class("prefs-tab-bar")
        root.append(tab_bar)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120)
        self.stack.set_vexpand(True)
        root.append(self.stack)

        footer = Gtk.CenterBox()
        footer.add_css_class("prefs-footer")

        reset_btn = Gtk.Button(label="Reset Defaults")
        reset_btn.connect("clicked", self._on_reset_defaults)
        footer.set_start_widget(reset_btn)

        right_btns = Gtk.Box(spacing=8)
        ok_btn = Gtk.Button(label="OK")
        ok_btn.set_size_request(82, -1)
        ok_btn.connect("clicked", self._on_ok)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.set_size_request(82, -1)
        cancel_btn.connect("clicked", lambda *_: self.close())

        self.apply_btn = Gtk.Button(label="Apply")
        self.apply_btn.set_size_request(82, -1)
        self.apply_btn.set_sensitive(False)
        self.apply_btn.connect("clicked", self._on_apply)

        right_btns.append(ok_btn)
        right_btns.append(cancel_btn)
        right_btns.append(self.apply_btn)
        footer.set_end_widget(right_btns)

        self.tab_buttons: dict[str, Gtk.Button] = {}
        tabs = [
            ("general", "General", self._build_general_tab()),
            ("device", "Device", self._build_device_tab()),
            ("picture", "Picture", self._build_picture_tab()),
            ("recording", "Recording", self._build_recording_tab()),
            ("mic", "Mic", self._build_mic_tab()),
            ("about", "About", self._build_about_tab()),
        ]
        for key, label, widget in tabs:
            self.stack.add_named(widget, key)
            btn = Gtk.Button(label=label)
            btn.add_css_class("prefs-tab-btn")
            btn.connect("clicked", self._on_select_tab, key)
            tab_bar.append(btn)
            self.tab_buttons[key] = btn

        self._on_select_tab(None, "general")
        root.append(footer)
        self.connect("close-request", self._on_close)

    def _on_close(self, *_args):
        self._stop_mic_meter()
        return False

    def _start_mic_meter(self):
        self._stop_mic_meter()
        sel_label = self.mics[self.mic_dd.get_selected()]
        src = self.mic_source_map.get(sel_label, "")
        dev_prop = f'device="{src}"' if src else ""
        sink = "autoaudiosink sync=false" if self.monitor_cb.get_active() else "fakesink"
        desc = (
            f"pulsesrc {dev_prop} ! audioconvert ! volume name=mvol "
            f"! level interval=50000000 post-messages=true ! {sink}"
        )
        try:
            pipe = Gst.parse_launch(desc)
            mvol = pipe.get_by_name("mvol")
            if mvol:
                mvol.set_property("volume", self.gain_scale.get_value() / 100.0)
            bus = pipe.get_bus()
            bus.add_signal_watch()
            bus.connect("message", self._on_mic_bus_msg)
            pipe.set_state(Gst.State.PLAYING)
            self.mic_pipeline = pipe
        except Exception:
            self.mic_pipeline = None

    def _stop_mic_meter(self):
        if self.mic_pipeline:
            self.mic_pipeline.set_state(Gst.State.NULL)
            self.mic_pipeline = None
        self.mic_level = 0.0
        if hasattr(self, "mic_vu_area"):
            self.mic_vu_area.queue_draw()

    def _on_mic_bus_msg(self, _bus, msg):
        if msg.type == Gst.MessageType.ELEMENT:
            st = msg.get_structure()
            if st and st.get_name() == "level":
                rms = st.get_value("rms")
                if rms:
                    lvl = db_to_meter(max(rms))
                    GLib.idle_add(self._set_mic_level, lvl)

    def _set_mic_level(self, lvl: float):
        self.mic_level = lvl
        if hasattr(self, "mic_vu_area"):
            self.mic_vu_area.queue_draw()

    def _mark_dirty(self, *_args):
        self._dirty = True
        if self.apply_btn is not None:
            self.apply_btn.set_sensitive(True)

    def _on_select_tab(self, _btn, key: str):
        self.stack.set_visible_child_name(key)
        for k, b in self.tab_buttons.items():
            if k == key:
                b.add_css_class("active-pref-tab")
            else:
                b.remove_css_class("active-pref-tab")
        if key == "mic":
            self._start_mic_meter()
        else:
            self._stop_mic_meter()

    def _info_btn(self, url: str) -> Gtk.Button:
        b = Gtk.Button(label="i")
        b.add_css_class("info-circle-btn")
        b.set_size_request(20, 20)
        b.set_valign(Gtk.Align.CENTER)
        b.set_halign(Gtk.Align.CENTER)
        b.set_tooltip_text(url)
        b.connect("clicked", lambda *_: open_url(url))
        return b

    def _form_grid(self) -> Gtk.Grid:
        grid = Gtk.Grid(column_spacing=14, row_spacing=12)
        grid.set_margin_top(26)
        grid.set_margin_bottom(18)
        grid.set_margin_start(36)
        grid.set_margin_end(36)
        return grid

    def _right_label(self, text: str) -> Gtk.Label:
        lbl = Gtk.Label(label=text, xalign=1.0)
        lbl.add_css_class("pref-label")
        lbl.set_size_request(145, -1)
        return lbl

    # --- TAB 1: General ---
    def _build_general_tab(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        grid = self._form_grid()

        sl_box = Gtk.Box(spacing=8)
        self.sl_check = Gtk.CheckButton(label="Enable Stream Link (Beta)")
        self.sl_check.set_active(self.working["stream_link"])
        sl_box.append(self.sl_check)
        sl_box.append(self._info_btn(STREAM_LINK_URL))
        grid.attach(sl_box, 1, 0, 2, 1)

        self.sl_fmt_label = self._right_label("Format:")
        self.sl_fmt_dd = Gtk.DropDown.new_from_strings(FORMAT_OPTIONS)
        self.sl_fmt_dd.set_selected(FORMAT_OPTIONS.index(self.working["stream_link_format"]))
        self.sl_fmt_dd.set_size_request(135, -1)
        self.sl_fmt_dd.set_halign(Gtk.Align.START)
        self.sl_fmt_dd.set_sensitive(self.working["stream_link"])
        self.sl_fmt_label.set_sensitive(self.working["stream_link"])

        def on_sl_toggled(cb):
            active = cb.get_active()
            self.sl_fmt_dd.set_sensitive(active)
            self.sl_fmt_label.set_sensitive(active)
            self._mark_dirty()

        self.sl_check.connect("toggled", on_sl_toggled)
        self.sl_fmt_dd.connect("notify::selected", self._mark_dirty)

        grid.attach(self.sl_fmt_label, 0, 1, 1, 1)
        grid.attach(self.sl_fmt_dd, 1, 1, 1, 1)
        outer.append(grid)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep.set_margin_start(28)
        sep.set_margin_end(28)
        sep.set_margin_top(6)
        sep.set_margin_bottom(6)
        outer.append(sep)

        grid2 = self._form_grid()
        grid2.set_margin_top(14)

        ver_box = Gtk.Box(spacing=14)
        ver_lbl = Gtk.Label(label=f"{APP_VERSION} (Linux)")
        ver_lbl.add_css_class("pref-dim")
        upd_btn = Gtk.Button(label="Check for Updates...")
        upd_btn.connect(
            "clicked",
            lambda *_: self.parent_win.show_toast(
                f"You are running the latest {APP_NAME} ({APP_VERSION})"
            ),
        )
        ver_box.append(ver_lbl)
        ver_box.append(upd_btn)

        grid2.attach(self._right_label("Software Version:"), 0, 0, 1, 1)
        grid2.attach(ver_box, 1, 0, 2, 1)

        self.auto_upd_check = Gtk.CheckButton(label="Automatically Check for Updates")
        self.auto_upd_check.set_active(self.working["auto_update"])
        self.auto_upd_check.connect("toggled", self._mark_dirty)
        grid2.attach(self.auto_upd_check, 1, 1, 2, 1)
        outer.append(grid2)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        outer.append(spacer)

        bottom = Gtk.Box(spacing=12)
        bottom.set_margin_start(110)
        bottom.set_margin_end(36)
        bottom.set_margin_bottom(22)

        copy_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        copy_box.set_hexpand(True)
        l1 = Gtk.Label(
            label=f"{APP_NAME} {APP_VERSION} — Native Linux Capture Utility",
            xalign=0.0,
        )
        l1.add_css_class("pref-dim")
        l2 = Gtk.Label(
            label=f"{APP_NAME} is powered by GStreamer & FFmpeg (LGPL v2.1).",
            xalign=0.0,
        )
        l2.add_css_class("pref-dim")
        copy_box.append(l1)
        copy_box.append(l2)

        more_btn = Gtk.Button(label="More...")
        more_btn.set_valign(Gtk.Align.CENTER)
        more_btn.connect("clicked", lambda *_: self._on_select_tab(None, "about"))
        bottom.append(copy_box)
        bottom.append(more_btn)
        outer.append(bottom)

        return outer

    # --- TAB 2: Device ---
    def _build_device_tab(self):
        grid = self._form_grid()
        ctrl = self.parent_win.controller
        ctrl.refresh_connection()

        dev_label = ctrl.device_name if ctrl.is_connected else "No Capture Device Detected"
        self.dev_dd = Gtk.DropDown.new_from_strings([dev_label])
        self.dev_dd.set_size_request(330, -1)
        grid.attach(self._right_label("Capture Device:"), 0, 0, 1, 1)
        grid.attach(self.dev_dd, 1, 0, 2, 1)

        fw_lbl = Gtk.Label(label=ctrl.firmware_version, xalign=0.0)
        fw_lbl.add_css_class("pref-dim")
        grid.attach(self._right_label("Device Info:"), 0, 1, 1, 1)
        grid.attach(fw_lbl, 1, 1, 2, 1)

        sig_box = Gtk.Box(spacing=8)
        sig_lbl = Gtk.Label(label=ctrl.video_signal, xalign=0.0)
        sig_lbl.add_css_class("pref-dim")
        sig_box.append(sig_lbl)
        if ctrl.is_connected and ctrl.video_hdr:
            hdr = Gtk.Label(label="HDR")
            hdr.add_css_class("hdr-badge")
            sig_box.append(hdr)
        grid.attach(self._right_label("Video Input:"), 0, 2, 1, 1)
        grid.attach(sig_box, 1, 2, 2, 1)

        self.dev_audio_dd = Gtk.DropDown.new_from_strings(AUDIO_INPUT_OPTIONS)
        self.dev_audio_dd.set_selected(AUDIO_INPUT_OPTIONS.index(self.working["audio_input"]))
        self.dev_audio_dd.connect("notify::selected", self._mark_dirty)
        grid.attach(self._right_label("Audio Input:"), 0, 3, 1, 1)
        grid.attach(self.dev_audio_dd, 1, 3, 2, 1)

        self.color_range_dd = Gtk.DropDown.new_from_strings(COLOR_RANGE_OPTIONS)
        self.color_range_dd.set_selected(
            COLOR_RANGE_OPTIONS.index(self.working["hdmi_color_range"])
        )
        self.color_range_dd.connect("notify::selected", self._mark_dirty)
        grid.attach(self._right_label("HDMI Color Range:"), 0, 4, 1, 1)
        grid.attach(self.color_range_dd, 1, 4, 2, 1)

        self.edid_mode_dd = Gtk.DropDown.new_from_strings(EDID_MODE_OPTIONS)
        self.edid_mode_dd.set_selected(EDID_MODE_OPTIONS.index(self.working["edid_mode"]))
        grid.attach(self._right_label("Input EDID Mode:"), 0, 5, 1, 1)
        grid.attach(self.edid_mode_dd, 1, 5, 2, 1)

        edid_int_box = Gtk.Box(spacing=8)
        self.edid_int_dd = Gtk.DropDown.new_from_strings(EDID_INTERNAL_OPTIONS)
        self.edid_int_dd.set_selected(
            EDID_INTERNAL_OPTIONS.index(self.working["edid_internal"])
        )
        self.edid_int_dd.set_hexpand(True)
        edid_int_box.append(self.edid_int_dd)

        self.custom_edid_btn = Gtk.Button(label="Browse...")
        self.custom_edid_btn.set_tooltip_text("Select 128-byte or 256-byte EDID .bin file")
        self.custom_edid_btn.connect("clicked", self._pick_custom_edid)
        edid_int_box.append(self.custom_edid_btn)

        def sync_edid_sensitivity(*_args, mark=True):
            is_internal = EDID_MODE_OPTIONS[self.edid_mode_dd.get_selected()] == "Internal"
            is_custom = EDID_INTERNAL_OPTIONS[self.edid_int_dd.get_selected()] == "Custom"
            self.edid_int_dd.set_sensitive(is_internal)
            self.custom_edid_btn.set_sensitive(is_internal and is_custom)
            if mark:
                self._mark_dirty()

        sync_edid_sensitivity(mark=False)
        self.edid_mode_dd.connect("notify::selected", sync_edid_sensitivity)
        self.edid_int_dd.connect("notify::selected", sync_edid_sensitivity)

        grid.attach(self._right_label("EDID (Internal):"), 0, 6, 1, 1)
        grid.attach(edid_int_box, 1, 6, 2, 1)

        self.hdr_tm_cb = Gtk.CheckButton(label="Use HDR Tonemapping on Device")
        self.hdr_tm_cb.set_active(self.working.get("hdr_tonemapping", True))
        self.hdr_tm_cb.set_tooltip_text(
            "Enable onboard hardware HDR-to-SDR tonemapping on the HD60 X (Register 0x0a)"
        )
        self.hdr_tm_cb.connect("toggled", self._mark_dirty)
        grid.attach(self.hdr_tm_cb, 1, 7, 2, 1)

        return grid

    def _pick_custom_edid(self, _btn):
        dlg = Gtk.FileDialog(title="Select 128-byte or 256-byte EDID File")

        def on_done(d, res):
            try:
                f = d.open_finish(res)
                if f:
                    p = f.get_path()
                    if os.path.getsize(p) in (128, 256):
                        self.working["custom_edid_path"] = p
                        self._mark_dirty()
                        self.parent_win.show_toast(f"Selected EDID: {os.path.basename(p)}")
                    else:
                        self.parent_win.show_toast("EDID file must be 128 or 256 bytes")
            except GLib.Error:
                pass

        dlg.open(self, None, on_done)

    # --- TAB 3: Picture ---
    def _build_picture_tab(self):
        grid = self._form_grid()
        grid.set_row_spacing(18)
        self.pic_sliders = {}

        specs = [
            ("brightness", "Brightness:", -100, 100, ""),
            ("contrast", "Contrast:", -100, 100, ""),
            ("saturation", "Saturation:", -100, 100, ""),
            ("hue", "Hue:", -180, 180, "°"),
        ]
        for row, (key, title, lo, hi, suffix) in enumerate(specs):
            grid.attach(self._right_label(title), 0, row, 1, 1)

            box = Gtk.Box(spacing=10)
            box.set_hexpand(True)
            box.append(make_slider_icon(key, high=False))

            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
            scale.set_value(self.working[key])
            scale.set_draw_value(False)
            scale.set_hexpand(True)
            scale.set_size_request(330, -1)

            val_lbl = Gtk.Label(label=f"{int(self.working[key])}{suffix}", xalign=0.0)
            val_lbl.add_css_class("pref-dim")
            val_lbl.set_size_request(42, -1)

            def on_change(s, lbl=val_lbl, sfx=suffix):
                lbl.set_label(f"{int(s.get_value())}{sfx}")
                self._mark_dirty()

            scale.connect("value-changed", on_change)
            self.pic_sliders[key] = scale

            box.append(scale)
            box.append(make_slider_icon(key, high=True))
            box.append(val_lbl)
            grid.attach(box, 1, row, 1, 1)

        return grid

    # --- TAB 4: Recording ---
    def _build_recording_tab(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        grid = self._form_grid()
        grid.set_margin_top(18)
        grid.set_row_spacing(10)

        self.lib_entry = Gtk.Entry(text=self.working["library_location"])
        self.lib_entry.set_hexpand(True)
        self.lib_entry.connect("changed", self._mark_dirty)
        self.lib_free_lbl = Gtk.Label(label=get_free_space_gb(self.working["library_location"]))
        self.lib_free_lbl.add_css_class("pref-dim")
        self.lib_free_lbl.set_size_request(68, -1)
        lib_btn = Gtk.Button(label="Change...")
        lib_btn.connect("clicked", self._pick_folder, self.lib_entry, self.lib_free_lbl)

        lib_box = Gtk.Box(spacing=10)
        lib_box.append(self.lib_entry)
        lib_box.append(self.lib_free_lbl)
        lib_box.append(lib_btn)
        grid.attach(self._right_label("Library Location:"), 0, 0, 1, 1)
        grid.attach(lib_box, 1, 0, 2, 1)

        self.ss_entry = Gtk.Entry(text=self.working["screenshot_location"])
        self.ss_entry.set_hexpand(True)
        self.ss_entry.connect("changed", self._mark_dirty)
        self.ss_free_lbl = Gtk.Label(label=get_free_space_gb(self.working["screenshot_location"]))
        self.ss_free_lbl.add_css_class("pref-dim")
        self.ss_free_lbl.set_size_request(68, -1)
        ss_btn = Gtk.Button(label="Change...")
        ss_btn.connect("clicked", self._pick_folder, self.ss_entry, self.ss_free_lbl)

        ss_box = Gtk.Box(spacing=10)
        ss_box.append(self.ss_entry)
        ss_box.append(self.ss_free_lbl)
        ss_box.append(ss_btn)
        grid.attach(self._right_label("Screenshot Location:"), 0, 1, 1, 1)
        grid.attach(ss_box, 1, 1, 2, 1)

        self.enc_dd = Gtk.DropDown.new_from_strings(self.gpus)
        if self.working["video_encoder"] in self.gpus:
            self.enc_dd.set_selected(self.gpus.index(self.working["video_encoder"]))
        grid.attach(self._right_label("Video Encoder:"), 0, 2, 1, 1)
        grid.attach(self.enc_dd, 1, 2, 2, 1)

        hdr_box = Gtk.Box(spacing=8)
        self.hdr_rec_cb = Gtk.CheckButton(label="Enable HDR Recording")
        self.hdr_rec_cb.set_active(self.working["hdr_recording"])
        hdr_box.append(self.hdr_rec_cb)
        hdr_box.append(self._info_btn(HDR_RECORDING_URL))
        grid.attach(hdr_box, 1, 3, 2, 1)

        self.rec_fmt_dd = Gtk.DropDown.new_from_strings(FORMAT_OPTIONS)
        self.rec_fmt_dd.set_selected(FORMAT_OPTIONS.index(self.working["rec_format"]))
        self.rec_fmt_dd.set_size_request(145, -1)
        self.rec_fmt_dd.set_halign(Gtk.Align.START)
        grid.attach(self._right_label("Format:"), 0, 4, 1, 1)
        grid.attach(self.rec_fmt_dd, 1, 4, 2, 1)

        br_box = Gtk.Box(spacing=10)
        lo_lbl = Gtk.Label(label="6.6 Mbps")
        lo_lbl.add_css_class("pref-dim")
        hi_lbl = Gtk.Label(label="45.0 Mbps")
        hi_lbl.add_css_class("pref-dim")
        self.bitrate_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 6.6, 45.0, 0.2)
        self.bitrate_scale.set_value(self.working["bitrate_mbps"])
        self.bitrate_scale.set_draw_value(False)
        self.bitrate_scale.set_hexpand(True)
        br_box.append(lo_lbl)
        br_box.append(self.bitrate_scale)
        br_box.append(hi_lbl)
        grid.attach(self._right_label("Bit Rate:"), 0, 5, 1, 1)
        grid.attach(br_box, 1, 5, 2, 1)

        self.output_lbl = Gtk.Label(xalign=0.0)
        self.output_lbl.add_css_class("pref-dim")
        grid.attach(self._right_label("Output:"), 0, 6, 1, 1)
        grid.attach(self.output_lbl, 1, 6, 2, 1)

        def update_output(*_args, mark=True):
            fmt = FORMAT_OPTIONS[self.rec_fmt_dd.get_selected()]
            mbps = self.bitrate_scale.get_value()
            gb_hr = (mbps * 3600.0) / 8.0 / 1024.0
            enc_choice = self.gpus[self.enc_dd.get_selected()]
            _, codec = pick_best_gst_encoder(enc_choice, mbps, self.hdr_rec_cb.get_active())
            self.output_lbl.set_label(f"{fmt}, {mbps:.1f} Mbps ({gb_hr:.1f} GB / hour) ({codec})")
            if mark:
                self._mark_dirty()

        update_output(mark=False)
        self.enc_dd.connect("notify::selected", update_output)
        self.hdr_rec_cb.connect("toggled", update_output)
        self.rec_fmt_dd.connect("notify::selected", update_output)
        self.bitrate_scale.connect("value-changed", update_output)

        self.reduce_fps_cb = Gtk.CheckButton(label="Reduce Preview Frame Rate During Recording")
        self.reduce_fps_cb.set_active(self.working["reduce_preview_fps"])
        self.reduce_fps_cb.connect("toggled", self._mark_dirty)
        grid.attach(self.reduce_fps_cb, 1, 7, 2, 1)

        outer.append(grid)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep.set_margin_start(28)
        sep.set_margin_end(28)
        outer.append(sep)

        grid2 = self._form_grid()
        grid2.set_margin_top(12)
        grid2.set_row_spacing(10)

        self.flashback_cb = Gtk.CheckButton(label="Enable Flashback Recording")
        self.flashback_cb.set_active(self.working["flashback_enabled"])
        grid2.attach(self.flashback_cb, 1, 0, 2, 1)

        self.fb_dur_lbl = self._right_label("Duration:")
        fb_box = Gtk.Box(spacing=10)
        self.fb_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 4, 1)
        self.fb_scale.set_value(self.working["flashback_hours"])
        self.fb_scale.set_draw_value(False)
        self.fb_scale.set_hexpand(True)
        self.fb_val_lbl = Gtk.Label(label=f"{int(self.working['flashback_hours'])} h")
        self.fb_val_lbl.add_css_class("pref-dim")
        self.fb_val_lbl.set_size_request(34, -1)
        fb_box.append(self.fb_scale)
        fb_box.append(self.fb_val_lbl)

        def sync_flashback(*_args):
            on = self.flashback_cb.get_active()
            self.fb_dur_lbl.set_sensitive(on)
            self.fb_scale.set_sensitive(on)
            self.fb_val_lbl.set_sensitive(on)
            self.fb_val_lbl.set_label(f"{int(self.fb_scale.get_value())} h")
            self._mark_dirty()

        self.flashback_cb.connect("toggled", sync_flashback)
        self.fb_scale.connect("value-changed", sync_flashback)
        self.fb_dur_lbl.set_sensitive(self.working["flashback_enabled"])
        self.fb_scale.set_sensitive(self.working["flashback_enabled"])
        self.fb_val_lbl.set_sensitive(self.working["flashback_enabled"])

        grid2.attach(self.fb_dur_lbl, 0, 1, 1, 1)
        grid2.attach(fb_box, 1, 1, 2, 1)
        outer.append(grid2)

        return outer

    # --- TAB 5: Mic ---
    def _build_mic_tab(self):
        grid = self._form_grid()
        grid.set_row_spacing(16)

        self.mic_dd = Gtk.DropDown.new_from_strings(self.mics)
        if self.working["mic_device"] in self.mics:
            self.mic_dd.set_selected(self.mics.index(self.working["mic_device"]))
        self.mic_dd.set_hexpand(True)

        self.mono_cb = Gtk.CheckButton(label="Mono Downmix")
        self.mono_cb.set_active(self.working["mic_mono"])
        self.mono_cb.connect("toggled", self._mark_dirty)

        grid.attach(self._right_label("Audio Input:"), 0, 0, 1, 1)
        grid.attach(self.mic_dd, 1, 0, 1, 1)
        grid.attach(self.mono_cb, 2, 0, 1, 1)

        gain_box = Gtk.Box(spacing=10)
        gain_box.append(make_slider_icon("gain", high=False))
        self.gain_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.gain_scale.set_value(self.working["mic_gain"])
        self.gain_scale.set_draw_value(False)
        self.gain_scale.set_hexpand(True)
        gain_box.append(self.gain_scale)
        gain_box.append(make_slider_icon("gain", high=True))

        self.gain_val_lbl = Gtk.Label(label=str(int(self.working["mic_gain"])), xalign=0.0)
        self.gain_val_lbl.add_css_class("pref-dim")

        def on_gain(s):
            self.gain_val_lbl.set_label(str(int(s.get_value())))
            if self.mic_pipeline:
                mvol = self.mic_pipeline.get_by_name("mvol")
                if mvol:
                    mvol.set_property("volume", s.get_value() / 100.0)
            self._mark_dirty()

        self.gain_scale.connect("value-changed", on_gain)

        grid.attach(self._right_label("Input Gain:"), 0, 1, 1, 1)
        grid.attach(gain_box, 1, 1, 1, 1)
        grid.attach(self.gain_val_lbl, 2, 1, 1, 1)

        self.mic_vu_area = Gtk.DrawingArea()
        self.mic_vu_area.set_content_height(10)
        self.mic_vu_area.set_hexpand(True)
        self.mic_vu_area.set_valign(Gtk.Align.CENTER)
        self.mic_vu_area.set_draw_func(self._draw_mic_meter)

        self.monitor_cb = Gtk.CheckButton(label="Monitor Audio")
        self.monitor_cb.set_active(self.working["mic_monitor"])

        def on_mic_restart(*_args):
            self._mark_dirty()
            if self.stack.get_visible_child_name() == "mic":
                self._start_mic_meter()

        self.mic_dd.connect("notify::selected", on_mic_restart)
        self.monitor_cb.connect("toggled", on_mic_restart)

        grid.attach(self._right_label("Input Level:"), 0, 2, 1, 1)
        grid.attach(self.mic_vu_area, 1, 2, 1, 1)
        grid.attach(self.monitor_cb, 2, 2, 1, 1)

        return grid

    # --- TAB 6: About ---
    def _build_about_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.set_margin_top(28)
        box.set_margin_bottom(28)
        box.set_margin_start(40)
        box.set_margin_end(40)

        title_lbl = Gtk.Label(label=f"🌸 {APP_NAME} ✨ {APP_VERSION}")
        title_lbl.add_css_class("about-title")
        box.append(title_lbl)

        desc_lbl = Gtk.Label(
            label="Standalone Linux Capture & Hardware Control Utility\nfor Elgato Game Capture HD60 X (Fedora / Ubuntu / Debian)"
        )
        desc_lbl.set_justify(Gtk.Justification.CENTER)
        desc_lbl.add_css_class("pref-dim")
        box.append(desc_lbl)

        info_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info_card.add_css_class("about-card")
        for line in (
            "Interface: Python 3 • GTK4 • Libadwaita • Cairo",
            "Media Engine: V4L2 • PipeWire • GStreamer • VA-API",
            "Hardware Control: Elgato HD60 X USB HID",
        ):
            lbl = Gtk.Label(label=line)
            lbl.add_css_class("pref-dim")
            info_card.append(lbl)
        box.append(info_card)

        credit_lbl = Gtk.Label()
        credit_lbl.add_css_class("about-credit")
        credit_lbl.set_markup(
            f'🌸 Made with 💖 by <a href="{AUTHOR_URL}">Elsa Ballerina</a> 🌸'
        )
        credit_lbl.connect("activate-link", lambda _lbl, uri: (open_url(uri), True)[1])
        box.append(credit_lbl)

        return box

    def _draw_mic_meter(self, _area, cr, w, h):
        cr.set_source_rgba(0.5, 0.52, 0.58, 0.25)
        cr.rectangle(0, 0, w, h)
        cr.stroke()
        fill_w = max(0.0, (w - 2) * self.mic_level)
        if fill_w > 0:
            cr.set_source_rgba(0.22, 0.80, 0.45, 0.92)
            cr.rectangle(1, 1, fill_w, h - 2)
            cr.fill()

    def _pick_folder(self, _btn, entry: Gtk.Entry, free_lbl: Gtk.Label):
        dlg = Gtk.FileDialog(title="Select Folder")

        def on_done(d, res):
            try:
                folder = d.select_folder_finish(res)
                if folder:
                    p = folder.get_path()
                    entry.set_text(p)
                    free_lbl.set_label(get_free_space_gb(p))
                    self._mark_dirty()
            except GLib.Error:
                pass

        dlg.select_folder(self, None, on_done)

    def _collect_config(self) -> dict:
        return {
            "stream_link": self.sl_check.get_active(),
            "stream_link_format": FORMAT_OPTIONS[self.sl_fmt_dd.get_selected()],
            "auto_update": self.auto_upd_check.get_active(),
            "audio_input": AUDIO_INPUT_OPTIONS[self.dev_audio_dd.get_selected()],
            "hdmi_color_range": COLOR_RANGE_OPTIONS[self.color_range_dd.get_selected()],
            "edid_mode": EDID_MODE_OPTIONS[self.edid_mode_dd.get_selected()],
            "edid_internal": EDID_INTERNAL_OPTIONS[self.edid_int_dd.get_selected()],
            "custom_edid_path": self.working.get("custom_edid_path", ""),
            "hdr_tonemapping": self.hdr_tm_cb.get_active(),
            "brightness": int(self.pic_sliders["brightness"].get_value()),
            "contrast": int(self.pic_sliders["contrast"].get_value()),
            "saturation": int(self.pic_sliders["saturation"].get_value()),
            "hue": int(self.pic_sliders["hue"].get_value()),
            "library_location": self.lib_entry.get_text(),
            "screenshot_location": self.ss_entry.get_text(),
            "video_encoder": self.gpus[self.enc_dd.get_selected()],
            "hdr_recording": self.hdr_rec_cb.get_active(),
            "rec_format": FORMAT_OPTIONS[self.rec_fmt_dd.get_selected()],
            "bitrate_mbps": round(self.bitrate_scale.get_value(), 1),
            "reduce_preview_fps": self.reduce_fps_cb.get_active(),
            "flashback_enabled": self.flashback_cb.get_active(),
            "flashback_hours": int(self.fb_scale.get_value()),
            "mic_device": self.mics[self.mic_dd.get_selected()],
            "mic_mono": self.mono_cb.get_active(),
            "mic_gain": int(self.gain_scale.get_value()),
            "mic_monitor": self.monitor_cb.get_active(),
        }

    def _on_apply(self, *_args):
        cfg = self._collect_config()
        self.parent_win.apply_config(cfg)
        self._dirty = False
        if self.apply_btn is not None:
            self.apply_btn.set_sensitive(False)

    def _on_ok(self, *_args):
        if self._dirty:
            self._on_apply()
        self.close()

    def _on_reset_defaults(self, *_args):
        defaults = self.parent_win.default_config()
        self.parent_win.apply_config(defaults)
        self.parent_win.show_toast("Preferences reset to defaults")
        self.close()


# ---------------------------------------------------------------------------
# Main Elsa-Cute-Capture Window
# ---------------------------------------------------------------------------
class CaptureWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(
            application=app,
            title=APP_NAME,
            default_width=1200,
            default_height=760,
        )

        self.controller = HD60XController()
        self.config = self.default_config()
        self.media = CaptureMediaEngine(
            on_stereo_level=self.set_stereo_audio_levels,
            on_status_change=self._on_stream_status,
        )

        self.dark_mode = True
        self.is_fullscreen = False
        self.is_recording = False
        self.record_seconds = 0
        self.mic_enabled = False
        self.sound_muted = False
        self.vu_left = 0.0
        self.vu_right = 0.0
        self._was_connected = False
        self._udev_prompt_shown = False

        self.smart_folders = [
            "4K Videos",
            "Long 4K Videos",
            "Short Videos",
            "Small Videos",
        ]
        self.selected_smart_folder = None
        self.sort_key = "Date"
        self.view_mode = "grid"

        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.toast_overlay.set_child(root)

        self.header = Adw.HeaderBar()
        self.header.set_title_widget(Gtk.Label(label=f"🌸 {APP_NAME} ✨ {APP_VERSION}"))
        root.append(self.header)

        self.topbar = Gtk.CenterBox()
        self.topbar.add_css_class("elgato-topbar")

        tabs_box = Gtk.Box(spacing=4)
        self.tab_capture_btn = self._make_mode_tab("Capture", "video-display-symbolic")
        self.tab_library_btn = self._make_mode_tab("Library", "view-grid-symbolic")
        self.tab_capture_btn.connect("clicked", lambda *_: self._switch_view("capture"))
        self.tab_library_btn.connect("clicked", lambda *_: self._switch_view("library"))
        tabs_box.append(self.tab_capture_btn)
        tabs_box.append(self.tab_library_btn)
        self.topbar.set_start_widget(tabs_box)

        right_status = Gtk.Box(spacing=10)
        right_status.set_valign(Gtk.Align.CENTER)
        right_status.set_margin_bottom(4)

        self.capture_meta_box = Gtk.Box(spacing=8)
        self.capture_meta_box.set_valign(Gtk.Align.CENTER)

        self.source_lbl = Gtk.Label(label="Source: No Signal")
        self.source_lbl.add_css_class("status-meta")
        self.hdr_top_badge = Gtk.Label(label="HDR")
        self.hdr_top_badge.add_css_class("hdr-badge")
        self.hdr_top_badge.set_visible(False)
        sep_pipe = Gtk.Label(label="|")
        sep_pipe.add_css_class("status-meta")
        self.disk_top_lbl = Gtk.Label(
            label=f"{get_free_space_gb(self.config['library_location'])} free"
        )
        self.disk_top_lbl.add_css_class("status-meta")

        self.capture_meta_box.append(self.source_lbl)
        self.capture_meta_box.append(self.hdr_top_badge)
        self.capture_meta_box.append(sep_pipe)
        self.capture_meta_box.append(self.disk_top_lbl)
        right_status.append(self.capture_meta_box)

        self.theme_btn = Gtk.Button(icon_name="weather-clear-symbolic")
        self.theme_btn.add_css_class("flat")
        self.theme_btn.set_tooltip_text("Switch to Light Mode")
        self.theme_btn.connect("clicked", self._on_toggle_theme)
        right_status.append(self.theme_btn)

        gear_btn = Gtk.Button(icon_name="emblem-system-symbolic")
        gear_btn.add_css_class("flat")
        gear_btn.set_tooltip_text("Preferences")
        gear_btn.connect("clicked", lambda *_: PreferencesWindow(self).present())
        right_status.append(gear_btn)

        self.topbar.set_end_widget(right_status)
        root.append(self.topbar)

        self.main_stack = Gtk.Stack()
        self.main_stack.set_vexpand(True)
        self.main_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.main_stack.set_transition_duration(120)

        self.main_stack.add_named(self._build_capture_view(), "capture")
        self.main_stack.add_named(self._build_library_view(), "library")
        root.append(self.main_stack)

        self._switch_view("capture")
        self._poll_device_status()

        GLib.timeout_add_seconds(2, self._poll_device_status)
        GLib.timeout_add_seconds(10, self._refresh_disk_space)
        self.connect("close-request", self._on_window_close)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

    def _on_window_close(self, *_args):
        self.media.stop_all()
        return False

    def default_config(self) -> dict:
        gpus = detect_linux_gpus()
        mics, _ = detect_linux_audio_inputs()
        return {
            "stream_link": False,
            "stream_link_format": "1080p60",
            "auto_update": False,
            "audio_input": "HDMI Audio",
            "hdmi_color_range": "Bypass (Same as input)",
            "edid_mode": "Merged",
            "edid_internal": "Default",
            "custom_edid_path": "",
            "hdr_tonemapping": True,
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "hue": 0,
            "library_location": os.path.expanduser("~/Videos/Elsa-Cute-Capture"),
            "screenshot_location": os.path.expanduser("~/Desktop"),
            "video_encoder": gpus[0],
            "hdr_recording": True,
            "rec_format": "1080p60",
            "bitrate_mbps": 20.0,
            "reduce_preview_fps": False,
            "flashback_enabled": False,
            "flashback_hours": 2,
            "mic_device": mics[0],
            "mic_mono": False,
            "mic_gain": 100,
            "mic_monitor": False,
        }

    def prompt_udev_permission_if_needed(self):
        """Show a clear Yes/No dialog offering to install the non-root udev rule."""
        if not self.controller.needs_hid_permission():
            return

        dlg = Adw.AlertDialog(
            heading="Allow Hardware Control Access?",
            body=(
                "Elsa-Cute-Capture detected your Elgato Game Capture HD60 X, "
                "but Linux restricts non-root access to its USB HID control interface.\n\n"
                "Choosing \"Yes, Allow Access\" installs a one-time udev rule "
                "(/etc/udev/rules.d/70-elgato-hd60x.rules) so you can switch "
                "Audio Input (HDMI / Analog) and EDID modes without running as root.\n\n"
                "Your system will ask for your administrator password once."
            ),
        )
        dlg.add_response("no", "No, Not Now")
        dlg.add_response("yes", "Yes, Allow Access")
        dlg.set_response_appearance("yes", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("yes")
        dlg.set_close_response("no")

        def on_response(_d, resp):
            if resp != "yes":
                return

            def on_installed(ok: bool, ready_now: bool, err: str):
                if not ok:
                    self.show_toast(f"Permission setup skipped: {err}")
                    return
                if ready_now:
                    self.show_toast("Hardware control access granted!")
                    self._sync_hardware_state_bg()
                else:
                    self.show_toast(
                        "Rule installed! Unplug and replug the HD60 X USB cable once to activate."
                    )

            self.controller.install_udev_rule_async(on_installed)

        dlg.connect("response", on_response)
        dlg.present(self)

    def _sync_hardware_state_bg(self):
        def worker():
            self.controller.ensure_factory_edid_backup()
            hw_audio = self.controller.get_audio_input()
            if hw_audio in AUDIO_INPUT_OPTIONS:
                GLib.idle_add(self.config.__setitem__, "audio_input", hw_audio)
            hw_hdr_tm = self.controller.get_hdr_tonemapping()
            if hw_hdr_tm is not None:
                GLib.idle_add(self.config.__setitem__, "hdr_tonemapping", hw_hdr_tm)

        threading.Thread(target=worker, daemon=True).start()

    def apply_config(self, cfg: dict):
        old_fmt = self.config.get("rec_format")
        self.config.update(cfg)
        self.media.apply_color_range(self.config["hdmi_color_range"])
        self.media.apply_picture_settings(self.config)

        if old_fmt != self.config["rec_format"] and self.controller.is_connected and not self.is_recording:
            self._start_live_feed()

        self._refresh_disk_space()
        self._refresh_library_items()

        if self.controller.is_connected:
            if self.controller.needs_hid_permission():
                self.prompt_udev_permission_if_needed()
            else:
                self.controller.apply_device_settings_async(
                    self.config,
                    on_done=lambda _ok, msg: self.show_toast(msg),
                )
        else:
            self.show_toast("Preferences applied")

    def _on_stream_status(self, status_text: str):
        self.controller.video_signal = status_text
        self.source_lbl.set_label(f"Source: {status_text}")

    def _start_live_feed(self):
        if not self.controller.video_node:
            return
        paintable = self.media.start_preview(
            self.controller.video_node,
            self.controller.audio_source,
            self.config,
        )
        if paintable:
            self.video_picture.set_paintable(paintable)
            self.preview_stack.set_visible_child_name("live")
        else:
            self.preview_stack.set_visible_child_name("placeholder")

    def _poll_device_status(self):
        connected = self.controller.refresh_connection()

        if connected and not self._was_connected:
            self._was_connected = True
            self.canvas_title.set_label("Elgato Game Capture HD60 X Connected")
            self.canvas_sub.set_label(
                f"Starting live feed on {self.controller.video_node or 'V4L2'}..."
            )
            self._start_live_feed()

            if self.controller.needs_hid_permission():
                if not self._udev_prompt_shown:
                    self._udev_prompt_shown = True
                    GLib.timeout_add(400, lambda: (self.prompt_udev_permission_if_needed(), False)[1])
            else:
                self._sync_hardware_state_bg()
        elif not connected and self._was_connected:
            self._was_connected = False
            self.is_recording = False
            self.rec_btn.remove_css_class("recording")
            self.media.stop_all()
            self.video_picture.set_paintable(None)
            self.preview_stack.set_visible_child_name("placeholder")
            self.source_lbl.set_label("Source: No Signal")
            self.canvas_title.set_label("No Capture Device Detected")
            self.canvas_sub.set_label("Connect your Elgato Game Capture HD60 X via USB 3.0")
            self.set_stereo_audio_levels(0.0, 0.0)
        elif not connected:
            self.source_lbl.set_label("Source: No Signal")
            self.set_stereo_audio_levels(0.0, 0.0)

        return True

    def set_stereo_audio_levels(self, left: float, right: float):
        if self.sound_muted or not self.controller.is_connected:
            left, right = 0.0, 0.0
        self.vu_left = max(0.0, min(1.0, left))
        self.vu_right = max(0.0, min(1.0, right))
        if hasattr(self, "stereo_vu"):
            self.stereo_vu.queue_draw()

    def _make_mode_tab(self, text: str, icon_name: str) -> Gtk.Button:
        btn = Gtk.Button()
        btn.add_css_class("mode-tab")
        box = Gtk.Box(spacing=7)
        box.append(Gtk.Label(label=text))
        img = Gtk.Image.new_from_icon_name(icon_name)
        img.set_pixel_size(15)
        box.append(img)
        btn.set_child(box)
        return btn

    def _switch_view(self, name: str):
        self.main_stack.set_visible_child_name(name)
        is_cap = name == "capture"
        self.capture_meta_box.set_visible(is_cap)
        if is_cap:
            self.tab_capture_btn.add_css_class("active-tab")
            self.tab_library_btn.remove_css_class("active-tab")
        else:
            self.tab_library_btn.add_css_class("active-tab")
            self.tab_capture_btn.remove_css_class("active-tab")
            self._refresh_library_items()

    # -----------------------------------------------------------------------
    # VIEW 1: Capture Tab + Bottom Transport Bar
    # -----------------------------------------------------------------------
    def _build_capture_view(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        self.preview_stack = Gtk.Stack()
        self.preview_stack.set_vexpand(True)
        self.preview_stack.set_hexpand(True)
        self.preview_stack.add_css_class("preview-canvas")

        # Placeholder page (when unplugged)
        center_placeholder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        center_placeholder.set_halign(Gtk.Align.CENTER)
        center_placeholder.set_valign(Gtk.Align.CENTER)

        icon = Gtk.Image.new_from_icon_name("video-display-symbolic")
        icon.set_pixel_size(58)
        icon.set_opacity(0.35)
        center_placeholder.append(icon)

        self.canvas_title = Gtk.Label(label="No Capture Device Detected")
        self.canvas_title.add_css_class("title-2")
        self.canvas_title.set_opacity(0.70)
        center_placeholder.append(self.canvas_title)

        self.canvas_sub = Gtk.Label(label="Connect your Elgato Game Capture HD60 X via USB 3.0")
        self.canvas_sub.add_css_class("dim-label")
        center_placeholder.append(self.canvas_sub)

        self.preview_stack.add_named(center_placeholder, "placeholder")

        # Live GStreamer Video Surface
        self.video_picture = Gtk.Picture()
        self.video_picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.video_picture.set_hexpand(True)
        self.video_picture.set_vexpand(True)
        self.preview_stack.add_named(self.video_picture, "live")
        self.preview_stack.set_visible_child_name("placeholder")

        # Right-click anywhere on the video display to toggle fullscreen
        right_click = Gtk.GestureClick()
        right_click.set_button(3)
        right_click.connect("pressed", lambda *_: self._toggle_fullscreen())
        self.preview_stack.add_controller(right_click)

        box.append(self.preview_stack)

        # Bottom Transport Bar
        self.transport_bar = Gtk.CenterBox()
        self.transport_bar.add_css_class("transport-bar")

        left = Gtk.Box(spacing=6)
        left.set_valign(Gtk.Align.CENTER)
        self.title_entry = Gtk.Entry(text="My Great Game - My Great Capture")
        self.title_entry.add_css_class("capture-title-entry")
        left.append(self.title_entry)

        info_btn = Gtk.Button(label="i")
        info_btn.add_css_class("info-circle-btn")
        info_btn.set_size_request(20, 20)
        info_btn.set_valign(Gtk.Align.CENTER)
        info_btn.set_halign(Gtk.Align.CENTER)
        info_btn.set_tooltip_text("Capture Info")
        info_btn.connect(
            "clicked",
            lambda *_: self.show_toast(
                f"Video: {self.controller.video_node or 'None'} • HID: {self.controller.hidraw_node or 'None'} • {self.config['rec_format']} @ {self.config['bitrate_mbps']} Mbps"
            ),
        )
        left.append(info_btn)
        self.transport_bar.set_start_widget(left)

        center = Gtk.Box(spacing=12)
        center.set_valign(Gtk.Align.CENTER)
        self.rec_btn = Gtk.Button()
        self.rec_btn.add_css_class("record-outer")
        self.rec_btn.set_tooltip_text("Start / Stop Recording")
        self.rec_btn.connect("clicked", self._on_toggle_record)
        center.append(self.rec_btn)

        self.timer_lbl = Gtk.Label(label="00:00:00")
        self.timer_lbl.add_css_class("timer-label")
        center.append(self.timer_lbl)
        self.transport_bar.set_center_widget(center)

        right = Gtk.Box(spacing=6)
        right.set_valign(Gtk.Align.CENTER)

        ss_btn = Gtk.Button(icon_name="camera-photo-symbolic")
        ss_btn.add_css_class("flat")
        ss_btn.add_css_class("transport-icon-btn")
        ss_btn.set_tooltip_text("Take Screenshot of Window")
        ss_btn.connect("clicked", self._on_take_screenshot)
        right.append(ss_btn)

        self.mic_btn = Gtk.Button(icon_name="microphone-sensitivity-muted-symbolic")
        self.mic_btn.add_css_class("flat")
        self.mic_btn.add_css_class("transport-icon-btn")
        self.mic_btn.add_css_class("muted-toggle")
        self.mic_btn.set_tooltip_text("Turn Microphone On / Off")
        self.mic_btn.connect("clicked", self._on_toggle_mic)
        right.append(self.mic_btn)

        self.mute_btn = Gtk.Button(icon_name="audio-volume-high-symbolic")
        self.mute_btn.add_css_class("flat")
        self.mute_btn.add_css_class("transport-icon-btn")
        self.mute_btn.set_tooltip_text("Mute / Unmute Sound")
        self.mute_btn.connect("clicked", self._on_toggle_sound)
        right.append(self.mute_btn)

        self.stereo_vu = Gtk.DrawingArea()
        self.stereo_vu.set_content_width(115)
        self.stereo_vu.set_content_height(18)
        self.stereo_vu.set_valign(Gtk.Align.CENTER)
        self.stereo_vu.set_tooltip_text("2-Channel Stereo Audio Level (L / R)")
        self.stereo_vu.set_draw_func(self._draw_stereo_vu)
        right.append(self.stereo_vu)

        self.transport_bar.set_end_widget(right)
        box.append(self.transport_bar)
        return box

    def _on_take_screenshot(self, *_args):
        dest_dir = os.path.expanduser(self.config["screenshot_location"])
        os.makedirs(dest_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", self.title_entry.get_text()).strip("_") or "Capture"
        filepath = os.path.join(dest_dir, f"{safe_title}_{stamp}.png")

        try:
            paintable = Gtk.WidgetPaintable.new(self)
            w, h = self.get_width(), self.get_height()
            snapshot = Gtk.Snapshot.new()
            paintable.snapshot(snapshot, w, h)
            node = snapshot.to_node()
            renderer = self.get_renderer()
            if node and renderer:
                rect = Graphene.Rect()
                rect.init(0, 0, w, h)
                texture = renderer.render_texture(node, rect)
                texture.save_to_png(filepath)
                self.show_toast(f"Screenshot saved: {filepath}")
                return
        except Exception as exc:
            self.show_toast(f"Screenshot error: {exc}")

    def _on_toggle_mic(self, *_args):
        self.mic_enabled = not self.mic_enabled
        if self.mic_enabled:
            self.mic_btn.set_icon_name("audio-input-microphone-symbolic")
            self.mic_btn.remove_css_class("muted-toggle")
            self.mic_btn.add_css_class("active-toggle")
            self.show_toast(f"Microphone ON ({self.config['mic_device']})")
        else:
            self.mic_btn.set_icon_name("microphone-sensitivity-muted-symbolic")
            self.mic_btn.remove_css_class("active-toggle")
            self.mic_btn.add_css_class("muted-toggle")
            self.show_toast("Microphone OFF")

    def _on_toggle_sound(self, *_args):
        self.sound_muted = not self.sound_muted
        self.media.set_muted(self.sound_muted)
        if self.sound_muted:
            self.mute_btn.set_icon_name("audio-volume-muted-symbolic")
            self.mute_btn.add_css_class("muted-toggle")
            self.set_stereo_audio_levels(0.0, 0.0)
            self.show_toast("Preview Audio Muted")
        else:
            self.mute_btn.set_icon_name("audio-volume-high-symbolic")
            self.mute_btn.remove_css_class("muted-toggle")
            self.show_toast("Preview Audio Unmuted")

    def _draw_stereo_vu(self, _area, cr, w, h):
        cr.set_source_rgba(0.55, 0.58, 0.64, 0.35)
        cr.set_line_width(1.0)
        cr.rectangle(0.5, 0.5, w - 1, h - 1)
        cr.stroke()

        inner_w = w - 6
        ch_h = (h - 7) / 2.0
        channels = [(3, self.vu_left), (3 + ch_h + 1, self.vu_right)]

        for y, level in channels:
            cr.set_source_rgba(0.5, 0.52, 0.58, 0.16)
            cr.rectangle(3, y, inner_w, ch_h)
            cr.fill()

            segs = 20
            gap = 1.5
            seg_w = (inner_w - gap * (segs - 1)) / segs
            active = int(math.ceil(level * segs))
            for i in range(active):
                ratio = i / segs
                if ratio < 0.65:
                    cr.set_source_rgba(0.20, 0.84, 0.45, 0.95)
                elif ratio < 0.85:
                    cr.set_source_rgba(0.95, 0.78, 0.14, 0.95)
                else:
                    cr.set_source_rgba(0.96, 0.24, 0.28, 0.95)
                cr.rectangle(3 + i * (seg_w + gap), y, seg_w, ch_h)
                cr.fill()

    # -----------------------------------------------------------------------
    # VIEW 2: Library Tab (File Manager Layout)
    # -----------------------------------------------------------------------
    def _build_library_view(self):
        paned = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar.set_size_request(255, -1)
        sidebar.add_css_class("lib-sidebar")

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        nav_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        nav_box.set_margin_top(10)

        self.all_count_lbl = Gtk.Label(label="0")
        self.all_count_lbl.add_css_class("count-pill")

        nav_box.append(self._make_sidebar_row("All", "folder-symbolic", self.all_count_lbl))
        nav_box.append(self._make_sidebar_row("Games", "input-gaming-symbolic"))
        nav_box.append(self._make_sidebar_row("Tags", "mail-mark-important-symbolic"))

        self.sf_expander = Gtk.Expander(label="Smart Folders")
        self.sf_expander.set_expanded(True)
        self.sf_expander.set_margin_start(10)
        self.sf_expander.set_margin_top(4)

        self.sf_list_box = Gtk.ListBox()
        self.sf_list_box.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.sf_list_box.add_css_class("navigation-sidebar")
        self.sf_list_box.connect("row-selected", self._on_sf_selected)
        self._rebuild_smart_folders()
        self.sf_expander.set_child(self.sf_list_box)
        nav_box.append(self.sf_expander)

        scroll.set_child(nav_box)
        sidebar.append(scroll)

        sf_bar = Gtk.Box(spacing=4)
        sf_bar.add_css_class("lib-bottom-bar")
        add_btn = Gtk.Button(icon_name="list-add-symbolic")
        add_btn.add_css_class("flat")
        add_btn.set_tooltip_text("Add Smart Folder")
        add_btn.connect("clicked", self._on_add_smart_folder)

        rem_btn = Gtk.Button(icon_name="list-remove-symbolic")
        rem_btn.add_css_class("flat")
        rem_btn.set_tooltip_text("Remove Selected Smart Folder")
        rem_btn.connect("clicked", self._on_remove_smart_folder)

        sf_bar.append(add_btn)
        sf_bar.append(rem_btn)
        sidebar.append(sf_bar)
        paned.append(sidebar)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        right.set_hexpand(True)

        toolbar = Gtk.Box(spacing=12)
        toolbar.add_css_class("lib-toolbar")

        sort_lbl = Gtk.Label(label="Sort by:")
        sort_lbl.add_css_class("pref-dim")
        toolbar.append(sort_lbl)

        sort_group = Gtk.Box(spacing=0)
        sort_group.add_css_class("linked")
        self.sort_buttons: dict[str, Gtk.ToggleButton] = {}
        first_btn = None
        for key, text in [
            ("Title", "Title"),
            ("Game", "Game"),
            ("Star", "★"),
            ("Duration", "Duration"),
            ("Date", "Date ▼"),
        ]:
            tb = Gtk.ToggleButton(label=text)
            tb.add_css_class("seg-btn")
            if first_btn:
                tb.set_group(first_btn)
            else:
                first_btn = tb
            if key == "Date":
                tb.set_active(True)
            tb.connect("toggled", self._on_sort_changed, key)
            sort_group.append(tb)
            self.sort_buttons[key] = tb
        toolbar.append(sort_group)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        toolbar.append(spacer)

        self.search_entry = Gtk.SearchEntry(placeholder_text="Search...")
        self.search_entry.set_size_request(190, -1)
        self.search_entry.connect("search-changed", lambda *_: self._refresh_library_items())
        toolbar.append(self.search_entry)

        view_lbl = Gtk.Label(label="View:")
        view_lbl.add_css_class("pref-dim")
        toolbar.append(view_lbl)

        view_group = Gtk.Box(spacing=0)
        view_group.add_css_class("linked")
        grid_tb = Gtk.ToggleButton(icon_name="view-grid-symbolic")
        grid_tb.set_active(True)
        list_tb = Gtk.ToggleButton(icon_name="view-list-symbolic")
        list_tb.set_group(grid_tb)
        grid_tb.connect("toggled", lambda b: self._set_view_mode("grid") if b.get_active() else None)
        list_tb.connect("toggled", lambda b: self._set_view_mode("list") if b.get_active() else None)
        view_group.append(grid_tb)
        view_group.append(list_tb)
        toolbar.append(view_group)

        right.append(toolbar)

        self.lib_stack = Gtk.Stack()
        self.lib_stack.set_vexpand(True)

        empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        empty_box.set_halign(Gtk.Align.CENTER)
        empty_box.set_valign(Gtk.Align.CENTER)
        empty_icon = Gtk.Image.new_from_icon_name("media-playback-start-symbolic")
        empty_icon.set_pixel_size(52)
        empty_icon.set_opacity(0.28)
        empty_lbl = Gtk.Label(label="No videos in your library.\nCapture your first one now!")
        empty_lbl.set_justify(Gtk.Justification.CENTER)
        empty_lbl.add_css_class("title-3")
        empty_lbl.set_opacity(0.55)
        empty_box.append(empty_icon)
        empty_box.append(empty_lbl)
        self.lib_stack.add_named(empty_box, "empty")

        lib_scroll = Gtk.ScrolledWindow()
        self.lib_flow = Gtk.FlowBox()
        self.lib_flow.set_valign(Gtk.Align.START)
        self.lib_flow.set_margin_top(16)
        self.lib_flow.set_margin_bottom(16)
        self.lib_flow.set_margin_start(16)
        self.lib_flow.set_margin_end(16)
        self.lib_flow.set_column_spacing(14)
        self.lib_flow.set_row_spacing(14)
        self.lib_flow.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lib_scroll.set_child(self.lib_flow)
        self.lib_stack.add_named(lib_scroll, "items")

        right.append(self.lib_stack)
        paned.append(right)
        return paned

    def _make_sidebar_row(self, title: str, icon_name: str, badge=None) -> Gtk.Box:
        row = Gtk.Box(spacing=10)
        row.add_css_class("lib-sidebar-row")
        img = Gtk.Image.new_from_icon_name(icon_name)
        img.set_pixel_size(15)
        img.set_opacity(0.75)
        lbl = Gtk.Label(label=title, xalign=0.0)
        lbl.set_hexpand(True)
        row.append(img)
        row.append(lbl)
        if badge:
            row.append(badge)
        return row

    def _rebuild_smart_folders(self):
        while child := self.sf_list_box.get_first_child():
            self.sf_list_box.remove(child)
        for name in self.smart_folders:
            row_box = Gtk.Box(spacing=8)
            row_box.set_margin_top(4)
            row_box.set_margin_bottom(4)
            row_box.set_margin_start(14)
            row_box.set_margin_end(8)
            lbl = Gtk.Label(label=name, xalign=0.0)
            lbl.set_hexpand(True)
            pill = Gtk.Label(label="0")
            pill.add_css_class("count-pill")
            row_box.append(lbl)
            row_box.append(pill)
            row = Gtk.ListBoxRow()
            row.set_child(row_box)
            row._sf_name = name
            self.sf_list_box.append(row)

    def _on_sf_selected(self, _lb, row):
        self.selected_smart_folder = getattr(row, "_sf_name", None) if row else None

    def _on_add_smart_folder(self, *_args):
        dlg = Adw.AlertDialog(
            heading="New Smart Folder",
            body="Enter a name for the custom Smart Folder:",
        )
        entry = Gtk.Entry(placeholder_text="e.g. 60fps Clips")
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("add", "Add")
        dlg.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)

        def on_resp(d, resp):
            if resp == "add":
                name = entry.get_text().strip()
                if name and name not in self.smart_folders:
                    self.smart_folders.append(name)
                    self._rebuild_smart_folders()

        dlg.connect("response", on_resp)
        dlg.present(self)

    def _on_remove_smart_folder(self, *_args):
        if self.selected_smart_folder in self.smart_folders:
            self.smart_folders.remove(self.selected_smart_folder)
            self.selected_smart_folder = None
            self._rebuild_smart_folders()

    def _on_sort_changed(self, btn, key: str):
        if btn.get_active():
            self.sort_key = key
            self._refresh_library_items()

    def _set_view_mode(self, mode: str):
        self.view_mode = mode
        self.lib_flow.set_max_children_per_line(1 if mode == "list" else 4)
        self._refresh_library_items()

    def _refresh_library_items(self):
        folder = os.path.expanduser(self.config["library_location"])
        query = self.search_entry.get_text().strip().lower() if hasattr(self, "search_entry") else ""
        exts = (".mp4", ".mkv", ".mov", ".webm", ".ts")
        files = []
        if os.path.isdir(folder):
            for f in os.listdir(folder):
                if f.lower().endswith(exts) and (not query or query in f.lower()):
                    full = os.path.join(folder, f)
                    files.append((f, os.path.getsize(full), os.path.getmtime(full)))

        if self.sort_key == "Title":
            files.sort(key=lambda x: x[0].lower())
        else:
            files.sort(key=lambda x: x[2], reverse=True)

        self.all_count_lbl.set_label(str(len(files)))
        while child := self.lib_flow.get_first_child():
            self.lib_flow.remove(child)

        if not files:
            self.lib_stack.set_visible_child_name("empty")
            return

        self.lib_stack.set_visible_child_name("items")
        for fname, size_b, mtime in files:
            card = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL if self.view_mode == "list" else Gtk.Orientation.VERTICAL,
                spacing=8,
            )
            card.add_css_class("video-card")
            card.set_size_request(210 if self.view_mode == "grid" else 680, -1)

            ic = Gtk.Image.new_from_icon_name("video-x-generic-symbolic")
            ic.set_pixel_size(34 if self.view_mode == "grid" else 22)
            card.append(ic)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            lbl = Gtk.Label(label=fname, xalign=0.0, ellipsize=3)
            lbl.set_hexpand(True)
            mb = size_b / (1024 * 1024)
            dt = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            sub = Gtk.Label(label=f"{mb:.1f} MB • {dt}", xalign=0.0)
            sub.add_css_class("pref-dim")
            info.append(lbl)
            info.append(sub)
            card.append(info)
            self.lib_flow.append(card)

    # -----------------------------------------------------------------------
    # Recording, Fullscreen, Theme & Helpers
    # -----------------------------------------------------------------------
    def _on_toggle_record(self, *_args):
        if not self.is_recording:
            if not self.controller.is_connected or not self.controller.video_node:
                self.show_toast("Connect your Elgato HD60 X before recording")
                return
            dest_dir = os.path.expanduser(self.config["library_location"])
            stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", self.title_entry.get_text()).strip("_") or "Capture"
            out_path = os.path.join(dest_dir, f"{safe_title}_{stamp}.mkv")

            paintable, codec_label = self.media.start_recording(
                self.controller.video_node,
                self.controller.audio_source,
                self.config,
                out_path,
            )
            if paintable:
                self.video_picture.set_paintable(paintable)
                self.preview_stack.set_visible_child_name("live")
                self.is_recording = True
                self.record_seconds = 0
                self.timer_lbl.set_label("00:00:00")
                self.rec_btn.add_css_class("recording")
                GLib.timeout_add_seconds(1, self._tick_record_timer)
                self.show_toast(f"Recording ({codec_label}) → {os.path.basename(out_path)}")
            else:
                self.show_toast("Could not start recording pipeline")
        else:
            saved_path = self.media.current_record_path
            paintable = self.media.stop_recording(
                self.controller.video_node,
                self.controller.audio_source,
                self.config,
            )
            if paintable:
                self.video_picture.set_paintable(paintable)
            self.is_recording = False
            self.rec_btn.remove_css_class("recording")
            self._refresh_library_items()
            self._refresh_disk_space()
            self.show_toast(f"Saved: {os.path.basename(saved_path or 'recording.mkv')}")

    def _tick_record_timer(self):
        if not self.is_recording:
            return False
        self.record_seconds += 1
        h = self.record_seconds // 3600
        m = (self.record_seconds % 3600) // 60
        s = self.record_seconds % 60
        self.timer_lbl.set_label(f"{h:02d}:{m:02d}:{s:02d}")
        return True

    def _toggle_fullscreen(self, force_state: bool | None = None):
        target = (not self.is_fullscreen) if force_state is None else force_state
        if target == self.is_fullscreen:
            return
        self.is_fullscreen = target

        if self.is_fullscreen:
            self.header.set_visible(False)
            self.topbar.set_visible(False)
            self.transport_bar.set_visible(False)
            self.fullscreen()
        else:
            self.unfullscreen()
            self.header.set_visible(True)
            self.topbar.set_visible(True)
            self.transport_bar.set_visible(True)

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Escape and self.is_fullscreen:
            self._toggle_fullscreen(False)
            return True
        if keyval == Gdk.KEY_F11:
            self._toggle_fullscreen()
            return True
        return False

    def _on_toggle_theme(self, *_args):
        mgr = Adw.StyleManager.get_default()
        self.dark_mode = not self.dark_mode
        if self.dark_mode:
            mgr.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            self.theme_btn.set_icon_name("weather-clear-symbolic")
            self.theme_btn.set_tooltip_text("Switch to Light Mode")
        else:
            mgr.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
            self.theme_btn.set_icon_name("weather-clear-night-symbolic")
            self.theme_btn.set_tooltip_text("Switch to Dark Mode")

    def _refresh_disk_space(self):
        self.disk_top_lbl.set_label(
            f"{get_free_space_gb(self.config['library_location'])} free"
        )
        return True

    def show_toast(self, text: str):
        self.toast_overlay.add_toast(Adw.Toast.new(text))


class ElsaCuteCaptureApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.github.elsaballerina.ElsaCuteCapture")

    def do_activate(self):
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css = Gtk.CssProvider()
        css.load_from_string(APP_CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        win = self.props.active_window or CaptureWindow(self)
        win.present()


if __name__ == "__main__":
    ElsaCuteCaptureApp().run(None)
