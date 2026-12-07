# -*- coding: utf-8 -*-
"""lt06 · 红源 A：分区缺口（八号夹具 DRUM-08）同事务挡回配色（工程形态甲）。

契约（任务书）：
- 中和分区仍缺最后一格时，染色主写口（POST /api/dyes）必须同事务挡回；
- 配色主档 dye_fatliquor 不涨行、summarize 计数冻结；
- 缺口缘由回写中和分区详情（neutral_retan.note / gap_zone 台账），缺口戳不洗；
- 签章不预绑该槽（DRUM-08 的草稿签不得在缺口期被签成已签发）；
- 不齐状态下双请求双会话并发落浆，同样一笔都不得入正式主档；
- 分区补齐（终态封栏）后，同一槽位的正式配色写口才放行。

本文件先于实现落盘：在未修复基线上运行应当见红（写口放行、无缺口台账/路由）。
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from http_core import handle  # noqa: E402
from session_util import COOKIE  # noqa: E402

SLOT = "DRUM-08"          # 八号夹具槽位
NEUT_NO = "NEUT-08"       # 八号中和分栏（进行中 = 缺终态封栏最后一格）
DYE_NO = "DYE-08-GAP"


# --------------------------------------------------------------------------- #
# 夹具与最小 HTTP 客户端（直连 framework-agnostic handle，不起端口）
# --------------------------------------------------------------------------- #
class LtClient:
    def __init__(self, token: str | None = None):
        self.token = token

    def call(self, method: str, path: str, body=None):
        headers = {"X-Leathertan-Token": self.token} if self.token else {}
        st, raw, ct, _set_c, _del_c, _redir = handle(
            method, path, body or {}, {}, headers
        )
        data = None
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            data = {"_raw": raw.decode("utf-8", "replace")}
        return st, data


def _login() -> str:
    st, data = LtClient().call("POST", "/api/login",
                               {"username": "dispatcher", "password": "leathertan"})
    assert st == 200, data
    return data["token"]


@pytest.fixture()
def env8(tmp_path, monkeypatch):
    data_dir = tmp_path / "lt06_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("LEATHERTAN_DATA", str(data_dir))

    import db
    monkeypatch.setattr(db, "DATA", data_dir)
    monkeypatch.setattr(db, "DB_PATH", data_dir / "leathertan.sqlite3")

    from seed import seed_data
    seed_data()

    import auth
    auth._SESSIONS.clear()  # 保证双会话令牌各自独立可复现

    # 八号缺口夹具：中和分栏在册但停在“进行中”，缺最后一格（终态封栏）。
    from services import neuts_svc
    neut = neuts_svc.create_item({
        "neut_no": NEUT_NO,
        "drum_no": SLOT,
        "retan_pct": 8.0,
        "status": "进行中",
        "note": "八号分区·碱度复鞣已落，终态封栏格待补",
    }, "fixture-08")

    def sql(sql_text, args=()):
        with db.connect() as conn:
            cur = conn.execute(sql_text, args)
            try:
                return cur.fetchall()
            except Exception:
                return []

    def table_names():
        rows = sql("SELECT name FROM sqlite_master WHERE type='table'")
        return {r["name"] for r in rows}

    return {
        "dir": data_dir,
        "neut": neut,
        "sql": sql,
        "table_names": table_names,
        "login": _login,
        "Client": LtClient,
    }


def _dye_count(env, slot=SLOT):
    rows = env["sql"](
        "SELECT COUNT(*) AS c FROM dye_fatliquor WHERE drum_no=?", (slot,)
    )
    return int(rows[0]["c"]) if rows else -1


# --------------------------------------------------------------------------- #
# 红源 A-1：甲形态——缺口同事务挡回，主档不涨行、计数冻结
# --------------------------------------------------------------------------- #
def test_gapzone_a_blocks_dye_in_same_transaction(env8):
    token = env8["login"]()
    cli = env8["Client"](token)

    from services import dyes_svc
    before_total = dyes_svc.summarize()["total"]
    assert _dye_count(env8) == 0

    st, data = cli.call("POST", "/api/dyes", {
        "dye_no": DYE_NO,
        "drum_no": SLOT,
        "fat_pct": 6.5,
        "status": "待染",
        "note": "八号缺口仍配浆（应被挡回）",
    })

    assert st in (400, 409), f"缺口写口必须拒绝，实际 {st}: {data}"
    assert "缺口" in str(data.get("error", "")), data
    assert _dye_count(env8) == 0, "配色主档不得涨行"
    after_total = dyes_svc.summarize()["total"]
    assert after_total == before_total, "配色计数必须冻结"

    # 列表读集合里也不得出现该槽的正式色条
    st, listing = cli.call("GET", "/api/dyes")
    assert st == 200
    assert all(it.get("drum_no") != SLOT for it in listing.get("items", []))


# --------------------------------------------------------------------------- #
# 红源 A-2：缺口缘由回写中和分区详情，缺口戳台账落账且不洗
# --------------------------------------------------------------------------- #
def test_gapzone_a_reason_writeback_and_stamp_persists(env8):
    assert "gap_zone" in env8["table_names"], "缺口台账表必须存在（缺口戳）"
    token = env8["login"]()
    cli = env8["Client"](token)

    st, data = cli.call("POST", "/api/dyes", {
        "dye_no": DYE_NO, "drum_no": SLOT, "fat_pct": 6.5, "status": "待染",
    })
    assert st in (400, 409), data

    rows = env8["sql"]("SELECT * FROM gap_zone WHERE slot_key=?", (SLOT,))
    assert len(rows) == 1, "同一缺口槽位只应有一枚稳定缺口戳"
    stamp = dict(rows[0])
    assert stamp.get("stamp_token"), "缺口戳必须有戳号"
    assert "缺" in str(stamp.get("reason") or "") or "未齐" in str(stamp.get("reason") or "")

    # 缘由回写到中和分区详情（neutral_retan.note）
    neut_rows = env8["sql"](
        "SELECT note FROM neutral_retan WHERE drum_no=? AND neut_no=?",
        (SLOT, NEUT_NO),
    )
    note = neut_rows[0]["note"] if neut_rows else ""
    assert stamp["stamp_token"] in note or "缺口" in note, note

    # 缺口戳进审计流（不可洗）
    audits = env8["sql"](
        "SELECT action, detail FROM audit_log WHERE action LIKE '%gap%' OR detail LIKE '%缺口%'"
    )
    assert audits, "缺口落账必须留审计段长记"

    # 再撞一次：戳不重发、不被普通写口洗掉，台账仍一枚
    st2, _ = cli.call("POST", "/api/dyes", {
        "dye_no": DYE_NO + "-2", "drum_no": SLOT, "fat_pct": 7.0, "status": "待染",
    })
    assert st2 in (400, 409)
    rows2 = env8["sql"]("SELECT * FROM gap_zone WHERE slot_key=?", (SLOT,))
    assert len(rows2) == 1
    assert dict(rows2[0])["stamp_token"] == stamp["stamp_token"]


# --------------------------------------------------------------------------- #
# 红源 A-3：签章不预绑缺口槽——八号草稿签不得签成已签发
# --------------------------------------------------------------------------- #
def test_gapzone_a_cert_not_prebound_to_gap_slot(env8):
    # 种子第八行 CERT-08 正挂在 DRUM-08（草稿签），缺口期不得放行签发
    cert_rows = env8["sql"](
        "SELECT id, cert_no, status FROM tan_cert WHERE drum_no=?", (SLOT,)
    )
    assert cert_rows, "八号夹具应能看到种子 CERT-08 草稿签"
    cert = dict(cert_rows[0])
    assert cert["status"] == "草稿"

    token = env8["login"]()
    cli = env8["Client"](token)
    st, data = cli.call("POST", f"/api/certs/{cert['id']}/status",
                        {"status": "已签发"})
    assert st in (400, 409), f"缺口槽签章必须被挡，实际 {st}: {data}"

    again = env8["sql"]("SELECT status FROM tan_cert WHERE id=?", (cert["id"],))
    assert again[0]["status"] == "草稿", "缺口戳期间签章状态不得被改写"
    signed = env8["sql"](
        "SELECT COUNT(*) AS c FROM tan_cert WHERE drum_no=? AND status IN ('已签发','已封')",
        (SLOT,),
    )
    assert int(signed[0]["c"]) == 0


# --------------------------------------------------------------------------- #
# 红源 A-4：不齐状态 · 双请求双会话并发，至多零笔（全部挡回，计数冻结）
# --------------------------------------------------------------------------- #
def test_gapzone_a_concurrent_dual_sessions_both_blocked(env8):
    t1, t2 = env8["login"](), env8["login"]()
    assert t1 != t2, "双会话必须是两枚独立令牌"
    c1, c2 = env8["Client"](t1), env8["Client"](t2)
    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def wing(cli, dye_no):
        barrier.wait()
        st, data = cli.call("POST", "/api/dyes", {
            "dye_no": dye_no, "drum_no": SLOT, "fat_pct": 6.0, "status": "待染",
        })
        with lock:
            results.append((st, data))

    th = [
        threading.Thread(target=wing, args=(c1, "DYE-08-WING-A")),
        threading.Thread(target=wing, args=(c2, "DYE-08-WING-B")),
    ]
    for t in th:
        t.start()
    for t in th:
        t.join(timeout=30)

    assert len(results) == 2
    assert all(st in (400, 409) for st, _ in results), results
    assert _dye_count(env8) == 0, "不齐并发双写不得有一笔入正式主档"
    stamps = env8["sql"]("SELECT COUNT(*) AS c FROM gap_zone WHERE slot_key=?", (SLOT,))
    assert int(stamps[0]["c"]) == 1


# --------------------------------------------------------------------------- #
# 红源 A-5：分区补齐后放行——证明门闩识别齐套而非永久封槽
# --------------------------------------------------------------------------- #
def test_gapzone_a_opens_after_zone_completed(env8):
    token = env8["login"]()
    cli = env8["Client"](token)
    neut_id = env8["neut"]["id"]

    st, data = cli.call("POST", f"/api/neuts/{neut_id}/status",
                        {"status": "已完成"})
    assert st == 200, data

    # 对账后缺口戳转为“已补齐”但戳行保留（不洗史）
    st, board = cli.call("GET", "/api/gapzone/board")
    assert st == 200, board
    slot_boards = [s for s in board.get("slots", []) if s.get("slot") == SLOT]
    assert slot_boards and slot_boards[0].get("complete") is True

    st, data = cli.call("POST", "/api/dyes", {
        "dye_no": DYE_NO, "drum_no": SLOT, "fat_pct": 6.5, "status": "待染",
    })
    assert st == 200, f"齐套后应放行配色，实际 {st}: {data}"
    assert _dye_count(env8) == 1
