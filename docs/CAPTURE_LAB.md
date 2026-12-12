# Capture Compatibility Lab

A research demo of the Windows function `SetWindowDisplayAffinity`. It runs as its own program,
changes only its own demonstration window, and is not connected to the ExamPilot assistant.

Run it with `python -m capture_lab` or `ExamPilotCaptureLab.exe`.

## Modes

| Mode | Value | Documented intent |
|---|---|---|
| `WDA_NONE` | 0x00 | No restriction |
| `WDA_MONITOR` | 0x01 | Content is displayed only on a monitor; elsewhere the window appears with no content |
| `WDA_EXCLUDEFROMCAPTURE` | 0x11 | Window is displayed only on a monitor and omitted elsewhere (Windows 10 2004+) |

## Experiment

1. Apply a mode.
2. Run the self-capture test.
3. Try other capture methods: Print Screen, Snipping Tool, Xbox Game Bar, OBS (each capture
   source type), a meeting app screen share, Remote Desktop.
4. Record the results below. Do not assume one tool's result applies to another.

| Windows build | Mode | Capture method | What was captured |
|---|---|---|---|
| | | | |

## Limitations

- Microsoft documents this as **not** a security or DRM feature, with no guarantee that
  content is protected.
- A phone or camera pointed at the screen, or a hardware HDMI capture device, sees everything.
- It depends on desktop composition (DWM); remote sessions, drivers and virtual machines vary.
- A process can only change the affinity of its own windows.
- It hides nothing else: the process, taskbar entry, files and network traffic stay visible.
- Software with enough privilege can detect or get around it.

## Out of scope

This project does not provide covert exam assistance, process concealment or proctoring
bypass, and the assistant window never changes its display affinity.

## Reference

Microsoft Learn: "SetWindowDisplayAffinity function (winuser.h)".
