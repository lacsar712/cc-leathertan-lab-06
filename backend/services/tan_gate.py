# -*- coding: utf-8 -*-
"""联读门闩 · 皮革鞣制台。"""
from __future__ import annotations
from typing import Any
from db import connect


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "hides": conn.execute("SELECT * FROM raw_hide ORDER BY id DESC LIMIT 8").fetchall(),
        "limes": conn.execute("SELECT * FROM lime_unhair ORDER BY id DESC LIMIT 8").fetchall(),
        "pickles": conn.execute("SELECT * FROM pickle_bath ORDER BY id DESC LIMIT 8").fetchall(),
        "drums": conn.execute("SELECT * FROM tan_drum ORDER BY id DESC LIMIT 8").fetchall(),
        "neuts": conn.execute("SELECT * FROM neutral_retan ORDER BY id DESC LIMIT 8").fetchall(),
        "dyes": conn.execute("SELECT * FROM dye_fatliquor ORDER BY id DESC LIMIT 8").fetchall(),
        "dries": conn.execute("SELECT * FROM dry_set ORDER BY id DESC LIMIT 8").fetchall(),
        "certs": conn.execute("SELECT * FROM tan_cert ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    # lt06：总闸联读必须带分区缺口口径，不能只按“表中有行”给假绿
    from services import gapzone_svc
    gap_board = gapzone_svc.board()
    for g in gap_board.get("open_gaps", []):
        checks.append({
            "title": f"分区缺口:{g.get('slot_key')}",
            "ok": False,
            "detail": f"{g.get('reason') or '中和分区未齐'} · 戳={g.get('stamp_token')}",
        })
    gap_counts = gap_board.get("counts", {})
    summary_zh = (
        "联读齐套概览：八册在档 "
        + str(sum(1 for v in out.values() if v))
        + "/8；槽位 "
        + str(gap_counts.get("slots", 0))
        + "，齐套 "
        + str(gap_counts.get("complete", 0))
        + "，开放缺口 "
        + str(gap_counts.get("open_gap_slots", 0))
        + "（缺口槽染色写口已封、烘干不排杆绿）"
    )
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "gap": gap_board,
        "readiness": {
            "summary_zh": summary_zh,
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"] and str(c["title"]).startswith("分区缺口:"):
            items.append({"kind": "分区缺口", "ref": c["title"].split(":", 1)[1], "text": c["detail"]})
    for c in snap["readiness"]["checks"]:
        if not c["ok"] and not str(c["title"]).startswith("分区缺口:"):
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试硫", "试排", "试压", "试灰", "试酸", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '皮革鞣制台', "triage": t, "chain": '生皮点收 → 浸灰脱毛 → 软化浸酸 → 鞣制转鼓 → 中和复鞣 → 染色加脂 → 干燥定型 → 出厂鞣制签', "rules": rules_bundle()}
