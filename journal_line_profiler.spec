# Packs the program into one file that runs without Python:
#     pip install -r requirements.txt pyinstaller
#     pyinstaller journal_line_profiler.spec
# On Windows this makes dist/JournalLineProfiler.exe.
import sys
from importlib.metadata import distributions
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, SPECPATH)
import journal_line_profiler as jlp

work, dist = Path(workpath), Path(DISTPATH)
work.mkdir(parents=True, exist_ok=True)
dist.mkdir(parents=True, exist_ok=True)

# The icon and the picture shown while the program starts, drawn from its own logo
logo = jlp._logo()
logo.save(work / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
picture = Image.new("RGB", (420, 220), jlp.BG[1])
small = logo.resize((84, 84), Image.LANCZOS)
picture.paste(small, (168, 34), small)
draw = ImageDraw.Draw(picture)
draw.text((210, 146), "Journal Line Profiler", fill=jlp.TEXT[1], font=ImageFont.load_default(22), anchor="mm")
draw.text((210, 178), "Starting…", fill=jlp.MUTED[1], font=ImageFont.load_default(14), anchor="mm")
picture.save(work / "splash.png")

a = Analysis(
    ["journal_line_profiler.py"],
    # Loaded by name when a figure is saved, so PyInstaller does not find them itself
    hiddenimports=["PIL._tkinter_finder", "matplotlib.backends.backend_pdf",
                   "matplotlib.backends.backend_ps", "matplotlib.backends.backend_svg"],
    excludes=["pytest", "setuptools"],  # only developers need these
)
splash = Splash(str(work / "splash.png"), binaries=a.binaries, datas=a.datas, always_on_top=False)
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, splash, splash.binaries,
          name="JournalLineProfiler", icon=str(work / "icon.ico"), console=False)

# The licences of the packed libraries have to travel with the program.
# This takes those of everything installed here, which covers all that is packed.
texts = [("Python", f) for f in Path(sys.base_prefix).glob("LICENSE*.txt")]
for d in sorted(distributions(), key=lambda d: d.name.lower()):
    texts += [(f"{d.name} {d.version}", Path(d.locate_file(f))) for f in d.files or []
              if f.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE"))]
texts = [(name, path) for name, path in texts if path.is_file()]
with open(dist / "LICENSES.txt", "w", encoding="utf-8") as out:
    for name, path in texts:
        out.write(f"{'=' * 70}\n{name}\n{'=' * 70}\n{path.read_text('utf-8', 'replace')}\n\n")
print("Licences:", ", ".join(dict.fromkeys(name for name, _ in texts)))
