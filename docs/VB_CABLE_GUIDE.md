# Windows & VB-CABLE Installation Guide

## 1. Install VB-CABLE (Free Virtual Audio Driver)
1. Download VB-CABLE from VB-Audio's official website (`https://vb-audio.com/Cable/`).
2. Extract the ZIP archive completely.
3. Right-click `VBCABLE_Setup_x64.exe` → **Run as administrator**.
4. Click **Install Driver**, then **reboot Windows**.

## 2. Verify Windows Sound Settings
1. Open **Settings → System → Sound**.
2. Keep your **physical microphone** as Windows default recording device.
3. Keep your **wired headphones** as Windows default playback device. (Do **not** set `CABLE Input` as your Windows default speaker.)
4. Run `python scripts/check_audio_devices.py` to confirm `vb_cable_detected: true` and `wasapi_available: true`.

## 3. Configure LinguaBridge AI → Audio Devices
- **Physical Microphone:** Your headset/desk mic.
- **Virtual Microphone Output:** `CABLE Input (VB-Audio Virtual Cable)`.
- **Incoming Loopback:** Loopback matching your wired headphones.
- **Private Headphones Output:** Your wired headphones.
