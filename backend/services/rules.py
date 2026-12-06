# -*- coding: utf-8 -*-
"""皮革鞣制台 · 行业规则册（功能题切口预留）。"""
from __future__ import annotations
from typing import Any

CHAIN = '生皮点收 → 浸灰脱毛 → 软化浸酸 → 鞣制转鼓 → 中和复鞣 → 染色加脂 → 干燥定型 → 出厂鞣制签'
FORBID = '轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝'
PRODUCT = 'cc-leathertan-lab'

def rule_hides_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """生皮点收入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '草稿')
    return {
        "step": 1,
        "slug": 'hides',
        "title": '生皮点收',
        "table": 'raw_hide',
        "status": status,
        "default_status": '草稿',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_hides_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """生皮点收阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_hides_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("生皮点收仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("生皮点收失败档禁止签发类写口")
    return out

def rule_limes_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """浸灰脱毛入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '试灰')
    return {
        "step": 2,
        "slug": 'limes',
        "title": '浸灰脱毛',
        "table": 'lime_unhair',
        "status": status,
        "default_status": '试灰',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_limes_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """浸灰脱毛阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_limes_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("浸灰脱毛仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("浸灰脱毛失败档禁止签发类写口")
    return out

def rule_pickles_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """软化浸酸入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '试酸')
    return {
        "step": 3,
        "slug": 'pickles',
        "title": '软化浸酸',
        "table": 'pickle_bath',
        "status": status,
        "default_status": '试酸',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_pickles_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """软化浸酸阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_pickles_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("软化浸酸仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("软化浸酸失败档禁止签发类写口")
    return out

def rule_drums_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """鞣制转鼓入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '待开')
    return {
        "step": 4,
        "slug": 'drums',
        "title": '鞣制转鼓',
        "table": 'tan_drum',
        "status": status,
        "default_status": '待开',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_drums_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """鞣制转鼓阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_drums_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("鞣制转鼓仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("鞣制转鼓失败档禁止签发类写口")
    return out

def rule_neuts_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """中和复鞣入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '进行中')
    return {
        "step": 5,
        "slug": 'neuts',
        "title": '中和复鞣',
        "table": 'neutral_retan',
        "status": status,
        "default_status": '进行中',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_neuts_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """中和复鞣阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_neuts_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("中和复鞣仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("中和复鞣失败档禁止签发类写口")
    return out

def rule_dyes_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """染色加脂入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '待染')
    return {
        "step": 6,
        "slug": 'dyes',
        "title": '染色加脂',
        "table": 'dye_fatliquor',
        "status": status,
        "default_status": '待染',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_dyes_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """染色加脂阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_dyes_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("染色加脂仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("染色加脂失败档禁止签发类写口")
    return out

def rule_dries_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """干燥定型入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '未干')
    return {
        "step": 7,
        "slug": 'dries',
        "title": '干燥定型',
        "table": 'dry_set',
        "status": status,
        "default_status": '未干',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_dries_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """干燥定型阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_dries_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("干燥定型仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("干燥定型失败档禁止签发类写口")
    return out

def rule_certs_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """出厂鞣制签入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '草稿')
    return {
        "step": 8,
        "slug": 'certs',
        "title": '出厂鞣制签',
        "table": 'tan_cert',
        "status": status,
        "default_status": '草稿',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_certs_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """出厂鞣制签阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_certs_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("出厂鞣制签仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("出厂鞣制签失败档禁止签发类写口")
    return out

def all_rule_entries() -> list[dict[str, Any]]:
    return [
        rule_hides_entry(),
        rule_limes_entry(),
        rule_pickles_entry(),
        rule_drums_entry(),
        rule_neuts_entry(),
        rule_dyes_entry(),
        rule_dries_entry(),
        rule_certs_entry(),
    ]

def rules_bundle() -> dict[str, Any]:
    return {
        "product": PRODUCT,
        "chain": CHAIN,
        "forbid": FORBID,
        "entries": all_rule_entries(),
    }

