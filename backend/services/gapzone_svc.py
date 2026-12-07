# -*- coding: utf-8 -*-
"""分区缺口台账 · 中和分区齐套口径（leathertan-06 切口）。

工程形态择定：**甲 —— 缺口分区在染色主写口同事务挡回**。
- 染色正式写口 ``dyes_svc.create_item`` 先问本服务 ``slot_completeness``，
  不齐则 ``record_gap`` 落缺口戳、把缘由回写中和分区详情，然后抛
  ``GapZoneBlocked``（ValueError 系，HTTP 400），主配色档零涨行。
- 乙形态的旁路心愿 / 影子草稿色条由 ``dyes_svc.submit_wish`` 落
  ``dye_wish`` / ``dye_shadow`` 隔离轨，只沉只读归档，**永不进入**
  ``dye_fatliquor`` 正式读集合，也不参与烘干排杆绿。

缺口戳不洗：同一槽位复用同一 ``stamp_token``，重复撞口只追加审计；
分区补齐后 ``reconcile`` 仅把台账状态置为“已补齐”并记录清除事件，
戳行与中和详情里的戳记一律保留。
"""
from __future__ import annotations

import re
import secrets
from typing import Any

from db import audit, connect, now_iso

ENGINEERING_FORM = "甲：缺口分区同事务挡回配色（乙旁路影子轨仅归档，不进正式读集合）"

#: 中和复鞣终态（封栏格）达成即视为分区齐套，可放行染色
NEUT_READY_STATUSES: tuple[str, ...] = ("已完成", "已封", "已签发")

GAP_OPEN = "缺口"
GAP_CLOSED = "已补齐"

_SLOT_SANITIZE = re.compile(r"[^A-Za-z0-9_.-]+")


class GapZoneError(ValueError):
    """分区缺口领域错误基类。"""
    code = "GAP_ZONE_ERROR"


def _stamp_token(slot: str) -> str:
    clean = _SLOT_SANITIZE.sub("-", str(slot).strip())[:48] or "SLOT"
    return f"GAP-{clean}-{secrets.token_hex(3)}"


def slot_completeness(slot: str | None) -> dict[str, Any]:
    """跨表口径判定一个槽位（drum_no）的中和分区是否齐套。"""
    key = str(slot or "").strip()
    with connect() as conn:
        neut_rows = conn.execute(
            "SELECT * FROM neutral_retan WHERE drum_no=? ORDER BY id", (key,)
        ).fetchall()
    neuts = [dict(r) for r in neut_rows]
    ready = [n for n in neuts if str(n.get("status") or "") in NEUT_READY_STATUSES]
    statuses = sorted({str(n.get("status") or "未知") for n in neuts})

    if not neuts:
        reason = "中和分区无分栏记录，缺中和复鞣整区（最后一格：中和记录栏）"
        missing = ["neut_record"]
    elif not ready:
        reason = (
            "中和分区还差最后一格（终态封栏）：在册状态="
            + ("/".join(statuses) if statuses else "空")
            + f"，须到达 {'/'.join(NEUT_READY_STATUSES)}"
        )
        missing = ["seal_cell"]
    else:
        reason = ""
        missing = []

    return {
        "slot": key,
        "complete": bool(ready),
        "neuts": neuts,
        "ready_neut_nos": [str(n.get("neut_no")) for n in ready],
        "neut_statuses": statuses,
        "missing": missing,
        "reason": reason,
    }


def slots_complete() -> list[dict[str, Any]]:
    """所有在中和册出现过的槽位的齐套判定（供烘干/对账跨表联查）。"""
    with connect() as conn:
        rows = conn.execute("SELECT DISTINCT drum_no AS s FROM neutral_retan").fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        slot = str(r["s"] or "").strip()
        if slot:
            out.append(slot_completeness(slot))
    return out


def get_gap(slot: str, *, open_only: bool = False) -> dict[str, Any] | None:
    key = str(slot or "").strip()
    sql = "SELECT * FROM gap_zone WHERE slot_key=?"
    args: list[Any] = [key]
    if open_only:
        sql += " AND status=?"
        args.append(GAP_OPEN)
    sql += " ORDER BY id DESC LIMIT 1"
    with connect() as conn:
        row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


def _writeback_neut_detail(slot: str, stamp: str, reason: str) -> list[int]:
    """把缺口缘由 + 戳号回写中和分区详情（neutral_retan.note），戳记不重复追加。"""
    changed: list[int] = []
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, note FROM neutral_retan WHERE drum_no=?", (slot,)
        ).fetchall()
        for r in rows:
            note = str(r["note"] or "")
            if stamp in note:
                continue
            mark = f"[缺口戳 {stamp}] {reason}"
            new_note = (note + " | " + mark) if note else mark
            conn.execute(
                "UPDATE neutral_retan SET note=?, updated_at=? WHERE id=?",
                (new_note, now_iso(), r["id"]),
            )
            changed.append(int(r["id"]))
        conn.commit()
    for rid in changed:
        audit("neutral_retan", rid, "gap_writeback",
              f"缺口缘由回写中和分区详情 slot={slot} stamp={stamp}", "gapzone")
    return changed


def record_gap(
    slot: str | None,
    reason: str,
    *,
    source: str = "scan",
    actor: str = "system",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """落/续一枚缺口戳并回写中和详情。同槽戳号稳定，重复调用不换戳、不洗史。"""
    key = str(slot or "").strip()
    if not key:
        raise GapZoneError("缺口槽位不能为空")
    reason = str(reason or "中和分区未齐套")
    ts = now_iso()

    existing = get_gap(key)
    if existing is not None:
        stamp = str(existing["stamp_token"])
        gap_id = int(existing["id"])
        first_seen = str(existing.get("first_seen_at") or ts)
        with connect() as conn:
            conn.execute(
                "UPDATE gap_zone SET reason=?, source=?, status=?, last_actor=?, "
                "updated_at=?, detail_json=? WHERE id=?",
                (reason, source, GAP_OPEN, actor or "system", ts,
                 _json(extra), gap_id),
            )
            conn.commit()
    else:
        stamp = _stamp_token(key)
        first_seen = ts
        with connect() as conn:
            cur = conn.execute(
                "INSERT INTO gap_zone(slot_key, stamp_token, gap_code, reason, source, "
                "status, last_actor, first_seen_at, updated_at, detail_json) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (key, stamp, "ZONE_INCOMPLETE", reason, source, GAP_OPEN,
                 actor or "system", first_seen, ts, _json(extra)),
            )
            conn.commit()
            gap_id = int(cur.lastrowid)

    _writeback_neut_detail(key, stamp, reason)
    audit(
        "gap_zone", gap_id, "gap_stamp",
        f"slot={key} source={source} stamp={stamp} reason={reason}",
        actor or "system",
    )
    row = get_gap(key)
    assert row is not None
    return row


def clear_gap(slot: str, *, actor: str = "reconcile") -> dict[str, Any] | None:
    """分区补齐后把缺口戳置为已补齐；台账行与戳号保留（不洗史）。"""
    row = get_gap(slot, open_only=True)
    if row is None:
        return None
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            "UPDATE gap_zone SET status=?, cleared_at=?, updated_at=?, last_actor=? WHERE id=?",
            (GAP_CLOSED, ts, ts, actor or "reconcile", int(row["id"])),
        )
        conn.commit()
    audit("gap_zone", int(row["id"]), "gap_clear",
          f"slot={slot} stamp={row['stamp_token']} 中和分区已齐套，缺口戳归档保留",
          actor or "reconcile")
    return get_gap(slot)


def _slot_counts(slot: str) -> dict[str, int]:
    out: dict[str, int] = {}
    queries = {
        "dye_rows": "SELECT COUNT(*) AS c FROM dye_fatliquor WHERE drum_no=?",
        "dry_rows": "SELECT COUNT(*) AS c FROM dry_set WHERE drum_no=?",
        "cert_rows": "SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=?",
        "cert_signed": ("SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=? "
                        "AND status IN ('已签发','已封')"),
        "shadow_rows": "SELECT COUNT(*) AS c FROM dye_shadow WHERE slot_key=?",
        "wish_rows": "SELECT COUNT(*) AS c FROM dye_wish WHERE slot_key=?",
    }
    with connect() as conn:
        for k, q in queries.items():
            out[k] = int(conn.execute(q, (slot,)).fetchone()["c"])
    return out


def reconcile(*, actor: str = "reconcile") -> dict[str, Any]:
    """齐套 × 染色跨表联查双写对账：逐槽判定、补戳/清戳、核对回写。"""
    known: set[str] = set()
    for table, col in (
        ("neutral_retan", "drum_no"),
        ("dye_fatliquor", "drum_no"),
        ("dry_set", "drum_no"),
        ("tan_cert", "drum_no"),
        ("tan_drum", "drum_no"),
        ("gap_zone", "slot_key"),
        ("dye_wish", "slot_key"),
        ("dye_shadow", "slot_key"),
    ):
        try:
            with connect() as conn:
                rows = conn.execute(f"SELECT DISTINCT {col} AS s FROM {table}").fetchall()
            for r in rows:
                if r["s"]:
                    known.add(str(r["s"]).strip())
        except Exception:
            # 旧库缺新表时不致命：该表不参与本次对账
            continue

    slot_views: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    cleared: list[str] = []
    mismatches: list[dict[str, str]] = []

    for slot in sorted(known):
        comp = slot_completeness(slot)
        counts = _slot_counts(slot)
        gap = get_gap(slot)
        if comp["complete"]:
            if gap and gap["status"] == GAP_OPEN:
                cleared_row = clear_gap(slot, actor=actor)
                gap = cleared_row
                cleared.append(slot)
        else:
            if not gap or gap["status"] == GAP_OPEN:
                gap = record_gap(slot, comp["reason"], source="reconcile", actor=actor)
            gaps.append(gap)
            # 双写对账：开放缺口必须在中和详情里能找到戳记回写
            with connect() as conn:
                note_rows = conn.execute(
                    "SELECT note FROM neutral_retan WHERE drum_no=?", (slot,)
                ).fetchall()
            notes = " ".join(str(r["note"] or "") for r in note_rows)
            if gap.get("stamp_token") not in notes:
                mismatches.append({
                    "slot": slot,
                    "issue": "缺口缘由未回写中和分区详情",
                    "stamp": str(gap.get("stamp_token") or ""),
                })
            # 签章不得预绑缺口槽
            if counts["cert_signed"] > 0:
                mismatches.append({
                    "slot": slot,
                    "issue": f"缺口槽存在 {counts['cert_signed']} 笔已签发/已封签章",
                    "stamp": str(gap.get("stamp_token") or ""),
                })
        slot_views.append({
            "slot": slot,
            "complete": comp["complete"],
            "reason": comp["reason"],
            "missing": comp["missing"],
            "neut_statuses": comp["neut_statuses"],
            "counts": counts,
            "gap": gap,
        })

    report = {
        "title": "分区缺口跨表对账",
        "form": ENGINEERING_FORM,
        "generated_at": now_iso(),
        "actor": actor,
        "slots": slot_views,
        "gaps": gaps,
        "cleared": cleared,
        "mismatches": mismatches,
        "counts": {
            "slots": len(slot_views),
            "complete": sum(1 for s in slot_views if s["complete"]),
            "open_gaps": len(gaps),
            "cleared_now": len(cleared),
            "mismatches": len(mismatches),
        },
    }
    audit("gap_zone", 0, "gap_reconcile",
          f"slots={report['counts']['slots']} open_gaps={len(gaps)} "
          f"cleared={len(cleared)} mismatches={len(mismatches)}", actor)
    return report


def board() -> dict[str, Any]:
    """缺口总册（只读实时口径 + 台账戳记合并），供总闸/配色附页联读。"""
    with connect() as conn:
        gap_rows = [dict(r) for r in conn.execute(
            "SELECT * FROM gap_zone ORDER BY id"
        ).fetchall()]
    gap_by_slot = {str(g["slot_key"]): g for g in gap_rows}

    known: set[str] = set(gap_by_slot)
    for table in ("neutral_retan", "dye_fatliquor", "dry_set", "tan_cert", "tan_drum"):
        try:
            with connect() as conn:
                rows = conn.execute(f"SELECT DISTINCT drum_no AS s FROM {table}").fetchall()
            for r in rows:
                if r["s"]:
                    known.add(str(r["s"]).strip())
        except Exception:
            continue

    slots: list[dict[str, Any]] = []
    for slot in sorted(known):
        comp = slot_completeness(slot)
        slots.append({
            "slot": slot,
            "complete": comp["complete"],
            "reason": comp["reason"],
            "missing": comp["missing"],
            "neut_statuses": comp["neut_statuses"],
            "gap": gap_by_slot.get(slot),
        })
    open_gaps = [g for g in gap_rows if g["status"] == GAP_OPEN]
    return {
        "title": "分区缺口总册",
        "form": ENGINEERING_FORM,
        "counts": {
            "slots": len(slots),
            "complete": sum(1 for s in slots if s["complete"]),
            "open_gap_slots": len(open_gaps),
            "stamps": len(gap_rows),
        },
        "slots": slots,
        "gaps": gap_rows,
        "open_gaps": open_gaps,
    }


def neut_zone_board() -> dict[str, Any]:
    """中和分栏目录：每个槽位的栏格状态 + 缺口戳/缘由（中和页面专用口径）。"""
    gb = board()
    slots: list[dict[str, Any]] = []
    for s in gb["slots"]:
        comp = slot_completeness(s["slot"])
        gap = s.get("gap")
        cells = [
            {
                "key": "neut_record",
                "label": "中和记录栏",
                "state": "done" if comp["neuts"] else "missing",
                "detail": "/".join(str(n.get("neut_no")) for n in comp["neuts"]) or "无记录",
            },
            {
                "key": "seal_cell",
                "label": "终态封栏格",
                "state": "done" if comp["complete"] else "missing",
                "detail": "/".join(comp["neut_statuses"]) or "无状态",
            },
        ]
        slots.append({
            "slot": s["slot"],
            "complete": comp["complete"],
            "reason": comp["reason"],
            "cells": cells,
            "neuts": comp["neuts"],
            "stamp": (gap or {}).get("stamp_token"),
            "gap_status": (gap or {}).get("status"),
            "gap_source": (gap or {}).get("source"),
            "detail": " | ".join(str(n.get("note") or "") for n in comp["neuts"]),
        })
    return {
        "service": "neuts_svc.py",
        "title": "中和分栏目录",
        "form": ENGINEERING_FORM,
        "counts": gb["counts"],
        "slots": slots,
        "gaps": gb["gaps"],
    }


def _json(value: Any) -> str | None:
    try:
        import json
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return None
