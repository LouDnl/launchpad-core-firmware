# Button layouts

Remap layouts for the Launchpad Mini mk1 running CoreFW.

- `launchpad-mini-mk1.toml`: general layout saved from the remap GUI for the Launchpad Mini mk1.
- `usbsid-pico-apps.toml`: USBSID-Pico layout with 3 pages (firmware MIDI CCs, SID SYNTH, Cynthcart). Documented in `usbsid-pico-apps.md`.
- `usbsid-pico-apps-steps.toml`: step-button variant of the same pages (paired -/+ buttons). Documented in `usbsid-pico-apps-steps.md`.
- `render.py`: renders PNG previews of `usbsid-pico-apps-steps.toml` (needs Pillow). Output lands next to the script.

Load a layout with the remap tool (see `tools/remap/`):

```shell
launchpad-remap upload -c layouts/usbsid-pico-apps.toml
```
