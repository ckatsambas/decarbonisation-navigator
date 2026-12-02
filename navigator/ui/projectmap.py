"""What the node flows show (decision 0021): the whole project, and the detail inside step 2.

Project map: vessel → cost under each regulation → the cost of inaction → the measures picked →
the priorities that weigh them → the ranking → the report. Each column belongs to a step; a click
opens it. Links carry shares of money (cost), emissions (measures) or weight (priorities).
"""
from __future__ import annotations

import math

import numpy as np

from ..engine.mcda import criteria as C
from ..engine.mcda import ranking as RK
from ..i18n import eur_short, num, pct, tr
from . import theme
from .nodes import Graph, Link, Node


def _state(pv, step: int) -> str:
    reached = pv.project.reached if pv.project else 0
    open_until = min(max(reached, pv.current), pv.limit())
    if step > open_until:
        return "locked"
    return "current" if step == pv.current else "done"


def _cost_parts(results) -> dict[str, float]:
    return {"ets": sum(x.ets.cost for x in results), "fueleu": sum(max(x.fueleu_cost, 0) for x in results),
            "nzf": sum(max(x.nzf.cost_eur, 0) for x in results)}


REG = (("ets", "legend.ets_cost", "ets"), ("fueleu", "legend.fueleu", "fueleu"), ("nzf", "legend.nzf", "imo"))


def project_map(pv) -> Graph:
    p = theme.current()
    g = Graph(heads=[tr(f"map.head.{k}") for k in ("vessel", "exposure", "cost", "measures", "priorities",
                                                    "decision", "report")])
    # 0 the vessel
    from .intel import vessel_identity
    name, meta = vessel_identity(pv)
    model = getattr(pv.options_step, "model", None) if pv.state.has_ship else None
    co2 = model.profile.emissions.co2.total if model is not None else None
    g.nodes.append(Node("vessel", 0, tr("map.vessel"), name or tr("wb.no_vessel"),
                        tr("map.co2", t=num(co2)) if co2 else meta, _state(pv, 0), target=0))
    # 1-2 exposure and the cost of inaction
    res = pv.position_step.results if pv.state.has_ship else []
    parts = _cost_parts(res) if res else {}
    total = sum(parts.values())
    s1 = _state(pv, 1)
    for key, label, col in REG:
        v = parts.get(key, 0.0)
        share = v / total if total else 0.0
        g.nodes.append(Node(key, 1, tr(label), eur_short(v) if res else "–",
                            tr("map.share", p=pct(share, 0)) if res else "", s1, color=getattr(p, col), target=1))
        g.links.append(Link("vessel", key, share if res else 0.1, getattr(p, col) if res else None))
        g.links.append(Link(key, "total", share if res else 0.1, getattr(p, col) if res else None))
    g.nodes.append(Node("total", 2, tr("map.total"), eur_short(total) if res else "–",
                        tr("map.years", a=res[0].year, b=res[-1].year) if res else "", s1, target=1, big=True,
                        alert=bool(total)))
    # 3 the measures picked
    opt = pv.options_step
    s2 = _state(pv, 2)
    picked = [r for r in opt.rows if r.ok and r.m.key in opt.shortlist] if pv.state.has_ship else []
    picked.sort(key=lambda r: -float(r.cut[1]))
    mids = []
    for r in picked[:5]:
        mid = f"m:{r.m.key}"
        mids.append((mid, r.m.key))
        npv = r.app.npv if r.app else None
        g.nodes.append(Node(mid, 3, opt.alt_name(r.m.key), f"−{pct(float(r.cut[1]), 0)}",
                            tr("map.cut.sub", v=eur_short(npv)) if npv is not None else tr("map.cut.only"), s2,
                            target=2))
        g.links.append(Link("total", mid, min(1.0, float(r.cut[1]) * 1.4)))
    if len(picked) > 5:
        g.nodes.append(Node("m:more", 3, tr("map.measures"), tr("map.more", n=len(picked) - 5), "", s2, target=2))
        g.links.append(Link("total", "m:more", 0.08))
    if not picked:
        g.nodes.append(Node("m:none", 3, tr("map.measures"), tr("map.none"), tr("map.none.sub"), s2, target=2))
        g.links.append(Link("total", "m:none", 0.08))
    # 4 priorities
    pri = pv.priorities_step
    s3 = _state(pv, 3)
    cids = []
    if pri.chosen is not None:
        w = np.asarray(pri.global_weights(), float)
        for k in np.argsort(-w)[:4]:
            cid = f"c:{C.CRITERIA[k].key}"
            cids.append((cid, float(w[k])))
            g.nodes.append(Node(cid, 4, tr(f"crit.{C.CRITERIA[k].key}"), pct(float(w[k]), 0), tr("map.weight"), s3,
                                target=3))
    else:
        g.nodes.append(Node("c:none", 4, tr("map.priorities"), tr("map.method.none"), "", s3, target=3))
        cids.append(("c:none", 0.1))
    # 5 the ranking
    dec = pv.decision_step
    s4 = _state(pv, 4)
    rids = []
    if getattr(dec, "alts", None) and hasattr(dec, "rankings"):
        _mean, cons, _corr = RK.consensus(dec.rankings)
        for place, b in enumerate(np.argsort(cons)[:3], 1):
            alt = dec.alts[int(b)]
            nm = opt.alt_name(alt.key) if alt.key != C.DO_NOTHING else tr("dec.do_nothing")
            rid = f"r:{alt.key}"
            rids.append((rid, alt.key))
            g.nodes.append(Node(rid, 5, tr("map.rank", n=place), nm, "", s4, target=4, big=place == 1))
    else:
        g.nodes.append(Node("r:none", 5, tr("map.decision"), tr("map.rank.none"), "", s4, target=4))
        rids.append(("r:none", None))
    first = rids[0][0]
    # every measure is scored on every criterion, and every criterion weighs into the ranking: a thin mesh,
    # with the weight of each criterion carried to the first place
    for mid, _key in mids:
        for cid, _w in cids:
            g.links.append(Link(mid, cid, 0.02))
    for cid, w in cids:
        for rid, _k in rids:
            g.links.append(Link(cid, rid, w if rid == first else 0.02))
    # 6 the report
    s5 = _state(pv, 5)
    done = (pv.project.summary or {}).get("reported") if pv.project else None
    when = done[:10] if done else ""
    g.nodes.append(Node("report", 6, tr("map.report"),
                        tr("map.report.done") if done else tr("map.report.ready" if s5 != "locked" else "map.report.wait"),
                        when, s5, target=5))
    g.links.append(Link(first, "report", 0.2))
    return g


def exposure_graph(step) -> Graph:
    """Step 2 in detail: the vessel's emissions turned into the cost of each regulation, the total, and
    the milestones."""
    p = theme.current()
    res = step.results
    g = Graph(heads=[tr("map.head.vessel"), tr("map.head.regulation"), tr("map.head.total"), tr("map.head.milestones")])
    if not res:
        return g
    prof = step.inputs.profile()
    try:
        co2 = prof.emissions.co2.total
    except AttributeError:
        co2 = None
    g.nodes.append(Node("vessel", 0, tr("map.vessel"), tr("map.co2.short", t=num(co2)) if co2 else "–",
                        tr("map.co2.sub"), "done"))
    parts = _cost_parts(res)
    total = sum(parts.values())
    for key, label, col in REG:
        share = parts[key] / total if total else 0.0
        g.nodes.append(Node(key, 1, tr(label), eur_short(parts[key]), tr("map.share", p=pct(share, 0)), "done",
                            color=getattr(p, col)))
        g.links.append(Link("vessel", key, share, getattr(p, col)))
        g.links.append(Link(key, "total", share, getattr(p, col)))
    g.nodes.append(Node("total", 2, tr("map.total"), eur_short(total), tr("map.years", a=res[0].year, b=res[-1].year),
                        "current", big=True, alert=bool(total)))
    r = {x.year: x for x in res}
    for y in (2030, 2035):
        if y in r:
            g.nodes.append(Node(f"y{y}", 3, tr("kpi.year", year=y), eur_short(r[y].total_eur),
                                tr("map.of_total", p=pct(r[y].total_eur / total, 1)) if total else "", "done"))
            g.links.append(Link("total", f"y{y}", 0.12))
    c = r.get(2030).cii if 2030 in r else None
    if c is not None and not math.isnan(c.attained):
        g.nodes.append(Node("cii", 3, tr("kpi.cii", year=2030), c.rating, tr("map.cii.sub"), "done",
                            alert=c.rating in ("D", "E")))
        g.links.append(Link("total", "cii", 0.06))
    return g
