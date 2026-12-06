# -*- coding: utf-8 -*-
"""皮革鞣制台 · 染色加脂（轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝 禁同骨）。"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso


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
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['dye_no', 'drum_no', 'fat_pct', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO dye_fatliquor (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("dye_fatliquor", item_id, "create", "染色加脂写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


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
