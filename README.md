# Journal Line Profiler

[![tests](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/tests.yml/badge.svg)](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![GUI: Tkinter](https://img.shields.io/badge/GUI-Tkinter-informational.svg)](https://docs.python.org/3/library/tkinter.html)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A small desktop tool for pulling **intensity line profiles out of images** (microscopy, simulation snapshots, spin-wave maps, camera images) and turning them into **publication-style plots** in the familiar Origin look: four-sided frame, inward ticks, bold labels.

Click two points on the image and you get the profile plot, ready to export as CSV or as a high-DPI figure.

![Journal Line Profiler main window](docs/screenshot.png)

*The main window: the image with the chosen line on the left, extraction and plot settings with a live preview on the right.*

## Contents

- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Example output](#example-output)
- [Use the extraction in your own code](#use-the-extraction-in-your-own-code)
- [Tests](#tests)
- [License](#license)

## Features

**Extraction**

- Open PNG, JPG, TIFF, BMP, GIF or WebP images
- Click two points to define the line; the profile updates immediately
- **Line-width averaging** across the line (odd widths, 1–101 px) to reduce noise
- Channel choice: luminance, red, green or blue
- Physical units: set an origin and a scale (unit per pixel) with your own unit label
- Optional normalisation (0–1) and Savitzky–Golay smoothing

**Plot styling (Origin look)**

- Font, label and tick sizes, bold axis labels, title
- Tick direction, minor ticks, major tick spacing, manual or automatic axis ranges
- Line colour, style and width, markers (with "every N" spacing), frame width

**Export**

- **CSV** of the profile (distance and intensity, headed by your axis labels)
- Figures as **PNG / PDF / SVG / EPS / TIFF** at 150–1200 DPI with a chosen size in inches

## Installation

Requires Python 3.10+ with Tk. Tk is included in the python.org installers for Windows and macOS; on Debian/Ubuntu install it with `sudo apt install python3-tk`.

```bash
git clone https://github.com/Dark-atoms/journal-line-profiler
cd journal-line-profiler
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Dependencies: NumPy, SciPy, Matplotlib and Pillow.

## Usage

```bash
python journal_line_profiler.py
```

1. **Open Image** (Ctrl+O) and pick a file.
2. Click a **start point** and an **end point** on the image. The line is drawn and the profile appears in the Preview panel.
3. Adjust **Line Extraction** settings: origin, scale and unit, line width, channel, normalisation, smoothing. Press **Update Profile** to refresh.
4. Style the graph under **Origin-Style Graph**: labels, fonts, ticks, axis ranges, line style.
5. **Export CSV** (Ctrl+S) for the raw data, or **Export Figure** (Ctrl+E) for a publication-ready image.
6. **Reset Line** (Esc) to start over with a new line.

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open image |
| Ctrl+S | Export CSV |
| Ctrl+E | Export figure |
| Esc | Clear the line |

## Example output

A radial line across a synthetic spin-wave-like map, exported at 200 DPI with the default style:

<img src="docs/example_profile.png" alt="Example exported line profile" width="560">

## Use the extraction in your own code

The core function works without the GUI:

```python
import numpy as np
from PIL import Image
from journal_line_profiler import extract_line_profile

img = np.array(Image.open("snapshot.png"))
distance_px, intensity = extract_line_profile(img, x0=10, y0=50, x1=300, y1=50,
                                              line_width=5, channel="luminance")
```

Importing the module needs Tk installed (it defines the GUI), but no display is needed to call `extract_line_profile`.

## Tests

```bash
pip install pytest
pytest
```

CI runs the tests on Python 3.10, 3.12 and 3.13 through GitHub Actions.

## License

MIT. See [LICENSE](LICENSE).

*"Origin" and "OriginPro" are products of OriginLab Corporation. This project is independent and only imitates the plot style.*
