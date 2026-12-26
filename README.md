<p align="center">
  <a href="https://github.com/ewanc26/mathmusic/actions/workflows/ci.yml"><img src="https://github.com/ewanc26/mathmusic/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/ewanc26/mathmusic/releases/latest"><img src="https://img.shields.io/github/v/release/ewanc26/mathmusic?sort=semver" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/ewanc26/mathmusic?label=licence" alt="Licence"></a>
  <a href="https://github.com/sponsors/ewanc26"><img src="https://img.shields.io/github/sponsors/ewanc26?logo=githubsponsors&logoColor=white&label=sponsors" alt="Sponsor"></a>
</p>

# mathmusic

A DAW where everything is a graph. Music is arranged from mathematical curves: each clip plays a curve `y = f(x)`, read left to right as time, with its height mapped to pitch. Sounds, envelopes, automation and effects are formulas too, and every one of them is drawn as a graph while you edit it.

```bash
mathmusic serve            # opens the DAW at http://127.0.0.1:8765
```

## The DAW

- **Arrangement:** tracks of clips on a beat timeline in any time signature from 1/4 to 16/4. Drag clips to move them, including onto another track. Drag a clip's right edge to resize it, and double-click a lane to add one. Each lane shows its clips' curves, the track's rendered waveform, and its automation.
- **Audio clips:** import WAV, MP3, FLAC, OGG, AIFF or M4A with the Audio button, or drop a file onto a lane. Samples are converted to 44.1 kHz stereo and stored once, by content, in `~/.ewanc26/mathmusic/assets`. Audio clips can be moved, trimmed (start offset and length), split and mixed like any other clip, and faded in and out with a `fade_curve` formula of the fade position (0 to 1).
- **Recording:** **Rec** (or R) records from your microphone while the project plays, so you can play along. The take lands as an audio clip where recording started, on the selected track, or on a new Recording track if none is selected. The browser asks for microphone permission the first time, and decoding the take needs ffmpeg.
- **Clip editor:** the curve plotted against the scale's pitch lattice. Each horizontal line is a note, and each sample snaps to the nearest one. You set the expression, the x range, the number of notes, the start and length in beats, the rhythm, the swing (shuffle) amount, octave, range, gate and gain, invert, and an optional fixed y range.
- **Tracks:** a sound (waveform, instrument or your own formula), an envelope over each note, volume, pan, mute and solo. The waveform's single cycle and the envelope are both plotted.
- **Effects:** chains on every track and on the master: a waveshaper with a formula transfer curve, lowpass and highpass biquads, a peaking EQ, a compressor, a feedback delay in beats, and a Schroeder reverb. You can bypass and reorder them.
- **Automation:** gain and pan as formulas of the beat, plotted over the song, with presets for fades, tremolo, swells and auto-pan. Effect parameters can be automated too: press **ƒ** next to a filter cutoff or Q, a delay's feedback or mix, a reverb's mix, a shaper's mix, an EQ's frequency, gain or Q, or a compressor's threshold, and write it as a formula of the beat. For example, `300 + 2500*(0.5 + 0.5*sin(2*pi*x/16))` is a filter sweep.
- **Mixer:** channel strips with faders, pan, mute and solo, and level meters that follow the playhead. Any track can also send to a **bus** (effect return) track, which runs its own effects and automation on the sum of its sends before joining the master.
- **Transport:** play and pause, loop (drag on the ruler), a bar.beat position, follow-playhead, and zoom. A **metronome** (K) clicks on every beat and accents the first beat of each bar. The click is a decaying sine burst made with Web Audio, and it's never part of the render or the exports.
- **Editing:** undo and redo for every change, copy, paste, duplicate, split at the playhead, and delete. Keyboard shortcuts are listed under `?`.
- **Projects:** save and open by name, plus an automatic draft in the browser. Projects are stored as JSON in `~/.local/state/ewanc26/mathmusic/projects`, or in `$MATHMUSIC_HOME/projects` if that's set.
- **Export:** WAV, MP3 and MIDI. The MIDI file uses the same notes you hear, with General MIDI programs chosen to resemble each sound.
- **Publish:** upload the mix to plyr.fm. See below.

### Everything is a formula in x

| Where | What x means | Example |
| --- | --- | --- |
| Clip | runs across the clip from "x from" to "x to" | `sin(x)*exp(-x/8)` |
| Waveform | phase, one cycle from 0 to 1 | `sin(2*pi*x) + 0.3*sin(6*pi*x)` |
| Envelope | position in the note, 0 to 1 | `exp(-4*x)` |
| Gain automation | song position in beats; multiplies the volume | `min(1, x/8)` |
| Pan automation | song position in beats; added to the pan | `sin(2*pi*x/8)` |
| Effect parameter (ƒ) | song position in beats; clamped to the parameter's range | `400 + 300*sin(2*pi*x/8)` |
| Shaper effect | the audio sample value | `tanh(3*x)` |
| Fade curve | position in the fade, 0 (silent) to 1 (full) | `x^2` |

Formulas accept `+ - * / ^ %`, `x`, `pi`, `tau`, `e`, and functions such as `sin cos tan asin acos atan sinh cosh exp log log2 log10 sqrt abs floor ceil sign sinc tanh mod min max clip`. Anything else is rejected before evaluation. A formula that fails is reported on the clip, sound or effect that uses it, and the rest of the project still plays.

### How a clip becomes notes

- The curve is sampled at **notes** points across its x range. Each sample is one note, and together they fill the clip's length.
- The y value maps onto the project's **scale** across **range** octaves, starting from the root plus the clip's **octave**. By default the curve's own min and max span the range. A **fixed y range** gives the same y the same pitch in every clip.
- **Rhythm** `slope` gives steep parts of the curve shorter notes. **Gate** sets how much of each step sounds.
- Undefined points (`log(-1)`, division by zero) become rests.

### Sounds

- **Waveforms:** `sine`, `triangle`, `saw`, `square`, `pulse`.
- **Instruments:** each pairs a waveform with an envelope. `organ`, `clarinet` (odd harmonics), `brass`, `pluck`, `bell` (inharmonic partials), `fm`, `hollow`, `reed`.
- **Custom formula:** any periodic expression in `x`, up to 300 characters. It must be defined over the whole cycle.

`mathmusic instruments` prints every waveform and instrument with its formulas.

## Command line

```bash
mathmusic render ~/.local/state/ewanc26/mathmusic/projects/"My Song".json -o song.mp3   # render a saved project (.mp3, .wav or .mid)
mathmusic render song.json --stems out/           # one WAV per clip track, before the master chain
mathmusic "sin(x)" "x^2/8" --wave bell -o sketch.mp3                # quick sketch from expressions, no project
mathmusic instruments
mathmusic serve --port 9000 --no-browser
```

The sketch mode takes `--start`, `--end`, `--samples`, `--scale`, `--root` (a MIDI note), `--octaves`, `--bpm`, `--step`, `--pitch-range shared|per-voice`, `--rhythm`, `--wave`, `--plot`, and `--publish` with `--title`, `--album`, `--tags` and `--description`. Run `mathmusic --help` for the full list.

## Setup

Needs Python 3.10+, and ffmpeg for MP3 output and for importing formats other than WAV (`brew install ffmpeg`).

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e ".[plot,publish,dev]"
.venv/bin/mathmusic serve
```

The built interface ships inside the package (`src/mathmusic/web`), so running mathmusic doesn't need Node.

## Developing the interface

The UI is a SvelteKit app (Svelte 5 runes, TypeScript, Tailwind v4) in `frontend/`, managed with pnpm. It builds to a static single page in `src/mathmusic/web`.

```bash
cd frontend
pnpm install
pnpm dev        # Vite dev server with hot reload; proxies /api and /audio to mathmusic serve on :8765
pnpm check      # svelte-check (types and accessibility)
pnpm build      # writes the static app into ../src/mathmusic/web; commit the result
```

Run `.venv/bin/mathmusic serve --no-browser` alongside `pnpm dev`. Set `MATHMUSIC_API` to point the dev proxy at a different port.

The server listens only on 127.0.0.1. It refuses requests whose Host or Origin isn't the local address, so other websites can't use it to render, save or publish.

## HTTP API

The interface is a thin client over a small local JSON API. All responses are JSON unless noted.

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/status` | whether ffmpeg, plyrfm and a plyr.fm login are available |
| GET | `/api/catalogue` | waveforms, instruments, effects and scales for the menus |
| GET | `/api/project/default` | a small starter project |
| GET | `/api/projects` | list saved projects and the projects folder |
| GET | `/api/projects/{name}` | load one saved project |
| PUT | `/api/projects/{name}` | save a project |
| POST | `/api/project/render` | render a project; returns tracks, peaks, errors and an audio id |
| POST | `/api/project/midi` | the project as a Standard MIDI File (not JSON) |
| POST | `/api/plot` | sample any formula in x for a graph |
| POST | `/api/publish` | publish a rendered mix as a public track on plyr.fm |
| POST | `/api/assets` | import an audio file sent as `application/octet-stream` |
| GET | `/audio/{id}.wav`, `/audio/{id}.mp3` | stream a render, with byte-range support |

The older sketch endpoints (`POST /api/render`, `GET /api/instruments`) still exist but are not used by the UI.

## Publishing to plyr.fm

The Publish tab, or `--publish` in sketch mode, publishes the mix as an MP3 track on [plyr.fm](https://plyr.fm), which is music on AT Protocol. **Published tracks are public.**

It needs Python 3.11 or newer and the [`plyrfm`](https://pypi.org/project/plyrfm/) SDK (`uv pip install -e ".[publish]"`). Make an app password in your account's settings, then set both of these before starting mathmusic:

```bash
export PLYR_HANDLE="you.example.com"
export PLYR_APP_PASSWORD="xxxx-xxxx-xxxx-xxxx"
```

The audio and the track record are written to your own PDS, and plyr.fm picks them up from there. `PLYR_TOKEN` and developer tokens are no longer used. A `.env` file is not read.

mathmusic reports success only once plyr.fm has indexed the track. If it says the record was written but not indexed, or that the upload was interrupted, check plyr.fm before trying again, or you may publish it twice. The running server refuses to publish the same audio again; the command line can't remember that between runs.

## Tests

```bash
.venv/bin/python -m pytest          # engine, effects, MIDI, samples and the HTTP API, including checks on the rendered audio
cd frontend && pnpm check           # the interface's types
```

## Support

If you enjoy mathmusic, you can help keep it going:

- Ko-fi: https://ko-fi.com/ewancroft
- GitHub Sponsors: https://github.com/sponsors/ewanc26
- Liberapay: https://liberapay.com/ewanc26/

## Licence

AGPL-3.0-or-later. See [LICENSE](LICENSE).

Copyright (C) 2026 Ewan Croft (ewanc26).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and the checks required before opening a pull request.
