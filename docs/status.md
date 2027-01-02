# What works today

What has been used on real hardware, and what has only passed its tests. Other
pages link here instead of saying it again. Change this page when you try
something; a claim of real use needs the hardware and the date.

- **Used**: it ran on the real thing, named in the last column.
- **Tested in software**: its tests pass, on a computer, with rendered pictures
  or stand-ins for the hardware. Nobody has a record of using it.
- **Not built**: it does not exist yet, or must not be built yet.

## Guns

| Gun | State | Record |
| --- | --- | --- |
| ESP32-CAM | Used | AI-Thinker board with 2 MB PSRAM, on Linux with KDE Plasma, on-screen markers, November 2026. 1024x768 at about 12.5 frames a second, 140 to 220 ms from picture to report. Aim and trigger worked, as did setup mode, finding the server, updating over Wi-Fi, and going back from a firmware that does not start |
| ESP32-CAM side buttons | Tested in software | Needs firmware 0.2.0 |
| Phone | Used in part | September 2026: on-screen tags found at playing distance and up close. No record of the phone, its frame rate or its delay. The picture size, rate and exposure it starts with are guesses |
| Raspberry Pi gun, both outputs | Tested in software | Never run on a Pi. [Its guide](../deploy/pi/README.md#what-only-a-pi-can-confirm) lists what to check |
| Bare hand, no gun | Tested in software | [An experiment](../experiments/hand/README.md) |
| Gun with coloured balls | Tested in software | [An experiment](../experiments/balls/README.md) |

## Markers and the cursor

| Part | State | Record |
| --- | --- | --- |
| On-screen markers, Linux | Used | X11, September 2026; KDE Plasma on Wayland with the ESP32-CAM, November 2026 |
| On-screen markers, Windows | Tested in software | Never run there |
| On-screen markers, macOS and GNOME on Wayland | Not built | GNOME does not allow it |
| Markers inside a Vulkan game | Used in part | Drawn in the `vkcube` test program, September 2026. No record of aiming in a game |
| Printed markers | Tested in software | On rendered pictures. No printed tag has been measured |
| Cursor on Linux | Used | As for the ESP32-CAM |
| Cursor on Windows and macOS | Tested in software | Against stand-ins for the system's calls |
| Zeroing, lens calibration | Tested in software | |

## Cases

| Case | State | Record |
| --- | --- | --- |
| [Small gun](../hardware/case/small-gun.md) | Tested in software | Every build step is checked on the model. Not printed yet |
| [Modular gun](../hardware/case/modular-gun.md) | Not built | Do not print or wire it yet: it has known faults |

## What may come

Nothing here is promised.

- **A tool that measures printed markers**, so that their places need no ruler.
- **Aim from one or two tags**, by working out the camera's position from a
  tag's known size.
- **Zeroing without a phone.**
- **A wired gun on an ESP32-S3**, which can be a USB mouse itself. The
  ESP32-CAM's chip cannot. A board with its own camera could do both.
- **A motion sensor**, to bridge the moments when a fast swing blurs the tags.
- **Recoil.** The modular case has room for a solenoid or a motor, but no
  software drives one.
