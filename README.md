# 🌸 Elsa-Cute-Capture ✨

A native, standalone Linux capture and hardware control utility for the **Elgato Game Capture HD60 X** (`0fd9:0082`), built with **Python 3, GTK4, Libadwaita, Cairo, and GStreamer**.

---

## ✨ Features

- **Low-Latency Live Preview & Recording:** Direct V4L2 (`NV12`) capture from `720p30` up to `2160p30` (`4K60` passthrough) with hardware-accelerated encoding (`VA-API` / `NVENC` / `x264`), live stereo VU meter, window screenshots, and fullscreen mode (`Right-Click`, `F11`, or `Esc`).
- **Native USB HID Hardware Control (`/dev/hidraw*`):**
  - **Audio Input Switching:** Toggle between **HDMI Audio** and **Analog Audio (Line In)** directly in hardware (`Register 0x0b`).
  - **Hardware HDR Tonemapping:** Toggle onboard HDR-to-SDR tonemapping (**Use HDR Tonemapping on Device**) directly in hardware (`Register 0x0a`).
  - **EDID EEPROM Flashing:** Switch between **Internal** presets (`Default`, `1080p`, `1080p120 for mobile`, `1080p for Steam Deck`, `1280x800 for Steam Deck`, `1440p`, `3440x1440`, or a custom `.bin` EDID), **Display**, and **Merged** modes—with automatic one-time backup of your card's factory EDID (`~/.config/elsa-cute-capture/factory_edid_backup.bin`).
  - **One-Click Non-Root Setup:** Automatically prompts with a clear **Yes / No** dialog to install `/etc/udev/rules.d/70-elgato-hd60x.rules` (`pkexec`) so you never have to run the app as `root`.
- **Live Video & Color Adjustments:** Real-time **HDMI Color Range** (`Bypass`, `Expand`, `Shrink`) and **Picture** controls (`Brightness`, `Contrast`, `Saturation`, `Hue`).
- **Built-In Capture Library:** Browse, search, sort, and organize recorded clips with customizable Smart Folders, plus Dark & Light theme switching.

---

## 📸 Screenshots

| Live Capture | Preferences |
| :---: | :---: |
| ![Capture View](screenshots/Capture.png) | ![General Preferences](screenshots/General.png) |

| Capture Library |
| :---: |
| ![Library View](screenshots/Library.png) |

---

## 🚀 Installation & Usage

### Option A: Standalone Executable (Double-Click)
1. Download `Elsa-Cute-Capture` from the [**Releases**](https://github.com/elsaballerina/Elsa-Cute-Capture/releases) page.
2. Mark it executable (`chmod +x Elsa-Cute-Capture` or right-click → **Properties** → **Executable as Program**) and double-click it to launch.
3. *(Optional)* Run `./install.sh` to add **Elsa-Cute-Capture** to your desktop application menu.

### Option B: Run from Source

Install system dependencies first:
- **Fedora Workstation:** `sudo dnf install -y python3-gobject gtk4 libadwaita gstreamer1-plugins-base gstreamer1-plugins-good gstreamer1-plugins-bad-free`
- **Ubuntu / Debian:** `sudo apt install -y python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-gtk4`

Then clone and run:
- `git clone https://github.com/elsaballerina/Elsa-Cute-Capture.git`
- `cd Elsa-Cute-Capture && ./install.sh`

---

## ⚖️ Disclaimer

*Elsa-Cute-Capture is an independent open-source project and is not affiliated with, endorsed by, or sponsored by Elgato or Corsair. "Elgato" and "Game Capture HD60 X" are trademarks of Corsair Memory, Inc., used solely to identify hardware compatibility.*

---

🌸 Made with 💖 by [Elsa Ballerina](https://elsaballerina.github.io/) 🌸
