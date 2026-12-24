# Journal Line Profiler

[![tests](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/tests.yml/badge.svg)](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/tests.yml)
[![windows](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/windows.yml/badge.svg)](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/windows.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![GUI: Tkinter](https://img.shields.io/badge/GUI-Tkinter-informational.svg)](https://docs.python.org/3/library/tkinter.html)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Draw a line on an image and get its **intensity profile** as a **publication-ready plot**. It works on microscopy images, simulation snapshots, spin-wave maps and camera images, and the plots have the familiar Origin look: four-sided frame, inward ticks, bold labels.

![Demo: a line is drawn on a ring pattern, the profile follows live, then the averaging, line colour and theme are changed](docs/demo.gif)

## Contents

- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Example output](#example-output)
- [Use the extraction in your own code](#use-the-extraction-in-your-own-code)
- [Tests](#tests)
- [License](#license)

## Features

**Interface**

- The profile updates live while you draw the line or drag its ends
- The preview is drawn at the export size, so what you see is what you save
- Dark and light themes
- Pixel position and value under the pointer
- A built-in sample image, so you can try it at once

| Dark | Light |
| --- | --- |
| ![Main window, dark theme, Profile tab](docs/screenshot.png) | ![Main window, light theme, Style tab](docs/screenshot-light.png) |

**Profile**

- Open PNG, JPG, TIFF (8-bit, 16-bit and float), BMP, GIF or WebP images
- **Averaging** across the line to reduce noise (odd widths from 1 px)
- Channel choice: luminance, red, green or blue
- Physical units: a scale (unit per pixel), your own unit label and a zero point
- Optional normalisation (0–1) and Savitzky–Golay smoothing

**Plot style**

- Font, label and tick sizes, bold labels, title
- Tick direction, minor ticks, tick spacing, manual or automatic axis ranges
- Line colour, style and width, markers (with "every N" spacing), frame width

**Export**

- **CSV** of the profile (distance and intensity, headed by your axis labels)
- Figures as **PNG, PDF, SVG, EPS or TIFF** with an exact size in inches and DPI

## Installation

### Windows: no Python needed

Download [**JournalLineProfiler.exe**](https://github.com/Dark-atoms/journal-line-profiler/releases/latest/download/JournalLineProfiler.exe) and start it. To open an image straight away, drop it on the file.

The program is not signed, so Windows may warn you on the first start. GitHub [builds and tests it](https://github.com/Dark-atoms/journal-line-profiler/actions/workflows/windows.yml) from the code in this repository. If you would rather run the code itself, follow the steps below.

### From source: Windows, macOS and Linux

Requires Python 3.10+ with Tk. Tk is included in the python.org installers for Windows and macOS; on Debian/Ubuntu install it with `sudo apt install python3-tk`.

```bash
git clone https://github.com/Dark-atoms/journal-line-profiler
cd journal-line-profiler
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Dependencies: NumPy, SciPy, Matplotlib, Pillow and [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).

## Usage

```bash
python journal_line_profiler.py              # or: python journal_line_profiler.py image.tif
```

1. **Open image** (Ctrl+O), or press **Try the sample**.
2. **Drag a line** across the image, or click its start and end. Hold Shift to keep it level, upright or at 45°.
3. **Adjust it** by dragging the ends A and B. The plot follows.
4. Set the channel, averaging, smoothing, scale and unit under **Profile**, and the look of the plot under **Axes** and **Style**.
5. Choose the size and DPI under **Export**, then press **Export figure** (Ctrl+E) or **Export CSV** (Ctrl+S).

A number field turns red while its text is not a valid number, and the plot keeps the last good value.

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open image |
| Ctrl+S | Export CSV |
| Ctrl+E | Export figure |
| Esc | Clear the line |

## Example output

A radial line across the built-in sample, averaged over 21 px and exported at 200 DPI with the default style. The scale of 2.5 nm per pixel is only an example:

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

Importing the module needs Tk and CustomTkinter installed (it defines the GUI), but no display is needed to call `extract_line_profile`.

## Tests

```bash
pip install pytest
pytest
```

CI runs the tests on Python 3.10, 3.12 and 3.13 through GitHub Actions. On Windows it also packs the program into one `.exe` (`pyinstaller journal_line_profiler.spec`) and checks that it can measure and save. The tests in `tests/test_gui.py` drive the real window with mouse events, and are skipped where there is no display. On a Linux machine without one, run them with `xvfb-run -a pytest`.

## License

MIT. See [LICENSE](LICENSE).

*"Origin" and "OriginPro" are products of OriginLab Corporation. This project is independent and only imitates the plot style.*
