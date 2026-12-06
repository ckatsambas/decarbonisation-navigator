"""Visual identity (decisions 0022, 0023).

'Glacier' (light): only colours taken from a photograph of the Earth from orbit: the frame in ocean
blue and the charcoal of space, the work on a cloud-white sheet with ice-white cards and deep-ocean
ink, steel blue for selections, the grey sand of land as the second neutral. Limits and the first
option take the deepest ocean ink (the photograph has no warm colour). 'Terrain' (dark, default): near-black with a green
cast, mint for the data, and orange only as the exception (limits and the option that comes first).
Colours are flat: no gradients. Every colour in the interface comes from the palette or from the
categorical set in `maps`. The regimes keep fixed shades of one hue in every chart.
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
    accent2: str = "#3FD0C9"      # second accent (the destination on the route)
    hero_a: str = "#178C8A"       # the highlight card and primary buttons
    hero_b: str = "#178C8A"
    hero_text: str = "#FFFFFF"    # text on the highlight colour
    sheet: str = "#101312"        # the surface the step's work sits on
    chrome_text: str = "#E9EFEB"  # text on the frame (top bar, step bar, lobby)
    chrome_muted: str = "#94A39B"
    chrome2: str = "#0B0D0C"      # a second frame shade (bottom bar)
    chrome_accent: str = "#3DDCAA"  # the route line on the frame
    alert: str = "#C2493A"        # limits and the option that comes first
    ramp_hue: float = 0.44        # one-hue pictures: hue, saturation, lightness from → to
    ramp_sat: float = 0.6
    ramp_l: tuple[float, float] = (0.86, 0.36)
    cats: tuple[str, ...] = ()          # the categorical set for options; empty = the shared set in `maps`
    families: tuple[str, ...] = ()      # money, climate, technology, operations, regulation; empty = shared


TERRAIN = Palette(                     # terrain at night: green-black, mint data, orange as the exception
    name="dark", bg="#0B0D0C", sidebar="#080A09", panel="#161B19", panel_alt="#1D2320",
    border="#28302C", text="#E9EFEB", muted="#97A69E", faint="#5C6862",
    accent="#3DDCAA", accent_text="#04140D", good="#7FE0A6", warn="#F2913D", bad="#F0605A",
    grid="#1F2623", ets="#C3F5E2", fueleu="#4FD6A6", imo="#1E8C6B",
    contour="#141A17", shallow="#11302A", accent2="#3DDCAA", hero_a="#2BC495", hero_b="#2BC495",
    hero_text="#04140D", sheet="#101412", chrome_text="#E9EFEB", chrome_muted="#8E9C95", chrome2="#090B0A",
    alert="#F2913D", ramp_hue=0.44, ramp_sat=0.62, ramp_l=(0.86, 0.34))

GLACIER = Palette(                     # the Earth from orbit: cloud white, ice, steel blue, ocean, space, land
    name="light", bg="#2F3F4B", sidebar="#1F2328", panel="#F7F9FA", panel_alt="#E3E9ED",
    border="#CAD5DC", text="#1E2A33", muted="#52626E", faint="#8D9CA7",
    accent="#46677F", accent_text="#FFFFFF", good="#5E8399", warn="#8F8574", bad="#1E2A33",
    grid="#E1E7EB", ets="#2C4354", fueleu="#6F8EA3", imo="#B3C7D4",
    contour="#3A4B58", shallow="#DCE6EC", accent2="#46677F", hero_a="#3E5C72", hero_b="#3E5C72",
    hero_text="#FFFFFF", sheet="#EDF1F3", chrome_text="#EEF2F4", chrome_muted="#A3B5C2", chrome2="#252E36",
    chrome_accent="#C9DCE7", alert="#1E2A33", ramp_hue=0.57, ramp_sat=0.26, ramp_l=(0.22, 0.80),
    cats=("#46677F", "#8C8A84", "#9FB9CA", "#2F3F4B", "#B5ADA0", "#6F8EA3", "#5A5F66", "#C9D6DE"),
    families=("#8C8A84", "#46677F", "#9FB9CA", "#2F3F4B", "#B5ADA0"))

OLIVE = GLACIER                        # name of decision 0022, kept for callers

DEEP, HARBOUR = TERRAIN, GLACIER         # names of decision 0020, kept for callers
CHART, NIGHT = GLACIER, TERRAIN           # old names, kept for callers

PALETTES = {p.name: p for p in (GLACIER, TERRAIN)}
DEFAULT = TERRAIN
_current: Palette = DEFAULT


def current() -> Palette:
    return _current


def set_current(p: Palette) -> None:
    global _current
    _current = p


def c(name: str) -> QColor:
    return QColor(getattr(_current, name))


FAMILIES = ["Manrope", "IBM Plex Sans", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Noto Sans", "DejaVu Sans"]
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


def rgba(hex_color: str, a: float) -> str:
    q = QColor(hex_color)
    return f"rgba({q.red()}, {q.green()}, {q.blue()}, {int(a * 255)})"


def lift(hex_color: str, k: int) -> str:
    """A little lighter (k > 100) or darker (k < 100)."""
    q = QColor(hex_color)
    return (q.lighter(k) if k >= 100 else q.darker(int(10000 / k))).name()


def hero(p: Palette, horizontal: bool = False) -> str:
    """The highlight colour: one solid colour, no gradients (decision 0020)."""
    return p.hero_a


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
    dark = p.name == "dark"
    intel_bg = p.sheet
    hero_g, hero_h = hero(p), hero(p, True)
    hover_g = lift(p.hero_a, 112)
    # sharp and translucent (decision 0024): glass panels over a faint dot grid, hairline edges, tight radii
    panel_g = rgba("#FFFFFF", 0.035) if dark else rgba("#FFFFFF", 0.78)
    tint = rgba(p.accent, 0.13 if dark else 0.10)                # a pick or a highlight: tinted, not filled
    tint_edge = rgba(p.accent, 0.55 if dark else 0.45)
    edge = rgba("#FFFFFF", 0.08) if dark else rgba(p.text, 0.11)
    glow = p.bg
    return f"""
* {{ outline: 0; }}
QWidget {{ color: {p.text}; }}
QMainWindow {{ background: {p.bg}; }}
#Lobby, #ProjectBody {{ background: {glow}; }}
/* the step's work sits on a sheet framed by the app's colours (decision 0022) */
QScrollArea#Page {{ background: {p.sheet}; border: none; border-top-left-radius: 14px; border-top-right-radius: 14px; }}
QScrollArea#Page > QWidget, #Content {{ background: transparent; }}

/* ---------- top bar */
#TopBar {{ background: {p.sidebar}; border: none; }}
#TopBar QLabel, #TopBar QLineEdit, #TopBar QPushButton {{ color: {p.chrome_text}; }}
#TopBar #WordmarkSub, #TopBar #TopLabel, #TopBar #Saved, #TopBar QPushButton#Back {{ color: {p.chrome_muted}; }}
#TopBar QToolButton#HelpChip {{ color: {p.chrome_muted}; border-color: {rgba(p.chrome_muted, 0.5)}; }}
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
QFrame#Card {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 12px; }}
QFrame#Card:hover {{ border: 1px solid {rgba(p.accent, 0.7)}; }}
#CardTitle {{ font-size: 12.5pt; font-weight: 600; }}
#CardMeta {{ color: {p.muted}; font-size: 9pt; }}
#CardValue {{ font-size: 18pt; font-weight: 600; color: {p.text}; }}
#CardValueLabel {{ color: {p.muted}; font-size: 8.5pt; }}
QFrame#NewCard {{ background: {rgba(p.chrome_accent, 0.10)}; border: 1px solid {rgba(p.chrome_accent, 0.45)}; border-radius: 12px; }}
QFrame#NewCard:hover {{ background: {rgba(p.chrome_accent, 0.18)}; }}
QFrame#NewCard QLabel {{ color: {p.chrome_muted}; }}
QFrame#NewCard #NewCardTitle {{ font-size: 14pt; font-weight: 600; color: {p.chrome_text}; }}
QToolButton#CardMenu {{ border: none; background: transparent; color: {p.faint}; font-size: 14pt; padding: 0 4px; }}
QToolButton#CardMenu:hover {{ color: {p.accent}; }}
QToolButton#CardMenu::menu-indicator {{ image: none; }}
#Footer {{ color: {p.faint}; font-size: 8.5pt; }}
#Lobby #Hero, #Lobby #SectionTitle {{ color: {p.chrome_text}; }}
#Lobby #HeroLede, #Lobby #Footer, #Lobby QPushButton#Ghost {{ color: {p.chrome_muted}; }}
#Lobby QPushButton#Link {{ color: {p.chrome_text}; }}
QPushButton#Link {{ background: transparent; border: none; color: {p.accent}; padding: 0; font-size: 8.5pt; }}
QPushButton#Link:hover {{ text-decoration: underline; }}

/* ---------- project: steps */
#StepBar {{ background: {p.bg}; border: none; }}
#NavBar {{ background: {p.chrome2}; border: none; }}
#NavBar QLabel, #NavBar QPushButton#Ghost {{ color: {p.chrome_muted}; }}
#NavBar QPushButton#Ghost:hover {{ color: {p.chrome_text}; }}
QPushButton#MapToggle {{ background: transparent; border: 1px solid {rgba(p.chrome_muted, 0.4)}; border-radius: 8px;
  padding: 6px 16px; color: {p.chrome_muted}; font-weight: 600; }}
QPushButton#MapToggle:hover {{ color: {p.chrome_text}; border-color: {p.chrome_text}; }}
QPushButton#MapToggle:checked {{ background: {rgba(p.chrome_accent, 0.16)}; color: {p.chrome_text};
  border: 1px solid {rgba(p.chrome_accent, 0.7)}; }}
#RulesNotice {{ background: {p.panel}; border: none; border-top: 1px solid {p.border}; border-bottom: 1px solid {p.border}; }}
#RulesNotice QLabel {{ color: {p.text}; font-size: 10pt; }}
#RulesNotice QPushButton#Ghost {{ color: {p.muted}; }}
#RulesNotice QPushButton#Ghost:hover {{ color: {p.text}; }}
#StepHint {{ color: {p.faint}; font-size: 9pt; }}
#Question {{ font-size: 24pt; font-weight: 700; letter-spacing: -0.3px; }}
#QuestionLede {{ color: {p.muted}; font-size: 10.5pt; }}
#Sentence {{ font-size: 11.5pt; font-weight: 500; color: {p.text}; background: {tint}; border: 1px solid {tint_edge};
  border-radius: 10px; padding: 14px 18px; }}
#BigNumber {{ font-size: 26pt; font-weight: 700; letter-spacing: -0.4px; }}
#BigLabel {{ color: {p.muted}; font-size: 9pt; font-weight: 600; }}
#BigSub {{ color: {p.faint}; font-size: 8.5pt; }}
#Upcoming {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 10px; padding: 26px; }}
#Badge {{ color: {p.accent}; background: {p.shallow}; border-radius: 9px; padding: 2px 10px; font-size: 8pt; font-weight: 700;
  letter-spacing: 1px; }}

/* ---------- shared content */
#PageTitle {{ font-size: 17pt; font-weight: 600; }}
#PageLede {{ color: {p.muted}; font-size: 10pt; }}
#Panel {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 12px; }}
#PanelTitle {{ color: {p.muted}; font-size: 10pt; font-weight: 600; letter-spacing: 0.2px; padding-bottom: 4px; }}
#Muted {{ color: {p.muted}; }}
#Faint {{ color: {p.faint}; font-size: 8.5pt; }}
#KpiLabel {{ color: {p.muted}; font-size: 8.5pt; }}
#KpiValue {{ font-size: 21pt; font-weight: 600; letter-spacing: -0.3px; }}
#Placeholder {{ background: {p.panel}; border: 1px dashed {p.border}; border-radius: 6px; padding: 24px; color: {p.muted}; }}
QToolButton#ReadMore {{ border: none; background: transparent; color: {p.faint}; font-size: 8.5pt; padding: 0; }}
QToolButton#ReadMore:hover, QToolButton#ReadMore:checked {{ color: {p.accent}; }}
#ReadMoreBody {{ color: {p.muted}; font-size: 8.5pt; background: {panel_g}; border: 1px solid {edge}; border-radius: 8px;
  padding: 10px 12px; }}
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
QPushButton#MethodCard, QPushButton#MethodCardMain {{ background: {panel_g}; border: 1px solid {edge};
    border-radius: 12px; text-align: left; padding: 0; }}
QPushButton#MethodCardMain {{ border: 2px solid {p.accent}; background: {p.shallow}; }}
QPushButton#MethodCard:hover, QPushButton#MethodCardMain:hover {{ border: 2px solid {p.accent}; }}
#MethodShort {{ color: {p.text}; font-size: 30pt; font-weight: 800; letter-spacing: 3px; }}
#MethodFull {{ color: {p.muted}; font-size: 10pt; }}
#MethodLevel {{ color: {p.muted}; font-size: 9pt; font-weight: 600; }}
#MethodLevelMain {{ color: {p.accent}; font-size: 9pt; font-weight: 600; }}
#MethodBadge {{ color: {p.hero_text}; background: {hero_h}; border-radius: 8px; padding: 3px 10px;
    font-weight: 800; font-size: 10pt; letter-spacing: 1.5px; }}
QPushButton#StepPill {{ border-radius: 8px; min-height: 16px; padding: 5px 16px; font-weight: 600; font-size: 9pt;
    border: 1px solid {p.border}; background: {p.panel}; color: {p.faint}; }}
QPushButton#StepPill[state="current"] {{ background: {tint}; color: {p.text}; border: 1px solid {tint_edge};
    border-radius: 8px; }}
QPushButton#StepPill[state="done"] {{ color: {p.accent}; border: 1px solid {p.accent}; }}
QPushButton#StepPill:hover {{ border: 1px solid {p.accent}; }}
#StepLine {{ background: {p.border}; }}
QFrame#StageRow {{ background: transparent; border: 1px solid {edge}; border-radius: 12px; }}
QFrame#StageRowCurrent {{ background: {rgba(p.accent, 0.04)}; border: 1px solid {tint_edge}; border-radius: 12px; }}
#StageNum, #StageNumDone {{ min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; border-radius: 14px;
    font-weight: 700; font-size: 10pt; }}
#StageNum {{ background: {tint}; color: {p.accent}; border: 1px solid {tint_edge}; }}
#StageNumDone {{ background: {p.panel_alt}; color: {p.muted}; border: 1px solid {p.border}; }}
#StageQuestion {{ color: {p.text}; font-size: 16pt; font-weight: 700; padding: 4px 0 2px 2px; }}
#StageSay {{ color: {p.muted}; font-size: 10.5pt; }}
/* ---------- the vessel workbench (decision 0019) */
QFrame#Intel {{ background: {intel_bg}; border-left: 1px solid {edge}; }}
QToolButton#IntelToggle {{ color: {p.muted}; background: transparent; border: none; font-size: 15pt;
    min-width: 26px; min-height: 40px; }}
QToolButton#IntelToggle:hover {{ color: {p.accent}; }}
#IntelList {{ background: transparent; }}
#IntelKicker {{ color: {p.accent}; font-size: 9pt; font-weight: 600; }}
#IntelHeading {{ color: {p.text}; font-size: 15pt; font-weight: 600; }}
#IntelSub {{ color: {p.muted}; font-size: 9.5pt; }}
QFrame#InsightInput {{ background: transparent; border: 1px dashed {edge}; border-radius: 10px; }}
QFrame#InsightCalc {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 10px; }}
QFrame#InsightAdvice {{ background: {tint}; border: 1px solid {tint_edge}; border-radius: 10px; }}
QFrame#InsightAdvice QLabel {{ color: {p.text}; }}
#TagInput {{ color: {p.muted}; border: 1px solid {p.border}; border-radius: 8px; padding: 1px 8px; font-size: 8pt; }}
#TagCalc {{ color: {p.text}; background: {p.panel}; border-radius: 8px; padding: 1px 8px; font-size: 8pt; }}
#TagAdvice {{ color: {p.accent}; background: {tint}; border-radius: 8px; padding: 1px 8px; font-size: 8pt;
    font-weight: 600; }}
#InsightTitle {{ color: {p.muted}; font-size: 9.5pt; }}
#InsightValue {{ color: {p.text}; font-size: 17pt; font-weight: 600; }}
#InsightText {{ color: {p.text}; font-size: 9.5pt; }}
QFrame#SettingsCard {{ background: {p.panel}; border: 1px solid {edge}; border-radius: 12px; }}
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
QFrame#WelCard {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 14px; }}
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
QToolButton#AccountChip {{ background: {hero_g}; color: {p.hero_text}; border: none; border-radius: 15px;
    min-width: 30px; min-height: 30px; padding: 0 8px; font-weight: 700; font-size: 9pt; }}
QToolButton#HelpChip {{ background: transparent; color: {p.muted}; border: 1px solid {p.border}; border-radius: 13px;
    min-width: 26px; min-height: 26px; font-weight: 700; }}
QToolButton#HelpChip:hover {{ color: {p.accent}; border-color: {p.accent}; }}
QToolButton#HelpChip::menu-indicator {{ image: none; width: 0; }}
QToolButton#AccountChip::menu-indicator {{ image: none; width: 0; }}
QFrame#TourBubble {{ background: {p.panel}; border: 1px solid {p.accent}; border-radius: 10px; }}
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
QProgressBar::chunk {{ background: {hero_h}; border-radius: 3px; }}
QToolButton#Reset:hover {{ color: {p.accent}; border-color: {p.accent}; }}
#DetailTitle {{ font-size: 14pt; font-weight: 700; color: {p.text}; }}
#FactValue {{ color: {p.text}; font-size: 9.5pt; }}
#Warning {{ background: {rgba(p.warn, 0.12)}; border: 1px solid {rgba(p.warn, 0.35)}; border-radius: 12px; padding: 10px 14px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {p.faint}; border-radius: 5px; background: {p.panel_alt}; }}
QCheckBox::indicator:checked {{ background: {p.panel}; border: 1px solid {p.accent}; image: url("{tick}"); }}
QCheckBox::indicator:hover {{ border-color: {p.accent}; }}

QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{
  background: {panel_g}; border: 1px solid {edge}; border-radius: 8px; padding: 7px 11px;
  selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QLineEdit#Search {{ font-size: 12pt; padding: 11px 15px; border-radius: 10px; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {p.accent}; }}
QDoubleSpinBox, QSpinBox {{ font-weight: 600; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button, QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {p.panel}; border: 1px solid {edge}; border-radius: 8px; padding: 4px;
  selection-background-color: {p.shallow};
  selection-color: {p.text}; }}

QPushButton {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {p.accent}; color: {p.accent}; }}
QPushButton:disabled {{ color: {p.faint}; }}
QPushButton#Primary {{ background: {hero_h}; color: {p.hero_text}; border: none; border-radius: 8px; font-weight: 600;
  padding: 10px 22px; }}
QPushButton#Primary:hover {{ background: {hover_g}; color: {p.hero_text}; }}
QPushButton#Primary:disabled {{ background: {p.panel_alt}; color: {p.faint}; border: 1px solid {p.border}; }}
QPushButton#Chosen {{ background: {rgba(p.good, 0.14)}; color: {p.good}; border: 1px solid {rgba(p.good, 0.5)}; border-radius: 8px;
  font-weight: 600; padding: 10px 22px; }}
QPushButton#Ghost {{ background: transparent; border: none; color: {p.muted}; padding: 9px 14px; }}
QPushButton#Ghost:hover {{ color: {p.accent}; }}
#Track {{ background: {panel_g}; border: 1px solid {edge}; border-radius: 9px; }}
QPushButton#Segment, QPushButton#Choice {{ background: transparent; border: 1px solid transparent; border-radius: 6px;
  padding: 6px 15px;
  min-width: 34px; color: {p.muted}; }}
QPushButton#Segment:hover, QPushButton#Choice:hover {{ color: {p.text}; background: {rgba(p.accent, 0.10)}; }}
QPushButton#Segment:checked, QPushButton#Choice:checked {{ background: {tint}; color: {p.text}; border: 1px solid {tint_edge};
  font-weight: 600; }}
QPushButton#SegmentSmall {{ background: transparent; border: none; border-radius: 8px; padding: 3px 9px; font-size: 8pt;
  min-width: 26px; color: {p.muted}; }}
QPushButton#SegmentSmall:checked {{ background: {p.shallow}; color: {p.accent}; font-weight: 700; }}
QPushButton#Preset {{ text-align: left; padding: 12px 14px; border-radius: 10px; background: {panel_g}; border: 1px solid {edge};
  font-size: 9.5pt; }}
QPushButton#Preset:checked {{ border: 1px solid {p.accent}; background: {p.shallow}; color: {p.text}; font-weight: 600; }}

QTableView::item:selected, QTableWidget::item:selected {{ background: {rgba(p.accent, 0.22)}; color: {p.text}; }}
QSplitter::handle {{ background: transparent; width: 14px; }}
QTableView, QTableWidget {{ selection-background-color: {tint}; selection-color: {p.text}; }}
QTableView, QTableWidget {{ background: transparent; alternate-background-color: {rgba(p.text, 0.025)}; border: none;
  gridline-color: transparent; border-radius: 12px; }}
QHeaderView::section {{ background: transparent; color: {p.faint}; border: none; border-bottom: 1px solid {p.border};
  padding: 7px 8px; font-size: 8pt; font-weight: 700; }}
QTableCornerButton::section {{ background: transparent; border: none; }}
QHeaderView {{ background: transparent; border: none; }}

QTabBar::tab {{ background: transparent; color: {p.muted}; padding: 8px 16px; border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 2px solid {p.accent}; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 5px; min-width: 30px; }}
QMenu {{ background: {p.panel}; border: 1px solid {edge}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px; border-radius: 8px; }}
QMenu::item:selected {{ background: {p.shallow}; color: {p.accent}; }}
QToolTip {{ background: {p.panel_alt}; color: {p.text}; border: 1px solid {p.border}; border-radius: 8px; padding: 8px; }}
QStatusBar {{ background: {p.sidebar}; color: {p.muted}; }}
"""
