"""Screen recording of the case study at a gentle pace (see tools/case_study.py for the stills).

    python tools/record_case.py OUT_DIR [IMO]

Runs the app off screen with animations on, drives every step with a drawn cursor that glides to each
control before it is used, scrolls each step slowly from top to bottom, and pipes the frames to ffmpeg
with their wall-clock times, so the video plays at the real speed of the animations. It also saves a
still at every scroll stop (OUT_DIR/stills) and cuts a few GIFs of the moving parts.
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["NAVIGATOR_ANIMATIONS"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget  # noqa: E402

app = QApplication([])
from navigator import i18n  # noqa: E402
from navigator.data.projects import ProjectStore  # noqa: E402
from navigator.ui import theme  # noqa: E402
from navigator.ui.main_window import MainWindow  # noqa: E402
from navigator.ui.state import AppState  # noqa: E402

OUT = Path(sys.argv[1])
STILLS = OUT / "stills"
STILLS.mkdir(parents=True, exist_ok=True)
IMO = sys.argv[2] if len(sys.argv) > 2 else "9577604"
W, H, FPS = 1680, 1020, 25


class Recorder:
    def __init__(self, win: QWidget, path: Path):
        self.win = win
        self.cursor = QPointF(W * 0.5, H * 0.5)
        self.ring = 0.0                                   # the click ripple, 1 → 0
        self.t0 = time.time()
        self.last = 0.0
        self.marks: list[tuple[str, float]] = []          # (name, seconds) for the GIFs
        self.ff = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
             "-use_wallclock_as_timestamps", "1", "-i", "-", "-vf", f"fps={FPS}", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE)

    def now(self) -> float:
        return time.time() - self.t0

    def frame(self) -> None:
        app.processEvents()
        if time.time() - self.last < 1 / FPS:
            return
        self.last = time.time()
        img = self.win.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32)
        if img.width() != W or img.height() != H:
            img = img.scaled(W, H)
        pop = getattr(self.win, "settings_pop", None)
        if pop is not None and pop.isVisible():               # a separate window: laid over the frame, centred
            g = QPainter(img)
            g.drawPixmap((W - pop.width()) // 2, (H - pop.height()) // 2, pop.grab())
            g.end()
        self._draw_cursor(img)
        self.ff.stdin.write(bytes(img.constBits()))

    def _draw_cursor(self, img: QImage) -> None:
        g = QPainter(img)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        x, y = self.cursor.x(), self.cursor.y()
        if self.ring > 0:
            col = QColor(theme.current().accent)
            col.setAlphaF(0.55 * self.ring)
            g.setPen(QPen(col, 2.2))
            g.setBrush(Qt.BrushStyle.NoBrush)
            r = 8 + 18 * (1 - self.ring)
            g.drawEllipse(QPointF(x, y), r, r)
        arrow = QPainterPath(QPointF(x, y))
        for dx, dy in ((0, 17), (4.5, 13), (8, 20.5), (10.5, 19.3), (7.2, 12), (12.5, 12)):
            arrow.lineTo(x + dx, y + dy)
        arrow.closeSubpath()
        g.setPen(QPen(QColor("#FFFFFF"), 1.4))
        g.setBrush(QColor("#111417"))
        g.drawPath(arrow)
        g.end()

    def wait(self, sec: float) -> None:
        end = time.time() + sec
        while time.time() < end:
            if self.ring > 0:
                self.ring = max(0.0, self.ring - 0.06)
            self.frame()
            time.sleep(0.004)

    def until(self, cond, limit: float = 240.0) -> None:
        end = time.time() + limit
        while not cond() and time.time() < end:
            self.wait(0.1)

    def glide(self, target: QPointF, sec: float = 0.7) -> None:
        a, start = QPointF(self.cursor), time.time()
        while True:
            t = min(1.0, (time.time() - start) / sec)
            e = 1 - (1 - t) ** 3
            self.cursor = QPointF(a.x() + (target.x() - a.x()) * e, a.y() + (target.y() - a.y()) * e)
            self.frame()
            if t >= 1:
                break
            time.sleep(0.004)

    def at(self, w: QWidget, dx: float | None = None, dy: float | None = None) -> QPointF:
        """A point on a widget, in window coordinates (its centre by default)."""
        p = w.mapTo(self.win, QPoint(int(w.width() / 2 if dx is None else dx), int(w.height() / 2 if dy is None else dy)))
        return QPointF(p)

    @staticmethod
    def page_of(w: QWidget) -> QScrollArea | None:
        p = w.parentWidget()
        while p is not None and not isinstance(p, QScrollArea):
            p = p.parentWidget()
        return p

    def show(self, w: QWidget, y_local: float | None = None, where: float = 0.3, sec: float = 0.8) -> None:
        """Scroll the step smoothly until the control (or a point on it) is in view, as a person would
        before using it."""
        page = self.page_of(w)
        if page is None or page.widget() is None:
            return
        bar = page.verticalScrollBar()
        y = w.mapTo(page.widget(), QPoint(0, int(y_local or 0))).y()
        h = w.height() if y_local is None else 60
        top, vh = bar.value(), page.viewport().height()
        if y >= top + 30 and y + min(h, vh * 0.6) <= top + vh - 30:
            return
        target = int(min(max(0, y - vh * where), bar.maximum()))
        a, start = bar.value(), time.time()
        while True:
            t = min(1.0, (time.time() - start) / sec)
            bar.setValue(int(a + (target - a) * (0.5 - 0.5 * math.cos(math.pi * t))))
            self.frame()
            if t >= 1:
                break
        self.wait(0.25)

    def drag(self, block, k: str, row: int) -> None:
        """Pick up a card on a WAP ladder and carry it to another row."""
        lad = block.ladder
        rect = lad._rects()[lad.items.index(k)]
        cx, cy = rect[0] + rect[2] / 2, rect[1] + rect[3] / 2
        self.show(lad, y_local=min(cy, lad.row_top(row)), where=0.25)
        self.glide(self.at(lad, cx, cy), 0.55)
        self.ring = 1.0
        self.wait(0.2)
        self.glide(self.at(lad, cx, lad.row_top(row) + lad.ROW_H / 2), 0.6)
        lad.place(k, row)
        self.wait(0.8)

    def click(self, w: QWidget, action=None, dx=None, dy=None, pause: float = 0.35) -> None:
        self.show(w)
        self.glide(self.at(w, dx, dy))
        self.wait(0.15)
        self.ring = 1.0
        (action or w.click)()
        self.wait(pause)

    def type(self, edit, text: str, per: float = 0.11) -> None:
        self.glide(self.at(edit, 40))
        self.ring = 1.0
        edit.setFocus()
        for ch in text:
            edit.setText(edit.text() + ch)
            self.wait(per)

    def scroll_through(self, page, tag: str, step: float = 0.82, sec: float = 1.6, hold: float = 1.0) -> None:
        """Slowly down the whole step, a still at every stop, then back to the top."""
        bar = page.verticalScrollBar()
        self.wait(0.3)
        a, start = bar.value(), time.time()
        while bar.value() > 0:                            # from the top, whatever was on screen
            t = min(1.0, (time.time() - start) / 1.0)
            bar.setValue(int(a * (1 - (0.5 - 0.5 * math.cos(math.pi * t)))))
            self.frame()
            if t >= 1:
                break
        self.wait(0.4)
        n = 0
        STILLS.mkdir(exist_ok=True)
        self.win.grab().save(str(STILLS / f"{tag}-{n:02d}.png"))
        while bar.value() < bar.maximum():
            a, b = bar.value(), min(bar.maximum(), bar.value() + int(page.viewport().height() * step))
            start = time.time()
            while True:
                t = min(1.0, (time.time() - start) / sec)
                bar.setValue(int(a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * t))))
                self.frame()
                if t >= 1:
                    break
            self.wait(hold)
            n += 1
            self.win.grab().save(str(STILLS / f"{tag}-{n:02d}.png"))
        a, start = bar.value(), time.time()
        while bar.value() > 0:                            # back up, quicker
            t = min(1.0, (time.time() - start) / 1.2)
            bar.setValue(int(a * (1 - (0.5 - 0.5 * math.cos(math.pi * t)))))
            self.frame()
            if t >= 1:
                break
        self.wait(0.5)

    def mark(self, name: str) -> None:
        self.marks.append((name, self.now()))

    def close(self) -> None:
        self.ff.stdin.close()
        self.ff.wait()


# ---------------------------------------------------------------- the app
app.setFont(theme.ui_font(10))
i18n.set_language("en")
theme.set_current(theme.PALETTES["light"])
app.setStyleSheet(theme.stylesheet(theme.current()))
work = Path(tempfile.mkdtemp())
w = MainWindow(AppState(work / "mrv.sqlite", bundle=None), ProjectStore(work / "projects"))
w.resize(W, H)
w.show()
for _ in range(20):
    app.processEvents()
video = OUT / "AGHIA-MARINA-case-study.mp4"
r = Recorder(w, video)
r.wait(1.5)

# lobby → new project
r.click(w.lobby.new_btn, pause=1.0)
pv = w.project_view
w.name_edit.setText("AGHIA MARINA case study")
w.name_edit.editingFinished.emit()

# 1 · the ship
ship = pv.ship_step
r.type(ship.search, IMO)
r.wait(1.4)
r.click(ship.detail.details.toggle, pause=1.2)
r.scroll_through(ship, "1a-search")
r.click(ship.detail.use_btn, pause=0.6)
r.mark("ship")
r.wait(4.0)                                               # the 3D model, waves moving
r.mark("ship_end")
r.scroll_through(ship, "1b-ship")

# 2 · the cost of doing nothing
r.click(pv.next_btn, pause=1.5)
pos = pv.position_step
r.mark("flow")
r.click(pos.price.buttons["high"], pause=1.6)
r.click(pos.price.buttons["central"], pause=1.6)
r.click(pos.nzf.buttons["single_tier"], pause=1.6)
r.click(pos.nzf.buttons["as_drafted"], pause=1.6)
r.mark("flow_end")
r.click(pos.advanced.toggle, pause=1.0)
r.scroll_through(pos, "2-position")

# 3 · measures and investment plans
r.click(pv.next_btn, pause=1.5)
opt = pv.options_step
ok = {row.m.key for row in opt.rows if row.ok}
r.mark("route")
r.show(opt.route, where=0.2)
r.wait(1.2)
for k in ["slow_steaming", "weather_routing", "engine_tuning", "hull_coating", "propulsion_devices", "rotor_sails",
          "air_lubrication", "biofuel_blend", "methanol_dual_fuel"]:
    box = opt._boxes.get(k)
    if k not in ok or box is None:
        continue
    for i in range(opt.table.rowCount()):                 # the table may scroll inside itself too
        if opt.table.cellWidget(i, 0) is box.parentWidget():
            opt.table.scrollTo(opt.table.model().index(i, 0))
    r.click(box, pause=0.7)                               # the tick box of that measure's row
r.wait(0.6)
r.show(opt.route, where=0.12)                             # back up to see where the route now ends
r.wait(2.5)
r.mark("route_end")
pl = opt.plans
r.click(pl.run_btn, pause=0.5)
r.until(lambda: pl.front is not None)
r.show(pl.chart, where=0.2)
r.wait(1.2)
for i in range(min(2, len(pl.front.plans))):
    r.glide(r.at(pl.chart), 0.5)
    r.ring = 1.0
    pl.pick(len(pl.front.plans) - 1 - i)
    r.wait(0.8)
    r.click(pl.add_btn, pause=0.8)
r.click(pl.ad_btn, pause=0.5)
r.until(lambda: not pl.ad_box.isHidden(), 120)
r.show(pl.ad_box, where=0.2)
r.wait(1.6)
r.scroll_through(opt, "3-options")

# 4 · priorities with WAP, the questions stacking downwards
r.click(pv.next_btn, pause=1.2)
pri = pv.priorities_step
r.click(pri.chooser.cards["wap"][0], pause=1.2)
r.mark("wap")
for k, row in (("climate", 1), ("regulation", 3), ("operations", 4), ("technology", 5)):
    r.drag(pri.levels["families"].wap, k, row)
r.show(pri.rows[0].donut, where=0.3)                      # the shares of the first question
r.wait(1.2)
r.click(pri.next_btn, pause=1.0)
r.drag(pri.levels["money"].wap, "capex", 2)
r.show(pri.rows[1].donut, where=0.3)
r.wait(1.0)
r.click(pri.next_btn, pause=1.0)
for k, row in (("availability", 1), ("offhire", 3), ("cargo", 4)):
    r.drag(pri.levels["operations"].wap, k, row)
r.show(pri.rows[2].donut, where=0.3)
r.wait(1.0)
r.click(pri.next_btn, pause=1.0)
r.show(pri.result_panel, where=0.15)
r.wait(1.6)
r.mark("wap_end")
r.click(pri.details_btn, pause=1.2)
r.scroll_through(pri, "4-priorities")

# 5 · decision and SMAA
r.click(pv.next_btn, pause=1.5)
dec = pv.decision_step
r.click(dec.draws.buttons["10000"], pause=0.4) if "10000" in dec.draws.buttons else None
r.click(dec.run_btn, pause=0.3)
r.until(lambda: dec.smaa is not None)
r.wait(1.6)
r.scroll_through(dec, "5a-decision-radar")
for i in (1, 2):
    r.show(dec.views, where=0.12)
    r.click(dec.views.buttons[i], pause=2.0)
r.scroll_through(dec, "5b-decision-3d")

# 6 · report, project map, settings, lobby
r.click(pv.next_btn, pause=1.2)
rep = pv.report_step
r.click(rep.lang.buttons["en"], pause=0.6)
r.click(rep.pdf_btn, action=lambda: rep.export("pdf", str(OUT / "AGHIA-MARINA-decarbonisation-report.pdf")), pause=1.5)
r.mark("map")
r.click(pv.map_btn, pause=4.0)
r.mark("map_end")
r.click(pv.map_btn, pause=0.8)
r.mark("settings")
r.click(w.settings_btn, pause=1.6)
w.settings_pop.accept()
r.wait(1.0)
r.mark("settings_end")
r.click(w.back_btn, pause=2.0)
r.close()
print("video", video, round(r.now(), 1), "s")

# GIFs of the moving parts, cut from the video (NAVIGATOR_NO_GIFS=1 keeps earlier ones)
marks = dict(r.marks)
for name in () if os.environ.get("NAVIGATOR_NO_GIFS") else ("ship", "flow", "route", "wap", "map", "settings"):
    a, b = marks[name], marks[f"{name}_end"]
    gif = OUT / f"{name}.gif"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{a:.2f}", "-t", f"{min(b - a, 12):.2f}", "-i", str(video),
                    "-vf", "fps=15,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];"
                    "[s1][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
    print("gif", gif)
