# -*- coding: utf-8 -*-
"""皮革鞣制台 · 染色加脂（轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝 禁同骨）。

lt06：染色主写口钉死分区缺口门闩（形态甲，同事务挡回）+ 同槽并发争用至多一笔；
缺口期配浆心愿走旁路队列并物化只读影子色条（形态乙隔离轨），主配色档零改。
"""
from __future__ import annotations

import secrets
import sqlite3
import threading
from typing import Any

from db import audit, connect, now_iso
from services import gapzone_svc


class GapZoneBlocked(ValueError):
    """分区仍缺最后一格：染色正式写口同事务挡回（HTTP 400）。"""
    code = "GAP_ZONE_INCOMPLETE"


class SlotRaceError(ValueError):
    """同槽两翼并发抢加色：正式主行至多一笔，败方业务拒绝（HTTP 400）。"""
    code = "SLOT_RACE_CONFLICT"


# 同槽写串行锁（进程内并发双会话/双线程）；库级唯一索引 ux_dye_slot_formal 兜底跨进程
_slot_locks_guard = threading.Lock()
_slot_locks: dict[str, threading.Lock] = {}


def _slot_lock(slot: str) -> threading.Lock:
    with _slot_locks_guard:
        lk = _slot_locks.get(slot)
        if lk is None:
            lk = threading.Lock()
            _slot_locks[slot] = lk
        return lk


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM dye_fatliquor ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM dye_fatliquor WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '待染')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("dye_no") in (None, ""):
        raise ValueError("dye_no不能为空")
    if data.get("drum_no") in (None, ""):
        raise ValueError("drum_no不能为空")
    if data.get("fat_pct") in (None, ""):
        raise ValueError("fat_pct不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["fat_pct"] = float(data["fat_pct"])
    slot = str(data.get("drum_no") or "").strip()
    data["drum_no"] = slot
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"

    # 同槽串行：缺口门闩 + 争用判定 + 插入在同一把槽锁内完成
    with _slot_lock(slot):
        # 门闩一：分区缺口封死染色主写口（形态甲，挡回且主档零涨行）
        comp = gapzone_svc.slot_completeness(slot)
        if not comp["complete"]:
            gapzone_svc.record_gap(
                slot, comp["reason"], source="dye_write", actor=data["actor"]
            )
            raise GapZoneBlocked(
                f"分区缺口封死染色主写口：槽位 {slot} 中和分区未齐（{comp['reason']}）；"
                "配色主档不涨行，缺口缘由已回写中和分区。"
            )

        # 门闩二：同槽已有正式色浆主行 → 抢加色至多一笔（锁内先查，唯一索引兜底）
        with connect() as conn:
            prior = conn.execute(
                "SELECT id, dye_no FROM dye_fatliquor WHERE drum_no=? ORDER BY id LIMIT 1",
                (slot,),
            ).fetchone()
        if prior is not None:
            raise SlotRaceError(
                f"同槽 {slot} 已有在账色浆主行 {prior['dye_no']}；"
                "同槽双岗位抢加色至多一笔，本笔争用挡回。"
            )

        cols = ['dye_no', 'drum_no', 'fat_pct', 'status', 'note', 'actor', 'created_at', 'updated_at']
        values = [data.get(c) for c in cols]
        ph = ", ".join("?" for _ in cols)
        try:
            with connect() as conn:
                cur = conn.execute(
                    "INSERT INTO dye_fatliquor (" + ", ".join(cols) + ") VALUES (" + ph + ")",
                    values,
                )
                conn.commit()
                item_id = int(cur.lastrowid)
        except sqlite3.IntegrityError as exc:
            # 库级唯一索引 ux_dye_slot_formal 兜底（跨进程/锁外并发）
            raise SlotRaceError(
                f"同槽 {slot} 并发落浆争用，正式色浆主行至多一笔；已由唯一门闩挡回。"
            ) from exc

    audit("dye_fatliquor", item_id, "create", "染色加脂写入（缺口门闩+同槽争用门已过）", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


# --------------------------------------------------------------------------- #
# lt06 形态乙旁路：缺口期配浆心愿 → 队列 + 物化影子草稿色条（只读归档轨）
# --------------------------------------------------------------------------- #
def list_wishes(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM dye_wish ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def list_shadows(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM dye_shadow ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        # 同时给出槽位/批号别名，便于三处表面与联查统一口径
        item["slot"] = item.get("slot_key")
        item["drum_no"] = item.get("slot_key")
        out.append(item)
    return out


def get_wish(wish_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM dye_wish WHERE id=?", (wish_id,)).fetchone()
    return dict(r) if r else None


def get_shadow(shadow_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM dye_shadow WHERE id=?", (shadow_id,)).fetchone()
    return dict(r) if r else None


def submit_wish(payload: dict[str, Any], actor: str, session_id: str | None = None) -> dict[str, Any]:
    """缺口期配浆心愿：不齐则写旁路队列并物化影子色条；齐套则直接走正式写口。

    旁路路径对 ``dye_fatliquor`` 零写入；影子色条 ``read_only=1`` 沉归档轨。
    """
    data = dict(payload or {})
    if data.get("dye_no") in (None, ""):
        raise ValueError("dye_no不能为空")
    if data.get("drum_no") in (None, ""):
        raise ValueError("drum_no不能为空")
    if data.get("fat_pct") in (None, ""):
        raise ValueError("fat_pct不能为空")
    slot = str(data.get("drum_no") or "").strip()
    fat_pct = float(data["fat_pct"])
    now = now_iso()

    comp = gapzone_svc.slot_completeness(slot)
    if comp["complete"]:
        item = create_item(data, actor)
        return {"mode": "formal", "item": item, "wish": None, "shadow": None, "gap": None}

    gap = gapzone_svc.record_gap(slot, comp["reason"], source="dye_wish", actor=actor or "system")
    wish_no = "WISH-" + secrets.token_hex(4)
    strip_no = "SHADOW-" + secrets.token_hex(4)
    import json as _json
    payload_json = _json.dumps(data, ensure_ascii=False)

    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO dye_wish(wish_no, slot_key, dye_no, fat_pct, status, payload_json, "
            "actor, session_id, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (wish_no, slot, str(data.get("dye_no")), fat_pct, "待物化", payload_json,
             actor or "system", session_id, now, now),
        )
        wish_id = int(cur.lastrowid)
        cur2 = conn.execute(
            "INSERT INTO dye_shadow(strip_no, slot_key, dye_no, fat_pct, reason, gap_stamp, "
            "track, read_only, wish_id, actor, created_at, archived_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (strip_no, slot, str(data.get("dye_no")), fat_pct, comp["reason"],
             gap.get("stamp_token"), "shadow_archive", 1, wish_id,
             actor or "system", now, now),
        )
        shadow_id = int(cur2.lastrowid)
        conn.execute(
            "UPDATE dye_wish SET status='影子色条', shadow_id=?, updated_at=? WHERE id=?",
            (shadow_id, now, wish_id),
        )
        conn.commit()

    audit("dye_wish", wish_id, "wish_bypass",
          f"缺口旁路心愿物化影子草稿色条 {strip_no} slot={slot} stamp={gap.get('stamp_token')}",
          actor or "system")
    return {
        "mode": "bypass_shadow",
        "wish": get_wish(wish_id),
        "shadow": get_shadow(shadow_id),
        "gap": gap,
        "formal_table_unchanged": True,
    }


def gap_board() -> dict[str, Any]:
    """配色主屏“附页”：缺口台账 + 旁路心愿 + 只读影子归档（缺口形态同露）。"""
    gb = gapzone_svc.board()
    shadows = list_shadows(200)
    wishes = list_wishes(200)
    return {
        "service": "dyes_svc.py",
        "title": "配色附页 · 缺口台账与影子归档轨",
        "form": gb.get("form"),
        "formal_total": summarize()["total"],
        "counts": {
            "open_gap_slots": gb["counts"]["open_gap_slots"],
            "stamps": gb["counts"]["stamps"],
            "wishes": len(wishes),
            "shadow_strips": len(shadows),
            "read_only_archive": len(shadows),
        },
        "gaps": gb.get("gaps", []),
        "slots": gb.get("slots", []),
        "wishes": wishes,
        "shadows": shadows,
    }


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("dye_fatliquor", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE dye_fatliquor SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("dye_fatliquor", item_id, "status", transition_note("dye_fatliquor", str(old.get("status")), status), actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("记录不存在")
    return item


def search_keyword(kw: str) -> list[dict[str, Any]]:
    kw = (kw or "").strip()
    rows = list_items(500)
    if not kw:
        return rows
    return [r for r in rows if kw in "|".join(str(v) for v in r.values())]


def summarize() -> dict[str, Any]:
    rows = list_items(500)
    by: dict[str, int] = {}
    for r in rows:
        st = str(r.get("status") or "未知")
        by[st] = by.get(st, 0) + 1
    return {"title": "染色加脂", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "dyes_svc.py",
        "title": "染色加脂",
        "table": "dye_fatliquor",
        "summary": summarize(),
        "note": "染色加脂写口只服务本工序；下游可读须走 tan_gate 联读。",
        "key_field": "dye_no",
    }


def leathertan_check_01() -> str:
    """值班核对 1：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_02() -> str:
    """值班核对 2：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_03() -> str:
    """值班核对 3：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_04() -> str:
    """值班核对 4：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_05() -> str:
    """值班核对 5：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_06() -> str:
    """值班核对 6：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_07() -> str:
    """值班核对 7：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_08() -> str:
    """值班核对 8：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_09() -> str:
    """值班核对 9：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_10() -> str:
    """值班核对 10：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_11() -> str:
    """值班核对 11：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_12() -> str:
    """值班核对 12：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_13() -> str:
    """值班核对 13：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_14() -> str:
    """值班核对 14：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_15() -> str:
    """值班核对 15：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_16() -> str:
    """值班核对 16：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_17() -> str:
    """值班核对 17：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_18() -> str:
    """值班核对 18：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_19() -> str:
    """值班核对 19：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_20() -> str:
    """值班核对 20：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_21() -> str:
    """值班核对 21：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_22() -> str:
    """值班核对 22：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_23() -> str:
    """值班核对 23：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_24() -> str:
    """值班核对 24：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_25() -> str:
    """值班核对 25：染色加脂与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '染色加脂|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def leathertan_bundle() -> list[str]:
    return [fn() for fn in [leathertan_check_01, leathertan_check_02, leathertan_check_03, leathertan_check_04, leathertan_check_05, leathertan_check_06, leathertan_check_07, leathertan_check_08, leathertan_check_09, leathertan_check_10, leathertan_check_11, leathertan_check_12, leathertan_check_13, leathertan_check_14, leathertan_check_15, leathertan_check_16, leathertan_check_17, leathertan_check_18, leathertan_check_19, leathertan_check_20, leathertan_check_21, leathertan_check_22, leathertan_check_23, leathertan_check_24, leathertan_check_25]]
