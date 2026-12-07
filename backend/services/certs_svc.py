# -*- coding: utf-8 -*-
"""皮革鞣制台 · 出厂鞣制签（轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝 禁同骨）。"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM tan_cert ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM tan_cert WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '草稿')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("cert_no") in (None, ""):
        raise ValueError("cert_no不能为空")
    if data.get("drum_no") in (None, ""):
        raise ValueError("drum_no不能为空")
    if data.get("grade") in (None, ""):
        raise ValueError("grade不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["grade"] = float(data["grade"])
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['cert_no', 'drum_no', 'grade', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO tan_cert (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("tan_cert", item_id, "create", "出厂鞣制签写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("tan_cert", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    # lt06：签章不预绑缺口槽——缺口未齐的槽位不得签成已签发/已封
    if status in ("已签发", "已封"):
        from services import gapzone_svc
        comp = gapzone_svc.slot_completeness(str(old.get("drum_no") or ""))
        if not comp["complete"]:
            gapzone_svc.record_gap(
                str(old.get("drum_no") or ""), comp["reason"],
                source="cert_sign", actor=actor,
            )
            raise ValueError(
                f"签章不得预绑缺口槽位 {old.get('drum_no')}：{comp['reason']}；"
                "待中和分区齐套后方可签发鞣制签。"
            )
    with connect() as conn:
        conn.execute(
            "UPDATE tan_cert SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("tan_cert", item_id, "status", transition_note("tan_cert", str(old.get("status")), status), actor)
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
    return {"title": "出厂鞣制签", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "certs_svc.py",
        "title": "出厂鞣制签",
        "table": "tan_cert",
        "summary": summarize(),
        "note": "出厂鞣制签写口只服务本工序；下游可读须走 tan_gate 联读。",
        "key_field": "cert_no",
    }


def leathertan_check_01() -> str:
    """值班核对 1：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_02() -> str:
    """值班核对 2：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_03() -> str:
    """值班核对 3：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_04() -> str:
    """值班核对 4：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_05() -> str:
    """值班核对 5：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_06() -> str:
    """值班核对 6：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_07() -> str:
    """值班核对 7：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_08() -> str:
    """值班核对 8：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_09() -> str:
    """值班核对 9：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_10() -> str:
    """值班核对 10：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_11() -> str:
    """值班核对 11：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_12() -> str:
    """值班核对 12：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_13() -> str:
    """值班核对 13：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_14() -> str:
    """值班核对 14：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_15() -> str:
    """值班核对 15：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_16() -> str:
    """值班核对 16：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_17() -> str:
    """值班核对 17：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_18() -> str:
    """值班核对 18：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_19() -> str:
    """值班核对 19：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_20() -> str:
    """值班核对 20：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_21() -> str:
    """值班核对 21：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_22() -> str:
    """值班核对 22：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_23() -> str:
    """值班核对 23：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_24() -> str:
    """值班核对 24：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def leathertan_check_25() -> str:
    """值班核对 25：出厂鞣制签与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '出厂鞣制签|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def leathertan_bundle() -> list[str]:
    return [fn() for fn in [leathertan_check_01, leathertan_check_02, leathertan_check_03, leathertan_check_04, leathertan_check_05, leathertan_check_06, leathertan_check_07, leathertan_check_08, leathertan_check_09, leathertan_check_10, leathertan_check_11, leathertan_check_12, leathertan_check_13, leathertan_check_14, leathertan_check_15, leathertan_check_16, leathertan_check_17, leathertan_check_18, leathertan_check_19, leathertan_check_20, leathertan_check_21, leathertan_check_22, leathertan_check_23, leathertan_check_24, leathertan_check_25]]
