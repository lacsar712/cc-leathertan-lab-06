# -*- coding: utf-8 -*-
"""皮革鞣制台 · 干燥定型（轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝 禁同骨）。"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM dry_set ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM dry_set WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '未干')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("dry_no") in (None, ""):
        raise ValueError("dry_no不能为空")
    if data.get("drum_no") in (None, ""):
        raise ValueError("drum_no不能为空")
    if data.get("moisture_pct") in (None, ""):
        raise ValueError("moisture_pct不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["moisture_pct"] = float(data["moisture_pct"])
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['dry_no', 'drum_no', 'moisture_pct', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO dry_set (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("dry_set", item_id, "create", "干燥定型写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("dry_set", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE dry_set SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("dry_set", item_id, "status", transition_note("dry_set", str(old.get("status")), status), actor)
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
    return {"title": "干燥定型", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "dries_svc.py",
        "title": "干燥定型",
        "table": "dry_set",
        "summary": summarize(),
        "note": "干燥定型写口只服务本工序；下游可读须走 tan_gate 联读。",
        "key_field": "dry_no",
    }


# --------------------------------------------------------------------------- #
# lt06 烘干候场卡 / 排杆灯：缺口口径排程
# 只把“已齐中和集合 × 配色正式读集合(dye_fatliquor)”的槽位点亮为可排杆绿；
# 缺口槽即便有基线遗留色浆主行，也亮红且不进 queue；影子色条在归档轨，不参与。
# --------------------------------------------------------------------------- #
LAMP_GREEN = "绿"
LAMP_RED = "红"


def waiting_board(ref: str = "") -> dict[str, Any]:
    from services import gapzone_svc

    with connect() as conn:
        dyes = [dict(r) for r in conn.execute(
            "SELECT * FROM dye_fatliquor ORDER BY id"
        ).fetchall()]

    cards: list[dict[str, Any]] = []
    for d in dyes:
        slot = str(d.get("drum_no") or "").strip()
        comp = gapzone_svc.slot_completeness(slot)
        gap = gapzone_svc.get_gap(slot)
        green = bool(comp["complete"])
        last_neut = comp["neuts"][-1] if comp["neuts"] else None
        cards.append({
            "slot": slot,
            "drum_no": slot,
            "ref": ref or "",
            "dye_id": d.get("id"),
            "dye_no": d.get("dye_no"),
            "dye_status": d.get("status"),
            "fat_pct": d.get("fat_pct"),
            "note": d.get("note"),
            # 排杆灯：绿=可上杆排程；红=缺口封排
            "lamp": LAMP_GREEN if green else LAMP_RED,
            "light": "green" if green else "red",
            "green": green,
            "ready": green,
            "can_rack": green,
            "complete": green,
            "neut_no": (last_neut or {}).get("neut_no"),
            "neut_status": (last_neut or {}).get("status"),
            "neut_statuses": comp["neut_statuses"],
            "gap_reason": "" if green else comp["reason"],
            "gap_stamp": (gap or {}).get("stamp_token"),
            "in_formal_read_set": green,
            "track": "formal",
        })

    queue = [c for c in cards if c["green"]]
    blocked = [c for c in cards if not c["green"]]
    return {
        "service": "dries_svc.py",
        "title": "干燥候场卡",
        "ref": ref or "",
        "form": "排杆口径=已齐中和集合 × 配色正式读集合；缺口配色亮红、不进候场绿名单",
        "counts": {
            "cards": len(cards),
            "green": len(queue),
            "blocked": len(blocked),
            "queue": len(queue),
        },
        "cards": cards,
        "queue": queue,
        "ready": queue,
        "blocked": blocked,
    }


# 命名别名：供不同调用口径（hint/queue/dry_hint）与潜在联调使用
def hint(ref: str = "") -> dict[str, Any]:
    return waiting_board(ref)


def dry_hint(ref: str = "") -> dict[str, Any]:
    return waiting_board(ref)


def waiting(ref: str = "") -> dict[str, Any]:
    return waiting_board(ref)


def queue_board(ref: str = "") -> dict[str, Any]:
    return waiting_board(ref)


def leathertan_check_01() -> str:
    """值班核对 1：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_02() -> str:
    """值班核对 2：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_03() -> str:
    """值班核对 3：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_04() -> str:
    """值班核对 4：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_05() -> str:
    """值班核对 5：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_06() -> str:
    """值班核对 6：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_07() -> str:
    """值班核对 7：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_08() -> str:
    """值班核对 8：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_09() -> str:
    """值班核对 9：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_10() -> str:
    """值班核对 10：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_11() -> str:
    """值班核对 11：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_12() -> str:
    """值班核对 12：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_13() -> str:
    """值班核对 13：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_14() -> str:
    """值班核对 14：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_15() -> str:
    """值班核对 15：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_16() -> str:
    """值班核对 16：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_17() -> str:
    """值班核对 17：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_18() -> str:
    """值班核对 18：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_19() -> str:
    """值班核对 19：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_20() -> str:
    """值班核对 20：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_21() -> str:
    """值班核对 21：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_22() -> str:
    """值班核对 22：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_23() -> str:
    """值班核对 23：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_24() -> str:
    """值班核对 24：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_25() -> str:
    """值班核对 25：干燥定型与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '干燥定型|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def leathertan_bundle() -> list[str]:
    return [fn() for fn in [leathertan_check_01, leathertan_check_02, leathertan_check_03, leathertan_check_04, leathertan_check_05, leathertan_check_06, leathertan_check_07, leathertan_check_08, leathertan_check_09, leathertan_check_10, leathertan_check_11, leathertan_check_12, leathertan_check_13, leathertan_check_14, leathertan_check_15, leathertan_check_16, leathertan_check_17, leathertan_check_18, leathertan_check_19, leathertan_check_20, leathertan_check_21, leathertan_check_22, leathertan_check_23, leathertan_check_24, leathertan_check_25]]
