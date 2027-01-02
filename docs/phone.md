# Aim with a phone

Any phone with a modern browser and a rear camera works as the gun. It opens
a web page from your PC, sends its camera's picture, and shows a trigger
button. Nothing is installed on it.

First [set up the PC](pc-setup.md).

## Your first shot

### 1. Connect the phone

Browsers give a page the camera only over HTTPS, or from `localhost`. So
there are two ways in. Plain `http://192.168.1.20:7331` is not one of them:
the page opens, and says that it has no camera.

**By USB**, which is the quickest and has the least delay. With USB debugging
turned on in an Android phone, and `adb` on the PC:

    adb reverse tcp:7331 tcp:7331
    uv run boresight

Open `http://localhost:7331` on the phone. Nothing goes over the network, so
this needs no token, certificate or firewall rule. Repeat the `adb` command
whenever you plug the phone in again.

**By Wi-Fi**, which is how you would play. It needs the port
[open in the firewall](pc-setup.md#open-the-firewall):

    uv run boresight --host 0.0.0.0 --token-auto --tls

It prints the address to open, token included, and the same as a QR code
when the terminal is large enough:

    Open this on the phone:  https://192.168.1.20:7331/?token=xK3f...

The server made its own certificate, so the phone warns you once. Accept it.
`--no-qr` leaves the code out, for instance while you share your screen.

### 2. Start streaming

Tap **Start streaming** and allow the camera. You see its picture, and the
numbers below it begin to move.

### 3. Put up the markers

Tap **On-screen** in the Markers row. Eight black and white tags appear round
your screen. This needs the `overlay` extra, and the server running in your
desktop session. To print them instead, see [Markers](markers.md).

### 4. Aim and shoot

Point the phone at the screen. **Markers** counts the tags it sees, and the
cursor follows. Tap **Trigger** to click, or hold it to drag.

Run your game in a window or borderless. Exclusive fullscreen hides the tags.

### 5. Zero it

The cursor goes where the camera points, which is seldom exactly where the
phone or its gun points. Tap **Zero** and shoot at each target, as described
in [Zero the gun](settings.md#zero-the-gun).

## If it does not work

| What you see | What to do |
| --- | --- |
| The page does not open | The firewall or the network: see [Open the firewall](pc-setup.md#open-the-firewall) |
| The page opens and says it has no camera | The address is plain HTTP. Use `--tls`, or USB and `localhost` |
| The certificate warning comes back | The PC's address changed, so the server made a new certificate. Accept it again |
| **On-screen** gives an error | It says why. Usually the `overlay` extra is missing, the server runs outside the desktop, or the desktop cannot host it: see [Where it works](markers.md#where-it-works) |
| Markers stays at 0 | Step back until the tags are in view, and give the room some light. Printed tags need [matte paper](markers.md#print-and-place-them) |
| A taskbar covers a tag | Move the tags in with **+** in the Markers row |
| The cursor lands on the wrong monitor | Choose it under **Aim tuning**: see [Choose the display](settings.md#choose-the-display) |
| The cursor lags or shakes | See [Less lag or less shake](settings.md#less-lag-or-less-shake). Check **Round trip** first: if it is high, use 5 GHz Wi-Fi or USB |
| The cursor does nothing and **Cursor** says "another device" | Another gun has it. Pull your trigger to take it |

## The certificate

It is made once, in `.boresight/`, and used again. At each start the server
checks that it covers the PC's current address and is not within 30 days of
its end. Otherwise it makes a new one, and logs the old and new fingerprints.
Recent addresses stay covered, so moving between networks you know does not
replace it.

Give your own with `--certfile` and `--keyfile`. The server never checks or
replaces that one. Some browsers refuse the camera even after you accept the
warning for a self-made certificate; one they trust, or USB, avoids that.
