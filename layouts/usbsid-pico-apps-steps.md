# USBSID-Pico apps with steps: Launchpad Mini mk1 layout

Three pages: switch = firmware single buttons (toggles, selects, one-shot triggers), steps = firmware -/+ pairs (continuous CCs and enums), apps = SID SYNTH and Cynthcart. MIDI channel 1 base. top.0/1/2 switch pages. Needs CoreFW protocol 3 (cc_step); the upload gate refuses protocol < 3.
While a C64 app runs, firmware forwards every CC except 117-119 to the app. Switch and steps page CCs act on the firmware only with no app running.

## Legend

- T = toggle: press sends 127, press again sends 0.
- (1x) = one-shot trigger: every press sends CC value 127 once, nothing on release (see One-shot trigger).
- (+8), (-8) etc. = cc_step button: press moves the stored value of that CC by the signed step and sends it (see Step buttons).
- Ch +/-: shift output channel of all note/cc/program buttons by 1, wrap 16 -> 1.
- Prog +/-: send Program Change current +/-1 per channel, wrap 0..max (default 127).
- top.4 long hold: CoreFW setup. top.4 stays empty on every page.
- Page button marked * is the active page. R0..R7 = grid rows, top to bottom. Side column: side.R for that row. Global buttons (top.0/1/2, side.1 to side.7) are on every page.
- First table row = top buttons. Grid rows R0..R7 follow in order, then the Side cell is side.R.

## Page map

| Page | Button | Role |
|---|---|---|
| switch | grid R0-R3 | 29 toggles (waveform bits, filter mode and routing, SID and voice select, FM OPL, Unison, Arp on, Auto gate, Velocity mode, SID poly) and 3 one-shots (Mono, Poly, Notes off). R4-R7 empty |
| steps | grid R0-R5 | 23 -/+ pairs: 16 continuous CCs (step 8) and 7 enums (bucket sized steps). R2 cols 6-7 free, R6-R7 empty |
| apps | grid R0-R4, top.3, top.5, top.6, side.0 | SID SYNTH |
| apps | grid R5-R7 | Cynthcart |
| global | top.0 | Page switch |
| global | top.1 | Page steps |
| global | top.2 | Page apps |
| global | side.1 / side.2 | Ch + / Ch - |
| global | side.3 / side.4 | Prog + / Prog - |
| global | side.5 / side.6 / side.7 | CC 117 App start / CC 118 App stop / CC 119 App restart (one-shot each, channel 1) |
| none | top.4, top.7 | Empty on every page. top.7 was CC 64 in usbsid-pico-apps.toml: no handler in firmware, SID SYNTH or Cynthcart |

## Step buttons (cc_step)

Pairs sit side by side: left button is minus (step down, min), right button is plus (step up, max).

- The device keeps one value per CC. It starts at 0.
- Press adds the signed step to the stored value, clamps to the limit (min for minus, max for plus), then sends the result as a CC value on press.
- No wrap: minus at 0 stays 0, plus at 127 stays 127. At a limit the press still re-sends the clamped value.
- Send on press only. Release sends nothing.
- LED: bright while the button can still step, dim (off_color) at its limit.
- The value table follows incoming CC: when the Launchpad receives a CC for a stepped controller, the stored value is synced to it. A press then steps from the real value instead of the last pressed one.
- Step size is limited to -63..63. A +127 step is not possible. The default step is cc_step_size = 8 (behavior section).
- Both pairs of a CC that appears on two pages (for example 73, 75, 70, 72, 74, 71, 76, 77) use the same stored value.

## One-shot trigger

Mono, Poly, Notes off, App start, App stop and App restart are cc_step with step = -1, min = 127. The stored value always clamps up to 127. Every press sends CC value 127 and nothing is sent on release. This avoids the second fire a toggle or momentary button causes (127 on press, 0 on release): the firmware handlers for 126, 127 and 123 and the app reset 119 run on any value, and a release 0 would trigger them twice. The LED sits at its limit and shows the dim off_color after the first press.

## Enum step sizes

Small enums use buckets of the 0-127 CC range. Each step size moves one bucket per press.

| CC | Control | Buckets | Plus / minus | Values visited going up from 0 |
|---|---|---|---|---|
| 102 | LFO1 wave | 4: TRI 0-42, SAW 43-84, SQUARE 85-126, S&H 127 | +43 / -42 | 0, 43, 86, 127 |
| 89 | LFO2 wave | same as 102 | +43 / -42 | 0, 43, 86, 127 |
| 103 | LFO1 dest | 3: PITCH 0-63, PWM 64-126, CUTOFF 127 | +63 / -63 | 0, 63, 126, 127 |
| 90 | LFO2 dest | same as 103 | +63 / -63 | 0, 63, 126, 127 |
| 113 | Arp mode | 6: 0-21, 22-42, 43-63, 64-84, 85-106, 107-127 | +22 / -22 | 0, 22, 44, 66, 88, 110, 127 |
| 115 | Arp oct | 4: 0-42, 43-84, 85-126, 127 | +43 / -42 | 0, 43, 86, 127 |
| 116 | Arp table | 16 slots of 8 | +8 / -8 | 0, 8, ... 120, 127 (slot 15 twice) |
| 85 | SS Flt mode | 4, width 32 | +32 / -32 | 0, 32, 64, 96, 127 |
| 28 | SS Wave | 8, width 16 | +16 / -16 | 0, 16, ... 112, 127 |
| 22 | SS Mode | 7, width 19 | +19 / -19 | 0, 19, ... 114, 127 |
| 3 | Cy FX mode | 8, width 16 | +16 / -16 | 0, 16, ... 112, 127 |
| 2 | Cy Mode | 16, width 8 | +8 / -8 | 0, 8, ... 120, 127 |
| 13 | Cy Osc all | 4, width 8, wraps every 32 | +8 / -8, max 31 | 0, 8, 16, 24, 31 |
| 14 | Cy Trem/V2 wv | 4, width 8, wraps every 32 | +8 / -8 | full 0-127, waveform wraps |
| 0 | Cy Reso | high nibble only, 8 effective steps | +16 / -16 | 0, 16, ... 112, 127 |

All other pairs use step 8. Params that resolve to 16 levels in the firmware or app (Attack, Decay, Sustain, Release, Reso, Volume) move one level per press at step 8.

## Page switch: firmware single buttons (no app running)

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page switch * | Page steps | Page apps | - | - | - | - | - | - |
| CC 20<br>Noise (T) | CC 21<br>Pulse (T) | CC 22<br>Saw (T) | CC 23<br>Triangle (T) | CC 24<br>Test (T) | CC 25<br>Ring mod (T) | CC 26<br>Sync (T) | CC 27<br>Gate (T) | - |
| CC 80<br>LP (T) | CC 81<br>BP (T) | CC 82<br>HP (T) | CC 83<br>Voice3 off (T) | CC 16<br>Filter V1 (T) | CC 17<br>Filter V2 (T) | CC 18<br>Filter V3 (T) | CC 19<br>Filter ext (T) | Ch + |
| CC 104<br>SID1 (T) | CC 105<br>SID2 (T) | CC 106<br>SID3 (T) | CC 107<br>SID4 (T) | CC 108<br>Voice1 (T) | CC 109<br>Voice2 (T) | CC 110<br>Voice3 (T) | CC 31<br>FM OPL (T) | Ch - |
| CC 93<br>Unison (T) | CC 112<br>Arp on (T) | CC 29<br>Auto gate (T) | CC 30<br>Velocity mode (T) | CC 111<br>SID poly (T) | CC 126<br>Mono (1x) | CC 127<br>Poly (1x) | CC 123<br>Notes off (1x) | Prog + |
| - | - | - | - | - | - | - | - | Prog - |
| - | - | - | - | - | - | - | - | CC 117<br>App start (1x) |
| - | - | - | - | - | - | - | - | CC 118<br>App stop (1x) |
| - | - | - | - | - | - | - | - | CC 119<br>App restart (1x) |

Toggles send 127 and 0. Firmware handle_bit_at treats 127 as set, 0 as clear and any value 1..126 as toggle, which makes 127/0 exact. CC 27 Gate acts on currently gated voices only. CC 104-110 SID and voice select: 127 selects, 0 clears the override, no radio group.

## Page steps: firmware -/+ pairs (no app running)

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page switch | Page steps * | Page apps | - | - | - | - | - | - |
| CC 73<br>Attack - (-8) | CC 73<br>Attack + (+8) | CC 75<br>Decay - (-8) | CC 75<br>Decay + (+8) | CC 70<br>Sustain - (-8) | CC 70<br>Sustain + (+8) | CC 72<br>Release - (-8) | CC 72<br>Release + (+8) | - |
| CC 74<br>Cutoff - (-8) | CC 74<br>Cutoff + (+8) | CC 71<br>Reso - (-8) | CC 71<br>Reso + (+8) | CC 1<br>PWM - (-8) | CC 1<br>PWM + (+8) | CC 28<br>Pitch - (-8) | CC 28<br>Pitch + (+8) | Ch + |
| CC 5<br>Porta time - (-8) | CC 5<br>Porta time + (+8) | CC 7<br>Volume - (-8) | CC 7<br>Volume + (+8) | CC 94<br>Detune - (-8) | CC 94<br>Detune + (+8) | - | - | Ch - |
| CC 76<br>LFO1 rate - (-8) | CC 76<br>LFO1 rate + (+8) | CC 77<br>LFO1 depth - (-8) | CC 77<br>LFO1 depth + (+8) | CC 14<br>LFO2 rate - (-8) | CC 14<br>LFO2 rate + (+8) | CC 15<br>LFO2 depth - (-8) | CC 15<br>LFO2 depth + (+8) | Prog + |
| CC 102<br>LFO1 wave - (-42) | CC 102<br>LFO1 wave + (+43) | CC 103<br>LFO1 dest - (-63) | CC 103<br>LFO1 dest + (+63) | CC 89<br>LFO2 wave - (-42) | CC 89<br>LFO2 wave + (+43) | CC 90<br>LFO2 dest - (-63) | CC 90<br>LFO2 dest + (+63) | Prog - |
| CC 114<br>Arp rate - (-8) | CC 114<br>Arp rate + (+8) | CC 113<br>Arp mode - (-22) | CC 113<br>Arp mode + (+22) | CC 115<br>Arp oct - (-42) | CC 115<br>Arp oct + (+43) | CC 116<br>Arp table - (-8) | CC 116<br>Arp table + (+8) | CC 117<br>App start (1x) |
| - | - | - | - | - | - | - | - | CC 118<br>App stop (1x) |
| - | - | - | - | - | - | - | - | CC 119<br>App restart (1x) |

R0 envelope, R1 filter and voice, R2 porta, volume, unison detune (cols 6-7 free), R3 LFO rates and depths, R4 LFO enums, R5 arp. Replaces the 0/127-only toggles of usbsid-pico-apps.toml for continuous parameters. CC 28 Pitch acts on currently gated voices only. CC 114 Arp rate changes meaning with MIDI clock (8 divisions).

## Page apps: SID SYNTH (rows 0-4, top.3, top.5, top.6, side.0) and Cynthcart (rows 5-7)

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page switch | Page steps | Page apps * | CC 30<br>Porta (T) | - | CC 23<br>Arp dir (T) | CC 87<br>Env retrig (T) | - | - |
| CC 73<br>Attack - (-8) | CC 73<br>Attack + (+8) | CC 75<br>Decay - (-8) | CC 75<br>Decay + (+8) | CC 70<br>Sustain - (-8) | CC 70<br>Sustain + (+8) | CC 72<br>Release - (-8) | CC 72<br>Release + (+8) | CC 86<br>Flt retrig (T) |
| CC 74<br>Cutoff - (-8) | CC 74<br>Cutoff + (+8) | CC 71<br>Reso - (-8) | CC 71<br>Reso + (+8) | CC 85<br>Flt mode - (-32) | CC 85<br>Flt mode + (+32) | CC 82<br>Flt rate (T) | CC 83<br>Flt cycle (T) | Ch + |
| CC 102<br>Width - (-8) | CC 102<br>Width + (+8) | CC 28<br>Wave - (-16) | CC 28<br>Wave + (+16) | CC 22<br>Mode - (-19) | CC 22<br>Mode + (+19) | CC 31<br>Speed - (-8) | CC 31<br>Speed + (+8) | Ch - |
| CC 76<br>Vib rate - (-8) | CC 76<br>Vib rate + (+8) | CC 77<br>Vib depth - (-8) | CC 77<br>Vib depth + (+8) | CC 78<br>Vib delay (T) | CC 79<br>Vib type (T) | CC 80<br>Vib retrig (T) | CC 81<br>Vib on (T) | Prog + |
| CC 103<br>PWM rate (T) | CC 104<br>PWM depth (T) | CC 105<br>PWM cycle (T) | CC 106<br>PWM retrig (T) | CC 107<br>PWM on (T) | CC 25<br>Ring (T) | CC 26<br>Sync (T) | CC 27<br>Click (T) | Prog - |
| CC 1<br>Cut/Mod - (-8) | CC 1<br>Cut/Mod + (+8) | CC 0<br>Reso - (-16) | CC 0<br>Reso + (+16) | CC 4<br>Attack - (-8) | CC 4<br>Attack + (+8) | CC 5<br>Release - (-8) | CC 5<br>Release + (+8) | CC 117<br>App start (1x) |
| CC 6<br>Pulse width - (-8) | CC 6<br>Pulse width + (+8) | CC 7<br>Volume - (-8) | CC 7<br>Volume + (+8) | CC 2<br>Mode - (-8) | CC 2<br>Mode + (+8) | CC 3<br>FX mode - (-16) | CC 3<br>FX mode + (+16) | CC 118<br>App stop (1x) |
| CC 13<br>Osc all - (-8) | CC 13<br>Osc all + (+8) | CC 14<br>Trem/V2 wv - (-8) | CC 14<br>Trem/V2 wv + (+8) | CC 15<br>Trem on/V3 (T) | CC 8<br>Trem depth (T) | CC 9<br>Trem speed (T) | CC 123<br>Notes off (1x) | CC 119<br>App restart (1x) |

Page slots: 68 (64 grid + top.3, top.5, top.6, side.0), 78 with the globals. Cynthcart masks CC with $EF (bit 4 cleared). CC 16-31 alias CC 0-15 while it runs. The apps page sends the direct numbers, which avoids the aliasing.

## Known quirks

- LFO dest first press: from the initial value 0, + sends 63. 63 is still PITCH (bucket 0-63), and the first + press changes nothing audible. The second press sends 126 (PWM), the third 127 (CUTOFF). The same applies after a - press back to 0. Applies to CC 103 and CC 90.
- 4-bucket enums use +43 / -42 (LFO wave 102/89, Arp oct 115). Plus lands on 0, 43, 86, 127. Minus from 127 lands on 85, 43, 1, 0, which is the same bucket sequence but different values.
- 13 app controls are single toggles (127/0). Their parameters are not switches. They reach only the minimum and the maximum bucket, never the middle values. SID SYNTH: Flt rate (82), Flt cycle (83), Vib delay (78), Vib type (79), PWM rate (103), PWM depth (104), PWM cycle (105), PWM retrig (106), Arp dir (23), Env retrig (87), Flt retrig (86). Cynthcart: Trem depth (8), Trem speed (9). The SID SYNTH switches (Vib on 81, Vib retrig 80, PWM on 107, Ring 25, Sync 26, Click 27, Porta 30, Trem on 15) work fully as toggles.
- CC 64 unused: no handler in firmware, SID SYNTH or Cynthcart. top.7 is empty on every page.
- CC 120 (All Sound Off) and CC 121 (Reset All Controllers) are dropped. The firmware runs all_notes_off for 120, 121 and 123 identically (121 does not reset controllers). Only CC 123 Notes off is kept (switch R3.7 and apps R7.7).
- CC 1, 14 and 15 are shared between SID SYNTH and Cynthcart. One button each, labelled with both: CC 1 Cut/Mod (SS mod wheel, Cy cutoff), CC 14 Trem/V2 wv pair (SS tremolo rate, Cy voice 2 waveform), CC 15 Trem on/V3 toggle (SS tremolo on, Cy voice 3 waveform).

## Global buttons (all pages)

| Button | Action | Mode |
|---|---|---|
| top.0 | Page switch | - |
| top.1 | Page steps | - |
| top.2 | Page apps | - |
| side.1 | Ch + (channel step +1) | step |
| side.2 | Ch - (channel step -1) | step |
| side.3 | Prog + (program step +1) | step |
| side.4 | Prog - (program step -1) | step |
| side.5 | CC 117 App start | one-shot |
| side.6 | CC 118 App stop | one-shot |
| side.7 | CC 119 App restart | one-shot |

## Upload

```
launchpad-remap upload -c usbsid-pico-apps-steps.toml
```

Source: usbsid-pico-apps-steps.toml (same directory). Requires CoreFW protocol 3.
