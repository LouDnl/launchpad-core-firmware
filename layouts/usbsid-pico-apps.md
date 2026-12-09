# USBSID-Pico apps: Launchpad Mini mk1 layout

Three pages: main = USBSID-Pico firmware MIDI CCs, drums = SID SYNTH app, keys = Cynthcart app. MIDI channel 1 base. top.0/1/2 switch pages.
While a C64 app runs, firmware forwards every CC except 117-119 to the app. Main page CCs act only with no app running.

## Legend

- T = toggle: press sends 127, press again sends 0.
- M = momentary: press sends 127, release sends 0.
- Ch +/-: shift output channel of all note/cc/program buttons by 1, wrap 16 -> 1.
- Prog +/-: send Program Change current +/-1 per channel, wrap 0..max (default 127).
- Step button LED: dim at 0, lit otherwise.
- top.4 long hold: CoreFW setup.
- Page button marked * is the active page. R0..R7 = grid rows, top to bottom. Side column: side.R for that row. Global buttons (top.*, side.*) are on every page.

## Page main: USBSID-Pico firmware MIDI CCs (no app running)

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page main * | Page drums | Page keys | - | - | - | - | CC 64<br>unhandled (T) | - |
| CC 20<br>Noise (T) | CC 21<br>Pulse (T) | CC 22<br>Saw (T) | CC 23<br>Triangle (T) | CC 24<br>Test (T) | CC 25<br>Ring mod (T) | CC 26<br>Sync (T) | CC 27<br>Gate (T) | - |
| CC 73<br>Attack (T) | CC 75<br>Decay (T) | CC 70<br>Sustain (T) | CC 72<br>Release (T) | CC 1<br>PWM (T) | CC 28<br>Pitch (T) | CC 5<br>Porta time (T) | CC 7<br>Volume (T) | Ch + |
| CC 74<br>Cutoff (T) | CC 71<br>Resonance (T) | CC 80<br>LP (T) | CC 81<br>BP (T) | CC 82<br>HP (T) | CC 83<br>Voice3 off (T) | - | - | Ch - |
| CC 16<br>Filter V1 (T) | CC 17<br>Filter V2 (T) | CC 18<br>Filter V3 (T) | CC 19<br>Filter ext (T) | CC 93<br>Unison (T) | CC 94<br>Detune (T) | - | - | Prog + |
| CC 102<br>LFO1 wave (T) | CC 76<br>LFO1 rate (T) | CC 77<br>LFO1 depth (T) | CC 103<br>LFO1 dest (T) | CC 89<br>LFO2 wave (T) | CC 14<br>LFO2 rate (T) | CC 15<br>LFO2 depth (T) | CC 90<br>LFO2 dest (T) | Prog - |
| CC 112<br>Arp on (T) | CC 113<br>Arp mode (T) | CC 114<br>Arp rate (T) | CC 115<br>Arp oct (T) | CC 116<br>Arp table (T) | CC 29<br>Auto gate (T) | CC 30<br>Velocity mode (T) | CC 111<br>SID poly (T) | CC 117<br>App start (M) |
| CC 104<br>SID1 (T) | CC 105<br>SID2 (T) | CC 106<br>SID3 (T) | CC 107<br>SID4 (T) | CC 108<br>Voice1 (T) | CC 109<br>Voice2 (T) | CC 110<br>Voice3 (T) | CC 31<br>FM OPL (T) | CC 118<br>App stop (M) |
| CC 126<br>Mono (M) | CC 127<br>Poly (M) | - | - | - | CC 121<br>All notes off (M) | CC 120<br>Sound off (M) | CC 123<br>Notes off (M) | CC 119<br>App restart (M) |

First table row = top buttons. Grid rows R0..R7 follow in order, then the Side cell is side.R.

Main page: continuous params (envelope, filter, LFO, volume, etc.) are sent as 0/127 only.

| CC | Name | Mode | Group |
|---|---|---|---|
| 20 | Noise | T | R0 oscillator/waveform bits |
| 21 | Pulse | T | R0 oscillator/waveform bits |
| 22 | Saw | T | R0 oscillator/waveform bits |
| 23 | Triangle | T | R0 oscillator/waveform bits |
| 24 | Test | T | R0 oscillator/waveform bits |
| 25 | Ring mod | T | R0 oscillator/waveform bits |
| 26 | Sync | T | R0 oscillator/waveform bits |
| 27 | Gate | T | R0 oscillator/waveform bits |
| 73 | Attack | T | R1 envelope/voice |
| 75 | Decay | T | R1 envelope/voice |
| 70 | Sustain | T | R1 envelope/voice |
| 72 | Release | T | R1 envelope/voice |
| 1 | PWM | T | R1 envelope/voice |
| 28 | Pitch | T | R1 envelope/voice |
| 5 | Porta time | T | R1 envelope/voice |
| 7 | Volume | T | R1 envelope/voice |
| 74 | Cutoff | T | R2 filter |
| 71 | Resonance | T | R2 filter |
| 80 | LP | T | R2 filter |
| 81 | BP | T | R2 filter |
| 82 | HP | T | R2 filter |
| 83 | Voice3 off | T | R2 filter |
| 16 | Filter V1 | T | R3 filter routing/unison |
| 17 | Filter V2 | T | R3 filter routing/unison |
| 18 | Filter V3 | T | R3 filter routing/unison |
| 19 | Filter ext | T | R3 filter routing/unison |
| 93 | Unison | T | R3 filter routing/unison |
| 94 | Detune | T | R3 filter routing/unison |
| 102 | LFO1 wave | T | R4 LFO |
| 76 | LFO1 rate | T | R4 LFO |
| 77 | LFO1 depth | T | R4 LFO |
| 103 | LFO1 dest | T | R4 LFO |
| 89 | LFO2 wave | T | R4 LFO |
| 14 | LFO2 rate | T | R4 LFO |
| 15 | LFO2 depth | T | R4 LFO |
| 90 | LFO2 dest | T | R4 LFO |
| 112 | Arp on | T | R5 arp/misc |
| 113 | Arp mode | T | R5 arp/misc |
| 114 | Arp rate | T | R5 arp/misc |
| 115 | Arp oct | T | R5 arp/misc |
| 116 | Arp table | T | R5 arp/misc |
| 29 | Auto gate | T | R5 arp/misc |
| 30 | Velocity mode | T | R5 arp/misc |
| 111 | SID poly | T | R5 arp/misc |
| 104 | SID1 | T | R6 SID/voice select |
| 105 | SID2 | T | R6 SID/voice select |
| 106 | SID3 | T | R6 SID/voice select |
| 107 | SID4 | T | R6 SID/voice select |
| 108 | Voice1 | T | R6 SID/voice select |
| 109 | Voice2 | T | R6 SID/voice select |
| 110 | Voice3 | T | R6 SID/voice select |
| 31 | FM OPL | T | R6 SID/voice select |
| 126 | Mono | M | R7 reset/notes |
| 127 | Poly | M | R7 reset/notes |
| 121 | All notes off | M | R7 reset/notes |
| 120 | Sound off | M | R7 reset/notes |
| 123 | Notes off | M | R7 reset/notes |

## Page drums: SID SYNTH app

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page main | Page drums * | Page keys | - | - | - | - | CC 64<br>unhandled (T) | - |
| CC 28<br>Wave (T) | CC 102<br>Width (T) | CC 25<br>Ring (T) | CC 26<br>Sync (T) | CC 27<br>Click (T) | CC 22<br>Mode (T) | CC 23<br>Arp dir (T) | CC 31<br>Speed (T) | - |
| CC 73<br>Attack (T) | CC 75<br>Decay (T) | CC 70<br>Sustain (T) | CC 72<br>Release (T) | CC 87<br>Env retrig (T) | CC 30<br>Porta (T) | - | - | Ch + |
| CC 74<br>Cutoff (T) | CC 71<br>Reso (T) | CC 85<br>Flt mode (T) | CC 82<br>Flt rate (T) | CC 83<br>Flt cycle (T) | CC 86<br>Flt retrig (T) | - | - | Ch - |
| CC 81<br>Vib on (T) | CC 76<br>Vib rate (T) | CC 77<br>Vib depth (T) | CC 78<br>Vib delay (T) | CC 79<br>Vib type (T) | CC 80<br>Vib retrig (T) | CC 1<br>Mod wheel (T) | - | Prog + |
| CC 107<br>PWM on (T) | CC 103<br>PWM rate (T) | CC 104<br>PWM depth (T) | CC 105<br>PWM cycle (T) | CC 106<br>PWM retrig (T) | - | - | - | Prog - |
| CC 15<br>Trem on (T) | CC 14<br>Trem rate (T) | - | - | - | - | - | - | CC 117<br>App start (M) |
| - | - | - | - | - | - | - | - | CC 118<br>App stop (M) |
| - | - | - | - | - | - | - | - | CC 119<br>App restart (M) |

First table row = top buttons. Grid rows R0..R7 follow in order, then the Side cell is side.R.

Drums page: CC 22 is shared by mode, octplus and arpplus.

| CC | Name | Mode | Group |
|---|---|---|---|
| 28 | Wave | T | R0 oscillator |
| 102 | Width | T | R0 oscillator |
| 25 | Ring | T | R0 oscillator |
| 26 | Sync | T | R0 oscillator |
| 27 | Click | T | R0 oscillator |
| 22 | Mode | T | R0 oscillator |
| 23 | Arp dir | T | R0 oscillator |
| 31 | Speed | T | R0 oscillator |
| 73 | Attack | T | R1 envelope/portamento |
| 75 | Decay | T | R1 envelope/portamento |
| 70 | Sustain | T | R1 envelope/portamento |
| 72 | Release | T | R1 envelope/portamento |
| 87 | Env retrig | T | R1 envelope/portamento |
| 30 | Porta | T | R1 envelope/portamento |
| 74 | Cutoff | T | R2 filter |
| 71 | Reso | T | R2 filter |
| 85 | Flt mode | T | R2 filter |
| 82 | Flt rate | T | R2 filter |
| 83 | Flt cycle | T | R2 filter |
| 86 | Flt retrig | T | R2 filter |
| 81 | Vib on | T | R3 vibrato |
| 76 | Vib rate | T | R3 vibrato |
| 77 | Vib depth | T | R3 vibrato |
| 78 | Vib delay | T | R3 vibrato |
| 79 | Vib type | T | R3 vibrato |
| 80 | Vib retrig | T | R3 vibrato |
| 1 | Mod wheel | T | R3 vibrato |
| 107 | PWM on | T | R4 PWM |
| 103 | PWM rate | T | R4 PWM |
| 104 | PWM depth | T | R4 PWM |
| 105 | PWM cycle | T | R4 PWM |
| 106 | PWM retrig | T | R4 PWM |
| 15 | Trem on | T | R5 tremolo |
| 14 | Trem rate | T | R5 tremolo |

## Page keys: Cynthcart app

| top.0 | top.1 | top.2 | top.3 | top.4 | top.5 | top.6 | top.7 | Side |
|---|---|---|---|---|---|---|---|---|
| Page main | Page drums | Page keys * | - | - | - | - | CC 64<br>unhandled (T) | - |
| CC 7<br>Volume (T) | CC 2<br>Mode (T) | CC 3<br>FX mode (T) | - | - | - | - | - | - |
| CC 1<br>Cutoff (T) | CC 0<br>Resonance (T) | - | - | - | - | - | - | Ch + |
| CC 4<br>Attack (T) | CC 5<br>Release (T) | CC 6<br>Pulse width (T) | - | - | - | - | - | Ch - |
| CC 8<br>Trem depth (T) | CC 9<br>Trem speed (T) | - | - | - | - | - | - | Prog + |
| CC 13<br>Osc all (T) | CC 14<br>Osc 2 (T) | CC 15<br>Osc 3 (T) | - | - | - | - | - | Prog - |
| - | - | - | - | - | - | - | - | CC 117<br>App start (M) |
| - | - | - | - | - | - | - | - | CC 118<br>App stop (M) |
| - | - | - | - | - | - | - | - | CC 119<br>App restart (M) |

First table row = top buttons. Grid rows R0..R7 follow in order, then the Side cell is side.R.

Keys page: CC 10-12 are unused by Cynthcart.

| CC | Name | Mode | Group |
|---|---|---|---|
| 7 | Volume | T | R0 main |
| 2 | Mode | T | R0 main |
| 3 | FX mode | T | R0 main |
| 1 | Cutoff | T | R1 filter |
| 0 | Resonance | T | R1 filter |
| 4 | Attack | T | R2 envelope/pulse |
| 5 | Release | T | R2 envelope/pulse |
| 6 | Pulse width | T | R2 envelope/pulse |
| 8 | Trem depth | T | R3 tremolo |
| 9 | Trem speed | T | R3 tremolo |
| 13 | Osc all | T | R4 oscillators |
| 14 | Osc 2 | T | R4 oscillators |
| 15 | Osc 3 | T | R4 oscillators |

## Global buttons (all pages)

| Button | Action | Mode |
|---|---|---|
| top.0 | Page main | - |
| top.1 | Page drums | - |
| top.2 | Page keys | - |
| top.7 | CC 64 (unhandled by firmware) | T |
| side.1 | Ch + (channel step +1) | step |
| side.2 | Ch - (channel step -1) | step |
| side.3 | Prog + (program step +1) | step |
| side.4 | Prog - (program step -1) | step |
| side.5 | CC 117 App start | M |
| side.6 | CC 118 App stop | M |
| side.7 | CC 119 App restart | M |

## Upload

```
launchpad-remap upload -c usbsid-pico-apps.toml
```

Source: usbsid-pico-apps.toml (same directory).
