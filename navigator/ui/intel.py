"""What each step means for the vessel: the cards of the intelligence panel (decision 0019).

Every card says what kind of figure it shows: an input (entered or chosen by the user), a calculated
result, or a recommendation. The texts are short; the numbers come from the steps themselves.
"""
from __future__ import annotations

import numpy as np

from ..engine.mcda import criteria as C
from ..engine.mcda import ranking as RK
from ..engine.mcda import wap as WAP
from ..i18n import eur_short as money
from ..i18n import num, pct, tr
from .widgets import size_label
from .workbench import Insight


def vessel_identity(pv) -> tuple[str, str]:
    """Name and one line of particulars for the rail."""
    st = pv.state
    model = getattr(pv.options_step, "model", None)
    if not st.has_ship or model is None:
        return "", tr("wb.no_vessel.hint")
    ship = model.profile.ship
    name = (pv.project.name if pv.project and pv.project.name else "") or ship.name or tr("wb.vessel")
    parts = [model.cls.label, size_label(model.cls)]
    if ship.build_year:
        parts.append(tr("wb.built", y=ship.build_year))
    if ship.imo:
        parts.append(f"IMO {ship.imo}")
    return name, " · ".join(parts)


def build(pv) -> tuple[str, str, list[Insight]]:
    i = pv.current
    name, _meta = vessel_identity(pv)
    heading = name or tr("wb.no_vessel")
    sub = tr(f"wb.sub.{i}")
    fn = (_vessel, _position, _measures, _priorities, _decision, _report)[i]
    try:
        items = fn(pv)
    except Exception:  # noqa: BLE001 - the panel never breaks a step
        items = []
    return heading, sub, items


def _vessel(pv) -> list[Insight]:
    if not pv.state.has_ship:
        return [Insight("advice", tr("wb.v.pick"), text=tr("wb.v.pick.text"))]
    model = pv.options_step.model
    prof, pw = model.profile, model.power
    have = {"type": bool(prof.ship.ship_type), "capacity": prof.capacity > 0, "distance": prof.distance_nm > 0,
            "fuel": bool(prof.fuel_mix), "power": pw.mcr_kw > 0, "built": bool(prof.ship.build_year)}
    missing = [tr(f"wb.v.f.{k}") for k, ok in have.items() if not ok]
    out = [Insight("input", tr("wb.v.data"), f"{sum(have.values())} / {len(have)}",
                   tr("wb.v.missing", items=", ".join(missing)) if missing else tr("wb.v.complete"))]
    out.append(Insight("calc", tr("wb.v.power"), f"{num(pw.mcr_kw)} kW · {num(pw.speed, 1)} kn",
                       tr("wb.v.power.text", nm=num(pw.distance_nm), h=num(pw.hours_sea))))
    out.append(Insight("advice", tr("wb.next"), text=tr("wb.v.next")))
    return out


def _position(pv) -> list[Insight]:
    pos = pv.position_step
    if not pos.results:
        return [Insight("advice", tr("wb.next"), text=tr("wb.v.pick.text"))]
    s = pos.summary()
    res = pos.results
    parts = {"ets": sum(x.ets.cost for x in res), "fueleu": sum(max(x.fueleu_cost, 0) for x in res),
             "nzf": sum(max(x.nzf.cost_eur, 0) for x in res)}
    total = sum(parts.values()) or 1.0
    top = max(parts, key=parts.get)
    out = [Insight("calc", tr("wb.p.total"), money(s.get("total_eur", 0)), tr("wb.p.total.text",
                                                                                 v=money(s.get("cost_2030", 0)))),
           Insight("calc", tr("wb.p.exposure"), f"{tr(f'wb.reg.{top}')} · {pct(parts[top] / total, 0)}",
                   tr("wb.p.exposure.text"))]
    if s.get("cii_2030"):
        out.append(Insight("calc", tr("wb.p.cii"), s["cii_2030"], tr("wb.p.cii.text")))
    out.append(Insight("advice", tr("wb.next"), text=tr("wb.p.next")))
    return out


def _measures(pv) -> list[Insight]:
    opt = pv.options_step
    ok = [r for r in opt.rows if r.ok]
    paying = [r for r in ok if r.app and r.app.npv > 0]
    picked = len(opt.shortlist) + len(opt.plans.chosen)
    out = [Insight("calc", tr("wb.m.fit"), tr("wb.m.fit.value", n=len(ok), of=len(opt.rows)),
                   tr("wb.m.pay", n=len(paying))),
           Insight("input", tr("wb.m.picked"), str(picked), tr("wb.m.picked.text"))]
    if ok:
        best = max(ok, key=lambda r: r.app.npv if r.app else -1e18)
        out.append(Insight("calc", tr("wb.m.best"), opt.alt_name(best.m.key), money(best.app.npv)))
    out.append(Insight("advice", tr("wb.next"), text=tr("wb.m.next0") if picked == 0 else tr("wb.m.next")))
    return out


def _priorities(pv) -> list[Insight]:
    pri = pv.priorities_step
    if pri.chosen is None:
        return [Insight("advice", tr("wb.r.pick"), text=tr("wb.r.pick.text"))]
    w = np.asarray(pri.global_weights())
    k = int(np.argmax(w))
    out = [Insight("calc", tr("wb.r.top"), pct(float(w[k]), 0),
                   tr("wb.r.top.text", c=tr(f"crit.{C.CRITERIA[k].key}")))]
    fam = pri.results.get("families")
    if isinstance(fam, WAP.WapResult):
        out.append(Insight("calc", tr("wb.r.stable"), tr(f"wb.r.asi.{fam.stability}"),
                           tr("wb.r.asi.text", asi=num(fam.asi, 2))))
    elif fam is not None:
        out.append(Insight("calc", tr("wb.r.consistent"), tr("wb.r.ok") if fam.acceptable else tr("wb.r.bad"),
                           tr("wb.r.cr", cr=num(fam.consistency, 2), limit=num(fam.threshold, 2))))
    out.append(Insight("advice", tr("wb.next"), text=tr("wb.r.next")))
    return out


def _decision(pv) -> list[Insight]:
    dec = pv.decision_step
    if not getattr(dec, "alts", None) or not hasattr(dec, "rankings"):
        return [Insight("advice", tr("wb.next"), text=tr("wb.d.wait"))]
    _mean, cons, _corr = RK.consensus(dec.rankings)
    b = int(np.argmin(cons))
    best = dec.alts[b]
    firsts = sum(1 for r in dec.rankings.values() if int(r.rank[b]) == 1)
    name = pv.options_step.alt_name(best.key) if best.key != C.DO_NOTHING else tr("dec.do_nothing")
    out = [Insight("advice", tr("wb.d.best"), name, tr("wb.d.best.text", n=firsts, of=len(dec.rankings)))]
    if dec.smaa is not None and len(dec.smaa.first_rank) == len(dec.alts):
        out.append(Insight("calc", tr("wb.d.smaa"), pct(float(dec.smaa.first_rank[b]), 0), tr("wb.d.smaa.text")))
    else:
        out.append(Insight("advice", tr("wb.d.smaa"), text=tr("wb.d.smaa.run")))
    out.append(Insight("input", tr("wb.d.options"), str(len(dec.alts)), tr("wb.d.options.text")))
    return out


def _report(pv) -> list[Insight]:
    checks = {"ship": pv.state.has_ship, "position": bool(pv.position_step.results),
              "measures": len(pv.options_step.alternatives()) >= 2, "method": pv.priorities_step.chosen is not None,
              "ranking": hasattr(pv.decision_step, "rankings"), "smaa": pv.decision_step.smaa is not None}
    missing = [tr(f"wb.c.{k}") for k, ok in checks.items() if not ok]
    return [Insight("calc", tr("wb.c.title"), f"{sum(checks.values())} / {len(checks)}",
                    tr("wb.c.missing", items=", ".join(missing)) if missing else tr("wb.c.done")),
            Insight("advice", tr("wb.next"), text=tr("wb.c.next"))]
