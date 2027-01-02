# Set up the PC

The phone and the ESP32-CAM both send their picture to a small server on
your PC, which works out where you aim and moves the mouse. This page gets
that server running. The Raspberry Pi gun needs none of it: it has
[its own guide](../deploy/pi/README.md).

## Install

You need [uv](https://docs.astral.sh/uv/), which fetches a suitable Python
by itself, and a checkout of this repository:

    git clone https://github.com/Akay7/Boresight
    cd Boresight
    uv sync --extra overlay

The `overlay` extra draws the markers on the screen. Leave it out if you
will only use printed ones.

On Linux, continue with the next section. Windows and macOS need no
special access, apart from one permission on macOS; see
[Windows and macOS](#windows-and-macos).

## Access to uinput

On Linux the server moves the cursor through `/dev/uinput`, which only root
may open by default. Grant it with a udev rule rather than running the
server as root. Put this in `/etc/udev/rules.d/60-uinput.rules`:

    KERNEL=="uinput", GROUP="input", MODE="0660"

Then join the group, load the rule, and log out and in again:

    sudo usermod -aG input $USER
    sudo udevadm control --reload-rules && sudo udevadm trigger

If the server still says that it could not open `/dev/uinput`, check that
the kernel module is loaded (`lsmod | grep uinput`) and that `groups` lists
`input`.

## Start the server

    uv run boresight

On its own this listens only on the PC itself, at
`http://127.0.0.1:7331`. That is enough for a phone connected by USB. Check
that it can move the cursor; this puts it in the middle of the screen:

    curl -X POST http://127.0.0.1:7331/cursor/move \
      -H 'Content-Type: application/json' \
      -d '{"x": 0.5, "y": 0.5}'

Start it in your desktop session if you want the markers on the screen, as
it has to reach the display to draw them.

To keep options from one start to the next, put them in
[the settings file](settings.md#the-settings-file). `uv run boresight --help`
lists them all.

## Let devices on your network reach it

A phone on Wi-Fi or an ESP32-CAM needs the server to listen on the network:

    uv run boresight --host 0.0.0.0 --token choose-your-own

The token is a password of your own (letters, digits and `- . _ ~`), and it
is required. What you are opening up moves your mouse and clicks, so without
a token the server refuses to start:

    refusing to bind 0.0.0.0: a token is required to serve a
    network-reachable address.

`--token-auto` makes up a new token on every start. That is handy for a
phone, which gets it in the address it opens, but not for an ESP32-CAM, which
stores it. How the token travels and is protected is under
[Access](protocol.md#access).

## Open the firewall

Most desktop Linux drops incoming connections. The server then starts
normally and prints its address, but the phone's browser times out and the
server logs nothing. To check, run this on the PC:

    ss -ltnp | grep 7331

If the server is listed and the device still cannot reach it, it is the
firewall, or the two are on different networks. Guest Wi-Fi often keeps
devices apart, and no firewall rule changes that.

**firewalld** (openSUSE, Fedora, RHEL). Find the zone your network is in
first: a rule added to another zone reports success and changes nothing.

    firewall-cmd --get-active-zones

Then open the port there, `home` in this example. This lasts until a reload
or reboot:

    sudo firewall-cmd --zone=home --add-port=7331/tcp

Once the device connects, keep the rule, limited to your own network. Use
your network's address; the rule is one argument on one line:

    sudo firewall-cmd --permanent --zone=home --add-rich-rule='rule family=ipv4 source address=192.168.1.0/24 port port=7331 protocol=tcp accept'
    sudo firewall-cmd --reload

To take it away again, give the same rule to `--remove-rich-rule`.

**ufw** (Ubuntu, Debian):

    sudo ufw allow from 192.168.1.0/24 to any port 7331 proto tcp

Use the port you gave `--port`, if you changed it.

## How a gun finds the server

While it listens on the network, the server announces itself by multicast
DNS as `_boresight._tcp`. An ESP32-CAM with no server address set looks for
that before each connection, so the PC's address may change. The
announcement never holds the token.

To see it, from the `avahi-utils` or `avahi-tools` package:

    avahi-browse -rt _boresight._tcp

    = wlp194s0 IPv4 Boresight on gaming-pc    _boresight._tcp    local
       hostname = [boresight-gaming-pc.local]
       address = [192.168.1.20]
       port = [7331]
       txt = ["v=1" "tls=0" "path=/ws/frames"]

The gun's question arrives on UDP port 5353. firewalld's `home` zone lets it
in. Another zone needs `sudo firewall-cmd --zone=<zone> --add-service=mdns`,
and ufw needs `sudo ufw allow from 192.168.1.0/24 to any port 5353 proto udp`.

`--no-announce` turns it off. Each gun then needs the address set.

## Windows and macOS

Both have their own way to move the cursor, and it is tested only against
stand-ins for the system's calls: see [Status](status.md).

- **macOS** asks for the Accessibility permission for the terminal (or the
  Python) that starts the server. Without it the server refuses to start and
  says where to grant it. Markers cannot be drawn on the screen there; use
  printed ones.
- **Windows** needs no permission. On-screen markers have not been tried.

## Next

- Aim with [a phone](phone.md) or [an ESP32-CAM](esp32-cam.md).
- Choose between [on-screen and printed markers](markers.md).
