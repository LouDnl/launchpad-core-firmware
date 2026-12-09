# launchpad-remap

Host tool for the Novation Launchpad mk1 / Launchpad Mini mk1 remap mode.

- Edit a button mapping in a Tk GUI or a TOML file.
- Upload the mapping to a Launchpad running the CoreFW remap firmware (stored in its flash).
- Or run the mapping on the host: a virtual MIDI port "Launchpad Remap" translates the raw
  device messages, drives LEDs and survives unplug and replug.

Every button (64 pads and 16 round buttons) can send a note, CC, program change or raw MIDI
bytes on any channel, momentary or toggle, with on and off LED colours. Pages (layers) are
switched by any button. Layouts fill all 64 pads at once. On the device, pages become banks
(up to 3), and the start page is bank 0.

## Install

```sh
uv tool install --editable tools/remap     # puts launchpad-remap in ~/.local/bin
launchpad-remap init                       # writes ~/.config/launchpad-remap/config.toml, never overwrites
```

Without installing, run from `tools/remap` with `uv run launchpad-remap <command>`.

## Commands

```sh
launchpad-remap init                 # write an example config
launchpad-remap gui [-c my.toml]     # config editor (launchpad-remap-gui is the same, standalone)
launchpad-remap upload [-c my.toml]  # store the config on the device (--dry-run, --port)
launchpad-remap monitor              # print button names (grid.R.C, top.N, side.N) as pressed
launchpad-remap leds                 # show the colour palette on the device
launchpad-remap check                # validate the config, list every mapping per page
launchpad-remap run                  # run the host remapper (-v before the command logs events)
launchpad-remap ports                # list MIDI ports
```

The default config is `~/.config/launchpad-remap/config.toml`. The example config documents
every option. After editing, run `check`, then restart `run` (or the service).

For host mode, use "Launchpad Remap" as MIDI input (and output for LED feedback) in the DAW.
Disable the raw "Launchpad Mini" port and any built-in Launchpad script in the DAW, otherwise
the DAW sees raw and remapped messages and the LED writes conflict.

## GUI

- The Launchpad is drawn per page, each button in its off colour with a ring in its on colour
  and a short label (`N 36 ch10`, `CC 64 ch1 T` for toggle, `→ keys` for a page switch).
- Select a button, edit it on the right, then Apply. "Apply to all pages" writes it as
  `[global]` on export. Invalid edits are refused with the reason.
- Pages: Add, Rename, Delete in the top bar. "Start page" is active at start-up.
- File > Import, Export, Save read and write the TOML config. Layouts in imported files are
  written out as individual buttons.
- Read from device loads the table stored on a CoreFW remap Launchpad. Upload to device writes
  the current config (asks first, verifies).

## Config cheat sheet

```toml
[global]                                   # on every page
"top.0" = { page = "main", color = "amber", off_color = "amber_low" }

[pages.main]
"grid.0.0" = { note = "C3" }                              # momentary note
"grid.0.1" = { cc = 21, mode = "toggle", color = "red" }  # toggle CC 127/0
"grid.0.2" = { program = 4, channel = 2 }
"grid.0.3" = { send = ["F0 7F 7F 06 02 F7"] }             # raw bytes (MMC play)
"side.0"   = { cc = 1, value = 100, off_value = 20 }

[pages.drums]
layout = { type = "notes", start = 36, row_step = 4, origin = "bottom-left", channel = 10 }
```

Note names use C4 = MIDI 60 by default. Set `behavior.middle_c_octave = 3` for the C3 = 60
convention used by Ableton and others.

## Run at login (systemd user service)

```sh
mkdir -p ~/.config/systemd/user
cp systemd/launchpad-remap.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now launchpad-remap
journalctl --user -u launchpad-remap -f        # logs
systemctl --user restart launchpad-remap       # after config edits
```

## Launchpad mk1 protocol

| What            | Message                                                   |
|-----------------|-----------------------------------------------------------|
| Grid pad R,C    | note `16*R + C`, vel 127 press / 0 release                |
| Right column R  | note `16*R + 8`                                           |
| Top row N       | CC `104 + N`, value 127 / 0                               |
| Set LED         | same address, velocity `16*green + red + 12` (0..3 each)  |
| Reset (all off) | `B0 00 00`                                                |
| All LEDs test   | `B0 00 7D` / `7E` / `7F` (low/mid/full)                   |

The mk1 has no sysex interface. The on-device remap table uses the CoreFW sysex protocol
documented in `src/launchpad_remap/device.py`.

## Limitations

- The mk1 pads are not velocity sensitive: `velocity` in the config is a fixed value.
- An unplug and replug faster than about 1 second may go unnoticed in host mode (the same ALSA
  port name comes back). Restart the service if the device stops responding.

## Tests

```sh
uv run pytest
```
