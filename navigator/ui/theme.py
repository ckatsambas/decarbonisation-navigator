"""Visual identity: nautical chart.

'Chart' (light, default): beige chart paper, navy ink, sea-teal accent, buoy red for the chosen option.
'Night bridge' (dark): the same chart under a bridge's night lighting, sea-glass accent and lamp amber.
One palette per mode; every colour in the interface comes from it or from the categorical set in
`maps` (decision 0017).
Semantic colours always mean the same thing (good / warning / cost), and the regimes keep fixed
shades of one blue across every chart: EU ETS darkest, FuelEU middle, IMO lightest (reversed on dark).
See docs/decisions/0006-guided-interface.md.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QColor, QFont


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str
    sidebar: str
    panel: str
    panel_alt: str
    border: str
    text: str
    muted: str
    faint: str
    accent: str
    accent_text: str
    good: str
    warn: str
    bad: str
    grid: str
    ets: str
    fueleu: str
    imo: str
    contour: str          # depth-contour lines on backgrounds
    shallow: str          # tint for highlighted areas (like shallow water on a chart)


CHART = Palette(                       # chart paper: beige, navy ink, sea teal, buoy red
    name="light", bg="#EFE8DA", sidebar="#E7DFCE", panel="#FBF7EF", panel_alt="#F3EDE1",
    border="#DCD2BF", text="#18324A", muted="#546A7C", faint="#929FA8",
    accent="#1F6F78", accent_text="#FFFFFF", good="#3E7D57", warn="#A8741C", bad="#B5523B",
    grid="#E6DECE", ets="#1E4B70", fueleu="#4F84AD", imo="#97BAD6",
    contour="#D3DFDA", shallow="#E2ECE6")

NIGHT = Palette(                       # the bridge at night: deep navy, sea-glass, lamp amber
    name="dark", bg="#0E1A27", sidebar="#0B1520", panel="#15263A", panel_alt="#1B2F45",
    border="#284159", text="#DCE6EC", muted="#93A7B6", faint="#5F778B",
    accent="#6FB7B0", accent_text="#0B1A22", good="#86C49A", warn="#E0B15C", bad="#E08A72",
    grid="#1C3046", ets="#D2E4F2", fueleu="#86AFD3", imo="#4A7AA3",
    contour="#162A3D", shallow="#17303F")

PALETTES = {p.name: p for p in (CHART, NIGHT)}
DEFAULT = CHART
_current: Palette = DEFAULT


def current() -> Palette:
    return _current


def set_current(p: Palette) -> None:
    global _current
    _current = p


def c(name: str) -> QColor:
    return QColor(getattr(_current, name))


FAMILIES = ["IBM Plex Sans", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans"]
FONT_DIR = Path(__file__).with_name("fonts")
_fonts_loaded = False


def load_fonts() -> None:
    """IBM Plex Sans (OFL, with Greek) ships with the app (decision 0019); loaded once a Qt app exists."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    from PySide6.QtGui import QFontDatabase, QGuiApplication
    if QGuiApplication.instance() is None:
        return
    for f in sorted(FONT_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    _fonts_loaded = True


def ui_font(size: float = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    load_fonts()
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPointSizeF(size)
    f.setWeight(weight)
    return f


def upper(text: str) -> str:
    """Greek capitals are written without accents (ΑΝΑΛΥΣΗ, not ΑΝΆΛΥΣΗ)."""
    import unicodedata
    nfd = unicodedata.normalize("NFD", text.upper())
    return unicodedata.normalize("NFC", "".join(ch for ch in nfd if ch not in ("́", "̈")))


def check_icon(p: Palette) -> str:
    """A tick drawn in the accent colour, written once per palette for the stylesheet (Qt reads images
    from files)."""
    d = Path(tempfile.gettempdir()) / "decarbonisation-navigator"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"check-{p.name}-{p.accent.lstrip('#')}.svg"
    if not f.exists():
        f.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
                     f'<path d="M3.4 8.4 6.6 11.5 12.7 4.6" fill="none" stroke="{p.accent}" stroke-width="2.2" '
                     'stroke-linecap="round" stroke-linejoin="round"/></svg>', encoding="utf-8")
    return f.as_posix()


def stylesheet(p: Palette) -> str:
    tick = check_icon(p)
    intel_bg = p.panel
    return f"""
* {{ outline: 0; }}
QWidget {{ color: {p.text}; }}
QMainWindow, #Content, #Lobby, #ProjectBody {{ background: {p.bg}; }}

/* ---------- top bar */
#TopBar {{ background: {p.panel}; border-bottom: 1px solid {p.border}; }}
#Wordmark {{ font-size: 11pt; font-weight: 700; letter-spacing: 0.3px; }}
#WordmarkSub {{ color: {p.muted}; font-size: 8pt; }}
#TopLabel {{ color: {p.faint}; font-size: 8.5pt; }}
QPushButton#Back {{ background: transparent; border: none; color: {p.muted}; padding: 4px 6px; font-size: 10pt; }}
QPushButton#Back:hover {{ color: {p.accent}; }}
QLineEdit#ProjectName {{ background: transparent; border: 1px solid transparent; font-size: 12pt; font-weight: 600;
  padding: 3px 6px; min-width: 260px; }}
QLineEdit#ProjectName:hover {{ border: 1px dashed {p.border}; }}
QLineEdit#ProjectName:focus {{ border: 1px solid {p.accent}; background: {p.panel_alt}; }}
#Saved {{ color: {p.faint}; font-size: 8.5pt; }}

/* ---------- lobby */
#Eyebrow {{ color: {p.accent}; font-size: 9.5pt; font-weight: 600; }}
#Hero {{ font-size: 26pt; font-weight: 700; }}
#HeroLede {{ color: {p.muted}; font-size: 11.5pt; }}
#SectionTitle {{ color: {p.text}; font-size: 10pt; font-weight: 600; }}
QFrame#Card {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 10px; }}
QFrame#Card:hover {{ border: 1px solid {p.accent}; }}
#CardTitle {{ font-size: 12.5pt; font-weight: 600; }}
#CardMeta {{ color: {p.muted}; font-size: 9pt; }}
#CardValue {{ font-size: 15pt; font-weight: 600; color: {p.accent}; }}
#CardValueLabel {{ color: {p.muted}; font-size: 8.5pt; }}
QFrame#NewCard {{ background: {p.shallow}; border: 1px dashed {p.accent}; border-radius: 10px; }}
QFrame#NewCard:hover {{ background: {p.panel}; }}
#NewCardTitle {{ font-size: 13pt; font-weight: 600; color: {p.accent}; }}
QToolButton#CardMenu {{ border: none; background: transparent; color: {p.faint}; font-size: 14pt; padding: 0 4px; }}
QToolButton#CardMenu:hover {{ color: {p.accent}; }}
QToolButton#CardMenu::menu-indicator {{ image: none; }}
#Footer {{ color: {p.faint}; font-size: 8.5pt; }}
QPushButton#Link {{ background: transparent; border: none; color: {p.accent}; padding: 0; font-size: 8.5pt; }}
QPushButton#Link:hover {{ text-decoration: underline; }}

/* ---------- project: steps */
#StepBar {{ background: {p.panel}; border-bottom: 1px solid {p.border}; }}
#NavBar {{ background: {p.panel}; border-top: 1px solid {p.border}; }}
#StepHint {{ color: {p.faint}; font-size: 9pt; }}
#Question {{ font-size: 20pt; font-weight: 700; }}
#QuestionLede {{ color: {p.muted}; font-size: 10.5pt; }}
#Sentence {{ font-size: 11.5pt; background: {p.shallow}; border-left: 3px solid {p.accent}; border-radius: 4px;
  padding: 12px 16px; }}
#BigNumber {{ font-size: 22pt; font-weight: 700; }}
#BigLabel {{ color: {p.muted}; font-size: 9pt; font-weight: 600; }}
#BigSub {{ color: {p.faint}; font-size: 8.5pt; }}
#Upcoming {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 10px; padding: 26px; }}
#Badge {{ color: {p.accent}; background: {p.shallow}; border-radius: 9px; padding: 2px 10px; font-size: 8pt; font-weight: 700;
  letter-spacing: 1px; }}

/* ---------- shared content */
#PageTitle {{ font-size: 17pt; font-weight: 600; }}
#PageLede {{ color: {p.muted}; font-size: 10pt; }}
#Panel {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 8px; }}
#PanelTitle {{ color: {p.text}; font-size: 11pt; font-weight: 600; padding-bottom: 2px; }}
#Muted {{ color: {p.muted}; }}
#Faint {{ color: {p.faint}; font-size: 8.5pt; }}
#KpiLabel {{ color: {p.muted}; font-size: 8.5pt; }}
#KpiValue {{ font-size: 17pt; font-weight: 600; }}
#Placeholder {{ background: {p.panel}; border: 1px dashed {p.border}; border-radius: 6px; padding: 24px; color: {p.muted}; }}
QToolButton#ReadMore {{ border: none; background: transparent; color: {p.faint}; font-size: 8.5pt; padding: 0; }}
QToolButton#ReadMore:hover, QToolButton#ReadMore:checked {{ color: {p.accent}; }}
#ReadMoreBody {{ color: {p.muted}; font-size: 8.5pt; background: {p.panel_alt}; border-radius: 4px; padding: 8px 10px; }}
QToolButton#Fold {{ border: none; border-top: 1px solid {p.border}; background: transparent; color: {p.muted};
  font-size: 9.5pt; font-weight: 600; padding: 12px 0 6px 0; text-align: left; }}
QToolButton#Fold:hover, QToolButton#Fold:checked {{ color: {p.accent}; }}
#Estimate {{ color: {p.warn}; font-size: 8.5pt; }}
#Warn {{ color: {p.bad}; font-size: 9.5pt; }}
QToolButton#Reset {{ font-size: 9pt; color: {p.muted}; background: transparent; border: 1px solid {p.border};
    border-radius: 13px; min-height: 22px; padding: 2px 12px; }}
QToolButton#Star, QToolButton#Cross {{ color: {p.faint}; background: transparent; border: 1px solid transparent;
    border-radius: 4px; min-width: 22px; min-height: 22px; font-size: 11pt; }}
QToolButton#Star:hover, QToolButton#Cross:hover {{ border-color: {p.border}; }}
QToolButton#Star:checked {{ color: #D9A441; border-color: #D9A441; background: {p.panel_alt}; }}
QToolButton#Cross:checked {{ color: {p.bad}; border-color: {p.bad}; background: {p.panel_alt}; }}
#JudgeName {{ font-size: 9.5pt; }}
/* ---------- WAP and the method chooser (decision 0016) */
QPushButton#MethodCard, QPushButton#MethodCardMain {{ background: {p.panel}; border: 1px solid {p.border};
    border-radius: 14px; text-align: left; padding: 0; }}
QPushButton#MethodCardMain {{ border: 2px solid {p.accent}; background: {p.shallow}; }}
QPushButton#MethodCard:hover, QPushButton#MethodCardMain:hover {{ border: 2px solid {p.accent}; }}
#MethodShort {{ color: {p.text}; font-size: 30pt; font-weight: 800; letter-spacing: 3px; }}
#MethodFull {{ color: {p.muted}; font-size: 10pt; }}
#MethodLevel {{ color: {p.muted}; font-size: 9pt; font-weight: 600; }}
#MethodLevelMain {{ color: {p.accent}; font-size: 9pt; font-weight: 600; }}
#MethodBadge {{ color: {p.accent_text}; background: {p.accent}; border-radius: 6px; padding: 3px 10px;
    font-weight: 800; font-size: 10pt; letter-spacing: 1.5px; }}
QPushButton#StepPill {{ border-radius: 14px; min-height: 16px; padding: 5px 16px; font-weight: 600; font-size: 9pt;
    border: 1px solid {p.border}; background: {p.panel}; color: {p.faint}; }}
QPushButton#StepPill[state="current"] {{ background: {p.accent}; color: {p.accent_text}; border: 1px solid {p.accent}; }}
QPushButton#StepPill[state="done"] {{ color: {p.accent}; border: 1px solid {p.accent}; }}
QPushButton#StepPill:hover {{ border: 1px solid {p.accent}; }}
#StepLine {{ background: {p.border}; }}
#StageQuestion {{ color: {p.text}; font-size: 16pt; font-weight: 700; padding: 4px 0 2px 2px; }}
#StageSay {{ color: {p.muted}; font-size: 10.5pt; }}
/* ---------- the vessel workbench (decision 0019) */
QFrame#Intel {{ background: {intel_bg}; border-left: 1px solid {p.border}; }}
QToolButton#IntelToggle {{ color: {p.muted}; background: transparent; border: none; font-size: 15pt;
    min-width: 26px; min-height: 40px; }}
QToolButton#IntelToggle:hover {{ color: {p.accent}; }}
#IntelList {{ background: transparent; }}
#IntelKicker {{ color: {p.accent}; font-size: 9pt; font-weight: 600; }}
#IntelHeading {{ color: {p.text}; font-size: 15pt; font-weight: 600; }}
#IntelSub {{ color: {p.muted}; font-size: 9.5pt; }}
QFrame#InsightInput {{ background: transparent; border: 1px dashed {p.border}; border-radius: 10px; }}
QFrame#InsightCalc {{ background: {p.panel_alt}; border: 1px solid {p.border}; border-radius: 10px; }}
QFrame#InsightAdvice {{ background: {p.shallow}; border: 1px solid {p.accent}; border-radius: 10px; }}
#TagInput {{ color: {p.muted}; border: 1px solid {p.border}; border-radius: 8px; padding: 1px 8px; font-size: 8pt; }}
#TagCalc {{ color: {p.text}; background: {p.panel}; border-radius: 8px; padding: 1px 8px; font-size: 8pt; }}
#TagAdvice {{ color: {p.accent_text}; background: {p.accent}; border-radius: 8px; padding: 1px 8px; font-size: 8pt;
    font-weight: 600; }}
#InsightTitle {{ color: {p.muted}; font-size: 9.5pt; }}
#InsightValue {{ color: {p.text}; font-size: 17pt; font-weight: 600; }}
#InsightText {{ color: {p.text}; font-size: 9.5pt; }}
QFrame#SettingsCard {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 14px; }}
#SettingsTitle {{ color: {p.text}; font-size: 15pt; font-weight: 600; padding-bottom: 6px; }}
#SettingLabel {{ color: {p.text}; font-size: 11pt; }}
#SettingVersion {{ color: {p.faint}; font-size: 9pt; }}
QFrame#Rule {{ background: {p.border}; border: none; }}
#InfoDot {{ color: {p.faint}; font-size: 13pt; padding-left: 4px; }}
#InfoDot:hover {{ color: {p.accent}; }}
/* ---------- first launch, accounts, tour (decision 0015) */
#WelBrand {{ color: {p.muted}; font-size: 10pt; font-weight: 600; }}
#WelTitle {{ font-size: 30pt; font-weight: 700; color: {p.text}; }}
#WelSub {{ font-size: 12.5pt; color: {p.muted}; }}
QFrame#WelCard {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 18px; }}
QPushButton#AuthTab {{ background: transparent; border: none; border-bottom: 2px solid {p.border}; color: {p.muted};
    padding: 8px 14px; font-size: 10.5pt; }}
QPushButton#AuthTab:checked {{ color: {p.accent}; border-bottom: 3px solid {p.accent}; font-weight: 600; }}
QPushButton#AuthTab:hover {{ color: {p.text}; }}
QLineEdit#Auth {{ font-size: 11pt; padding: 9px 12px; border-radius: 8px; }}
#AuthLabel {{ color: {p.muted}; font-size: 9pt; font-weight: 600; }}
#AuthError {{ color: {p.bad}; font-size: 9.5pt; }}
#AuthText {{ color: {p.text}; font-size: 10.5pt; }}
#AuthSmall, QCheckBox#AuthSmall {{ color: {p.muted}; font-size: 9pt; }}
QPushButton#UserChip {{ background: {p.panel_alt}; border: 1px solid {p.border}; border-radius: 16px; padding: 6px 12px;
    color: {p.text}; }}
QPushButton#UserChip:hover {{ border-color: {p.accent}; }}
#RecoveryCode {{ font-family: "Consolas", "SF Mono", "DejaVu Sans Mono", monospace; font-size: 22pt; font-weight: 700;
    letter-spacing: 3px; color: {p.accent}; border: 2px dashed {p.accent}; border-radius: 12px; padding: 16px;
    background: {p.shallow}; }}
QPushButton#Tile {{ background: {p.panel_alt}; border: 2px solid {p.border}; border-radius: 14px; color: {p.text};
    font-size: 10.5pt; font-weight: 600; padding-bottom: 10px; text-align: center; }}
QPushButton#Tile:hover {{ border-color: {p.faint}; }}
QPushButton#Tile:checked {{ border: 3px solid {p.accent}; background: {p.shallow}; }}
QToolButton#Eye {{ background: transparent; border: 1px solid {p.border}; border-radius: 8px; min-width: 34px;
    min-height: 34px; }}
QToolButton#Eye:checked {{ border-color: {p.accent}; }}
QToolButton#AccountChip {{ background: {p.accent}; color: {p.accent_text}; border: none; border-radius: 15px;
    min-width: 30px; min-height: 30px; padding: 0 8px; font-weight: 700; font-size: 9pt; }}
QToolButton#HelpChip {{ background: transparent; color: {p.muted}; border: 1px solid {p.border}; border-radius: 13px;
    min-width: 26px; min-height: 26px; font-weight: 700; }}
QToolButton#HelpChip:hover {{ color: {p.accent}; border-color: {p.accent}; }}
QToolButton#HelpChip::menu-indicator {{ image: none; width: 0; }}
QToolButton#AccountChip::menu-indicator {{ image: none; width: 0; }}
QFrame#TourBubble {{ background: {p.panel}; border: 2px solid {p.accent}; border-radius: 14px; }}
#TourCount {{ color: {p.accent}; font-size: 9pt; font-weight: 600; }}
#TourTitle {{ font-size: 13pt; font-weight: 700; color: {p.text}; }}
#TourText {{ font-size: 10.5pt; color: {p.muted}; }}
QTextBrowser#Terms {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 8px; padding: 14px;
    font-size: 10.5pt; }}
QToolButton#ViewChip {{ color: {p.faint}; background: {p.panel}; border: 1px solid {p.border}; border-radius: 4px;
    min-width: 22px; min-height: 20px; padding: 0 3px; font-size: 10pt; }}
QToolButton#ViewChip:hover {{ color: {p.accent}; border-color: {p.accent}; }}
QToolButton#ViewChip:checked {{ color: {p.accent_text}; background: {p.accent}; border-color: {p.accent}; }}
QProgressBar {{ border: none; background: {p.panel_alt}; border-radius: 3px; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 3px; }}
QToolButton#Reset:hover {{ color: {p.accent}; border-color: {p.accent}; }}
#DetailTitle {{ font-size: 14pt; font-weight: 700; color: {p.text}; }}
#FactValue {{ color: {p.text}; font-size: 9.5pt; }}
#Warning {{ background: {p.panel_alt}; border-left: 3px solid {p.warn}; border-radius: 3px; padding: 8px 12px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {p.faint}; border-radius: 3px; background: {p.panel_alt}; }}
QCheckBox::indicator:checked {{ background: {p.panel}; border: 1px solid {p.accent}; image: url("{tick}"); }}
QCheckBox::indicator:hover {{ border-color: {p.accent}; }}

QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{
  background: {p.panel}; border: 1px solid {p.border}; border-radius: 5px; padding: 6px 9px;
  selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QLineEdit#Search {{ font-size: 12pt; padding: 10px 14px; border-radius: 8px; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {p.accent}; }}
QDoubleSpinBox, QSpinBox {{ font-weight: 600; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button, QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {p.panel}; border: 1px solid {p.border}; selection-background-color: {p.panel_alt};
  selection-color: {p.text}; }}

QPushButton {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 5px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {p.accent}; color: {p.accent}; }}
QPushButton:disabled {{ color: {p.faint}; }}
QPushButton#Primary {{ background: {p.accent}; color: {p.accent_text}; border: none; font-weight: 600; padding: 9px 20px; }}
QPushButton#Primary:hover {{ background: {p.text}; color: {p.bg}; }}
QPushButton#Primary:disabled {{ background: {p.panel_alt}; color: {p.faint}; border: 1px solid {p.border}; }}
QPushButton#Chosen {{ background: {p.shallow}; color: {p.good}; border: 1px solid {p.good}; font-weight: 600; padding: 9px 20px; }}
QPushButton#Ghost {{ background: transparent; border: none; color: {p.muted}; padding: 9px 14px; }}
QPushButton#Ghost:hover {{ color: {p.accent}; }}
QPushButton#Segment {{ border-radius: 0; padding: 4px 12px; min-width: 34px; }}
QPushButton#Segment:checked {{ background: {p.accent}; color: {p.accent_text}; border-color: {p.accent}; font-weight: 600; }}
QPushButton#SegmentSmall {{ border-radius: 0; padding: 3px 9px; font-size: 8pt; min-width: 26px; }}
QPushButton#SegmentSmall:checked {{ background: {p.shallow}; color: {p.accent}; border-color: {p.accent}; font-weight: 700; }}
QPushButton#Preset {{ text-align: left; padding: 10px 12px; border-radius: 8px; background: {p.panel}; font-size: 9.5pt; }}
QPushButton#Preset:checked {{ border: 2px solid {p.accent}; background: {p.shallow}; color: {p.text}; font-weight: 600; }}
QPushButton#Choice {{ border-radius: 0; padding: 8px 16px; }}
QPushButton#Choice:checked {{ background: {p.accent}; color: {p.accent_text}; border-color: {p.accent}; }}

QTableView::item:selected, QTableWidget::item:selected {{ background: {p.accent}; color: {p.accent_text}; }}
QSplitter::handle {{ background: transparent; width: 14px; }}
QTableView, QTableWidget {{ background: {p.panel}; alternate-background-color: {p.panel_alt}; border: 1px solid {p.border};
  gridline-color: {p.grid}; border-radius: 6px; }}
QHeaderView::section {{ background: {p.panel_alt}; color: {p.muted}; border: none; border-bottom: 1px solid {p.border};
  padding: 7px 8px; font-size: 8pt; font-weight: 700; }}
QTableCornerButton::section {{ background: {p.panel_alt}; border: none; }}

QTabBar::tab {{ background: transparent; color: {p.muted}; padding: 8px 16px; border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 2px solid {p.accent}; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 5px; min-width: 30px; }}
QMenu {{ background: {p.panel}; border: 1px solid {p.border}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 4px; }}
QMenu::item:selected {{ background: {p.shallow}; color: {p.accent}; }}
QToolTip {{ background: {p.panel}; color: {p.text}; border: 1px solid {p.border}; padding: 6px; }}
QStatusBar {{ background: {p.sidebar}; color: {p.muted}; }}
"""
