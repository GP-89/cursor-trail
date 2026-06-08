# cursor-trail

A colorful, shape-aware glow trail for your macOS cursor.

The trail follows your pointer with a rainbow glow that fades along its tail —
and it mirrors the **live system cursor shape**, so it turns into an I-beam over
text, a pointing hand over links, resize arrows at window edges, and so on. It
works across **all your displays**.

<!-- TODO: add a demo GIF here -->
<!-- ![demo](docs/demo.gif) -->

## Requirements

- macOS
- Python 3.8+

## Install

```sh
git clone https://github.com/GP-89/cursor-trail.git
cd cursor-trail

# (recommended) use a virtual environment
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

## Usage

```sh
python3 cursor_trail.py
```

Move your mouse and a glowing trail follows it. Press **Ctrl-C** in the terminal
to quit.

### Options

| Flag        | Default | Description                              |
|-------------|---------|------------------------------------------|
| `--length N`| `30`    | Number of cursor copies in the trail.    |
| `--speed F` | `0.004` | Rainbow hue advance per frame (higher = faster color cycling). |
| `--fps N`   | `60`    | Redraw rate in frames per second.        |

Example — a longer, faster-cycling trail:

```sh
python3 cursor_trail.py --length 50 --speed 0.01
```

## How it works

- One borderless, click-through overlay window is created **per display**. (A
  single window can't span multiple monitors when macOS's *"Displays have
  separate Spaces"* setting is on, so each display gets its own.)
- Every frame, the app reads the current system cursor image
  (`NSCursor.currentSystemCursor`) plus the mouse location, and stores them in a
  shared trail buffer.
- Each overlay redraws the trail in its own coordinate space, anchoring each
  cursor copy by its hotspot, shrinking and fading it toward the tail, and
  adding a rainbow `NSShadow` glow.
- The overlays rebuild automatically when you plug in or unplug a display.

## Caveats

- macOS only (built on AppKit via PyObjC).
- Some apps draw fully custom cursors that `currentSystemCursor` can't read; in
  those cases the trail falls back to the standard arrow image.

## License

[MIT](LICENSE) © 2026 GP-89
