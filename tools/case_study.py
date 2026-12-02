"""Case study for the thesis: a real bulk carrier from EU MRV taken through every step.

    python tools/case_study.py OUT_DIR [IMO]

Light theme (Glacier), English, window 1680 x 1020 so the intelligence panel is open. It saves a
screenshot of each step (and the whole step top to bottom), the project map, the lobby and settings,
and exports the PDF report and the Excel tables. Default ship: AGHIA MARINA, IMO 9577604.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["NAVIGATOR_ANIMATIONS"] = "0"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from navigator import i18n  # noqa: E402
from navigator.data.projects import ProjectStore  # noqa: E402
from navigator.engine import optimise as OPT  # noqa: E402
from navigator.ui import theme  # noqa: E402
from navigator.ui.main_window import MainWindow  # noqa: E402
from navigator.ui.state import AppState  # noqa: E402

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
IMO = sys.argv[2] if len(sys.argv) > 2 else "9577604"
W, H = 1680, 1020


def pump(n=15):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


def shot(w, name):
    pump(10)
    w.grab().save(str(OUT / f"{name}.png"))
    print("shot", name)


def full(page, name):
    """The whole step, top to bottom (the window shows only the top)."""
    pump(10)
    inner = page.widget()
    inner.adjustSize()
    pump(5)
    inner.grab().save(str(OUT / f"{name}.png"))
    print("full", name, inner.size().toTuple())


app.setFont(theme.ui_font(10))
i18n.set_language("en")
pal = theme.PALETTES["light"]
theme.set_current(pal)
app.setStyleSheet(theme.stylesheet(pal))

work = Path(tempfile.mkdtemp())
state = AppState(work / "mrv.sqlite", bundle=None)          # the packaged EU MRV database
w = MainWindow(state, ProjectStore(work))
w.resize(W, H)
w.show()
pump()

# ---------------------------------------------------------------- step 1: a real ship from EU MRV
w.new_project()
pv = w.project_view
pump()
w.name_edit.setText("AGHIA MARINA case study")
w.name_edit.editingFinished.emit()
ship = pv.ship_step
ship.set_mode("mrv")
pump()
ship.show_imo(IMO)
pump(30)
ship.detail.details.set_open(True)
pump(20)
shot(w, "01a-ship-search")
ship.detail.use_btn.click()
pump(40)
shot(w, "01b-ship-chosen")
full(ship, "01c-ship-full")

# ---------------------------------------------------------------- step 2: cost of inaction
pv.next_btn.click()
pump(30)
pos = pv.position_step
pos.price.picked.emit("central")
pos.nzf.picked.emit("as_drafted")
pump(20)
shot(w, "02a-position")
pos.advanced.set_open(True)
pump(20)
full(pos, "02b-position-full")

# ---------------------------------------------------------------- step 3: measures and investment plans
pv.next_btn.click()
pump(30)
opt = pv.options_step
ok = [r.m.key for r in opt.rows if r.ok]
print("measures that fit:", ok)
want = ["slow_steaming", "weather_routing", "engine_tuning", "hull_coating", "propulsion_devices", "rotor_sails",
        "air_lubrication", "biofuel_blend", "methanol_dual_fuel"]
for k in [k for k in want if k in ok]:
    opt.set_ticked(k, True)
pump(30)
shot(w, "03a-options")
pl = opt.plans
lib_all = {m.key: m for m in opt.lib}
fr = OPT.pareto(opt.model, lib_all, pl.candidates(), opt.scenario(), pl.settings(), opt.rules)
pl.show_front(fr)
for i in range(min(2, len(fr.plans))):
    pl.pick(len(fr.plans) - 1 - i)
    pl.add_btn.click()
keys_ad = sorted({k for r in fr.plans for k in r.plan.keys})
pl.show_adaptive(OPT.adaptive(opt.model, lib_all, keys_ad, opt.scenario(), pl.settings(), opt.rules))
pump(30)
full(opt, "03b-options-full")

# ---------------------------------------------------------------- step 4: priorities with WAP
pv.next_btn.click()
pump(20)
pri = pv.priorities_step
shot(w, "04a-method-chooser")
pri.chooser.cards["wap"][0].click()
pump(20)
fam = pri.levels["families"].wap
for k, row in (("climate", 1), ("regulation", 3), ("operations", 4), ("technology", 5)):
    fam.place(k, row)
pump(20)
shot(w, "04b-wap-families")
pri.next_btn.click()
pump(20)
pri.levels["money"].wap.place("capex", 2)
pump(20)
shot(w, "04c-wap-money")
pri.next_btn.click()
pump(20)
ops = pri.levels["operations"].wap
for k, row in (("availability", 1), ("offhire", 3), ("cargo", 4)):
    ops.place(k, row)
pump(20)
shot(w, "04d-wap-operations")
pri.next_btn.click()
pump(20)
pri.show_details(True)
pump(20)
shot(w, "04e-wap-result")
full(pri, "04f-priorities-full")

# ---------------------------------------------------------------- step 5: decision and SMAA
pv.next_btn.click()
pump(30)
dec = pv.decision_step
dec.draws.picked.emit("10000") if "10000" in dec.draws.buttons else None
dec.run_smaa()
t0 = time.time()
while dec.smaa is None and time.time() - t0 < 300:
    pump(5)
print("smaa", dec.smaa is not None, round(time.time() - t0, 1), "s")
pump(30)
shot(w, "05a-decision")
for i, name in enumerate(("radar", "map", "3d")):
    dec.views.set_index(i)
    pump(20)
    full(dec, f"05{'bcd'[i]}-decision-full-{name}")
dec.views.set_index(0)

# ---------------------------------------------------------------- step 6: report, the project map, the lobby
pv.next_btn.click()
pump(20)
rep = pv.report_step
if "en" in getattr(rep.lang, "buttons", {}):
    rep.lang.picked.emit("en")
pump(10)
shot(w, "06a-report")
out = rep.export("pdf", str(OUT / "AGHIA-MARINA-decarbonisation-report.pdf"))
print("pdf", out)
rep.export("xlsx", str(OUT / "AGHIA-MARINA-decarbonisation-tables.xlsx"))
pump(10)
shot(w, "06b-report-saved")
pv.map_btn.setChecked(True)
pump(30)
shot(w, "07-project-map")
pv.map_btn.setChecked(False)
pv.save_now()
w.show_lobby()
pump(20)
shot(w, "00-lobby")
w.show_settings()
pump(10)
from PySide6.QtGui import QPainter  # noqa: E402

bg = w.grab()
pop = w.settings_pop.grab()
qp = QPainter(bg)
qp.drawPixmap((bg.width() - pop.width()) // 2, (bg.height() - pop.height()) // 2, pop)
qp.end()
bg.save(str(OUT / "08-settings.png"))
w.settings_pop.accept()
pump()
w.close()
print("done")
