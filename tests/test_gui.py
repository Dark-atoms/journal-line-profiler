"""Drive the real window with mouse events. Skipped where there is no display."""
import csv
import time

import numpy as np
import pytest
from PIL import Image

tk = pytest.importorskip("tkinter")
jlp = pytest.importorskip("journal_line_profiler")

RAMP = np.tile(np.arange(200, dtype=np.uint8), (120, 1))  # value = x


@pytest.fixture(scope="module")
def window():
    try:
        app = jlp.JournalLineProfiler()
    except tk.TclError:
        pytest.skip("no display")
    app.geometry("1200x760+0+0")
    settle(app)
    yield app
    app.destroy()


@pytest.fixture
def app(window):
    window.avg_width.set(1)
    window.smooth.set(0)
    window.scale.set(1)
    window.origin_x.set(0)
    window.origin_y.set(0)
    window.unit.set("px")
    window.normalize.deselect()
    window._set_image(RAMP, "ramp.png")
    settle(window)
    return window


def settle(app, seconds=0.15):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.005)


def mouse(app, event, point, **kw):
    x, y = app._to_canvas(point)
    app.canvas.event_generate(event, x=round(x), y=round(y), **kw)


def click(app, point, **kw):
    mouse(app, "<ButtonPress-1>", point, **kw)
    mouse(app, "<ButtonRelease-1>", point, **kw)


def draw(app, a, b):
    click(app, a)
    click(app, b)
    settle(app)


def test_two_clicks_make_a_profile(app):
    draw(app, (20, 60), (180, 60))
    assert app.points[0] == pytest.approx((20, 60), abs=0.5)
    assert app.points[1] == pytest.approx((180, 60), abs=0.5)
    assert app.values == pytest.approx(app.distances, abs=0.5)  # zero is at x = 0, value = x
    assert app.fig_btn.cget("state") == "normal"


def test_press_and_drag_makes_a_profile(app):
    mouse(app, "<ButtonPress-1>", (20, 60))
    mouse(app, "<B1-Motion>", (90, 60))
    mouse(app, "<B1-Motion>", (150, 60))
    mouse(app, "<ButtonRelease-1>", (150, 60))
    settle(app)
    assert app.values[-1] == pytest.approx(150, abs=0.5)


def test_an_end_can_be_dragged_and_stays_in_the_image(app):
    draw(app, (20, 60), (100, 60))
    mouse(app, "<ButtonPress-1>", (100, 60))
    mouse(app, "<B1-Motion>", (400, 60))
    mouse(app, "<ButtonRelease-1>", (400, 60))
    settle(app)
    assert app.points[1][0] == 199
    assert app.points[0] == pytest.approx((20, 60), abs=0.5)


def test_shift_keeps_the_line_level(app):
    click(app, (20, 60))
    click(app, (150, 70), state=0x0001)
    assert app.points[1][1] == pytest.approx(app.points[0][1])


def test_third_click_starts_again_and_escape_clears(app):
    draw(app, (20, 60), (100, 60))
    click(app, (50, 20))
    settle(app)
    assert len(app.points) == 1 and app.distances is None
    app._reset_line()
    assert app.points == [] and app.fig_btn.cget("state") == "disabled"


def test_two_clicks_on_one_spot_are_ignored(app):
    draw(app, (20, 60), (20, 60))
    assert len(app.points) == 1 and app.distances is None


def test_scale_origin_and_unit(app):
    draw(app, (20, 60), (180, 60))
    app.unit.set("nm")
    app.scale.set(2.5)
    app._origin_at_start()
    settle(app)
    assert app.xlabel.get() == "Distance (nm)"
    assert app.distances[0] == pytest.approx(0, abs=1e-3)
    assert app.distances[-1] == pytest.approx(160*2.5, abs=2)


def test_own_x_label_is_not_overwritten(app):
    app.xlabel.set("Position along waveguide")
    app.unit.set("µm")
    assert app.xlabel.get() == "Position along waveguide"
    app.xlabel.set("Distance (µm)")


def test_normalise_and_smooth(app):
    draw(app, (20, 60), (180, 60))
    app.normalize.select()
    app.smooth.set(10)  # even windows are rounded up
    settle(app)
    assert app.values.min() == pytest.approx(0, abs=1e-6)
    assert app.values.max() == pytest.approx(1, abs=1e-6)
    app.smooth.set(1001)  # longer than the line: no smoothing
    settle(app)
    assert len(app.values) == len(app.distances)


def test_bad_number_keeps_the_last_good_one(app):
    app.scale.set(3)
    app.scale.delete(0, "end")
    app.scale.insert(0, "3.x")
    app.scale._check()
    assert app.scale.value == 3
    assert app.scale.cget("border_color") == jlp.ERROR


@pytest.mark.parametrize("array", [
    (np.arange(200*120).reshape(120, 200) * 2).astype(np.uint16),
    np.random.default_rng(0).random((120, 200)).astype(np.float32),
    np.zeros((120, 200), dtype=bool),
    np.zeros((120, 200, 4), dtype=np.uint8),
])
def test_image_types(app, array):
    app._set_image(array, "x.tif")
    draw(app, (20, 60), (180, 60))
    assert app.values is not None and np.isfinite(app.values).all()


def test_open_file(app, tmp_path):
    Image.fromarray(RAMP).convert("P").save(tmp_path / "p.png")
    app.load_image(str(tmp_path / "p.png"))
    assert app.image_array.shape == (120, 200, 3)


def test_csv(app, tmp_path):
    draw(app, (20, 60), (180, 60))
    app.save_csv(tmp_path / "p.csv")
    with open(tmp_path / "p.csv", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["Distance (px)", "Intensity (a.u.)"]
    assert len(rows) == len(app.values) + 1
    assert float(rows[1][1]) == pytest.approx(app.values[0], rel=1e-4)


def test_figure_has_the_chosen_size(app, tmp_path):
    draw(app, (20, 60), (180, 60))
    app.fig_w.set(3.5)
    app.fig_h.set(2.6)
    app.dpi.set(200)
    app.save_figure(tmp_path / "p.png")
    assert Image.open(tmp_path / "p.png").size == (700, 520)
    settle(app)
    assert app.fig.get_size_inches() == pytest.approx((3.5, 2.6), abs=0.02)  # preview matches
    app.fig_w.set(6)
    app.fig_h.set(4.5)
    app.dpi.set(300)


@pytest.mark.parametrize("ending", ["pdf", "svg", "eps", "tiff"])
def test_figure_formats(app, tmp_path, ending):
    draw(app, (20, 60), (180, 60))
    app.save_figure(tmp_path / f"p.{ending}")
    assert (tmp_path / f"p.{ending}").stat().st_size > 1000


def test_axis_and_style_settings_reach_the_plot(app):
    draw(app, (20, 60), (180, 60))
    app.auto_range.deselect()
    app._auto_range_changed()
    app.xmin.set(50)
    app.xmax.set(100)
    app.xtick.set(25)
    app.plot_title.set("Cut")
    app.marker.set("Circle")
    app.line_style.set("Dashed")
    app._set_line_color("#e41a1c")
    app._schedule()
    settle(app)
    line = app.ax.lines[0]
    assert app.ax.get_xlim() == (50, 100)
    assert [t for t in app.ax.get_xticks() if 50 <= t <= 100] == [50, 75, 100]
    assert app.ax.get_title() == "Cut"
    assert (line.get_marker(), line.get_linestyle(), line.get_color()) == ("o", "--", "#e41a1c")


def test_theme_can_be_switched(app):
    before = app.canvas.cget("bg")
    app._toggle_theme()
    assert app.canvas.cget("bg") != before
    app._toggle_theme()
    assert app.canvas.cget("bg") == before


def test_image_named_on_the_command_line(app, tmp_path, monkeypatch):
    Image.fromarray(RAMP).save(tmp_path / "given.png")
    monkeypatch.setattr(jlp, "JournalLineProfiler", lambda: app)
    monkeypatch.setattr(app, "mainloop", lambda: None)
    jlp.main([str(tmp_path / "given.png")])
    assert app.image_name == "given.png"


def test_self_check_saves_every_file_type(app, tmp_path):
    jlp.self_check(app, tmp_path)
    assert {f.suffix for f in tmp_path.iterdir()} == {".csv", ".png", ".pdf", ".svg", ".eps", ".tiff"}
    assert all(f.stat().st_size > 5000 for f in tmp_path.iterdir())
