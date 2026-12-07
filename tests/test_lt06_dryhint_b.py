# -*- coding: utf-8 -*-
"""lt06 · 红源 B：烘干候场灯不得把缺口配色误标为“可排杆绿”。

契约（任务书·乙侧口径）：
- 烘干候场卡只按“已齐中和集合 × 配色正式读集合”排程；
- 八号缺口槽 DRUM-08 虽有基线遗留的色浆主行（旧写口漏放），候场灯必须为红/非绿，
  不得进入可排杆绿名单（queue）；
- 已齐槽 DRUM-09 的色条必须亮绿、进候场名单；
- 缺口色条若走旁路影子轨，只能沉只读归档，不得混入配色正式读集合与排杆绿；
- 中和分栏 / 配色主屏 / 烘干候场三处各自给出口径，不能靠改菜单路由单点救绿。

先于实现落盘：基线上 /api/dries/waiting 不存在、候场灯口径缺失，应当见红。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from http_core import handle  # noqa: E402

GAP_SLOT = "DRUM-08"   # 八号缺口槽（中和末格缺）
OK_SLOT = "DRUM-09"    # 已齐中和槽


class LtClient:
    def __init__(self, token=None):
        self.token = token

    def call(self, method, path, body=None):
        headers = {"X-Leathertan-Token": self.token} if self.token else {}
        st, raw, ct, _a, _b, _c = handle(method, path, body or {}, {}, headers)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            data = {"_raw": raw.decode("utf-8", "replace")}
        return st, data


def _login():
    st, data = LtClient().call("POST", "/api/login",
                               {"username": "dispatcher", "password": "leathertan"})
    assert st == 200, data
    return data["token"]


@pytest.fixture()
def board_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "lt06_dry"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("LEATHERTAN_DATA", str(data_dir))
    import db
    monkeypatch.setattr(db, "DATA", data_dir)
    monkeypatch.setattr(db, "DB_PATH", data_dir / "leathertan.sqlite3")
    from seed import seed_data
    seed_data()
    import auth
    auth._SESSIONS.clear()

    from services import neuts_svc

    # 八号缺口分区：中和在册但未封终格
    neuts_svc.create_item({
        "neut_no": "NEUT-08", "drum_no": GAP_SLOT, "retan_pct": 8.0,
        "status": "进行中", "note": "八号分区末格待补",
    }, "fixture-b")
    # 齐套分区：终态已完成
    neuts_svc.create_item({
        "neut_no": "NEUT-09", "drum_no": OK_SLOT, "retan_pct": 9.0,
        "status": "已完成", "note": "九号分区齐套",
    }, "fixture-b")

    # 基线遗留：缺口槽的色浆主行已经被旧写口落账（“配色行已增、分区仍缺一栏”）
    from db import now_iso
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO dye_fatliquor(dye_no,drum_no,fat_pct,status,note,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            ("DYE-08-LEGACY", GAP_SLOT, 6.0, "待染", "基线遗留色浆主行", "baseline",
             now_iso(), now_iso()),
        )
        conn.execute(
            "INSERT INTO dye_fatliquor(dye_no,drum_no,fat_pct,status,note,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            ("DYE-09-OK", OK_SLOT, 6.5, "待染", "齐套配色主行", "fixture-b",
             now_iso(), now_iso()),
        )
        conn.commit()

    return {"login": _login, "Client": LtClient, "db": db}


def _card(board, slot):
    cards = board.get("cards") or board.get("items") or []
    for c in cards:
        if c.get("slot") == slot or c.get("drum_no") == slot:
            return c
    return None


# --------------------------------------------------------------------------- #
# 红源 B-1：烘干候场灯——缺口配色不得绿、齐套配色必须绿
# --------------------------------------------------------------------------- #
def test_dryhint_gap_color_not_green(board_env):
    cli = board_env["Client"](board_env["login"]())
    st, board = cli.call("GET", "/api/dries/waiting")
    assert st == 200, f"候场卡接口缺失或报错: {st} {board}"
    assert isinstance(board, dict)

    gap_card = _card(board, GAP_SLOT)
    assert gap_card is not None, "候场卡必须列出八号缺口槽（以红/黄灯暴露缺口形态）"
    assert gap_card.get("green") is False, gap_card
    assert gap_card.get("ready") is False
    assert gap_card.get("can_rack") is False
    assert str(gap_card.get("lamp") or "").lower() not in ("绿", "green", "g", "ok")
    assert gap_card.get("gap_reason"), "缺口卡必须带缺口缘由"

    ok_card = _card(board, OK_SLOT)
    assert ok_card is not None, "齐套槽必须有候场卡"
    assert ok_card.get("green") is True, ok_card
    assert ok_card.get("can_rack") is True
    assert str(ok_card.get("lamp")) in ("绿", "green", "g", "ok")


# --------------------------------------------------------------------------- #
# 红源 B-2：可排杆绿名单（queue）口径——缺口槽不得混入
# --------------------------------------------------------------------------- #
def test_dryhint_ready_queue_excludes_gap(board_env):
    cli = board_env["Client"](board_env["login"]())
    for path in ("/api/dries/waiting", "/api/dries/hint", "/api/dries/queue"):
        st, board = cli.call("GET", path)
        assert st == 200, (path, st, board)
        queue = board.get("queue") or board.get("ready") or []
        slots = {c.get("slot") or c.get("drum_no") for c in queue}
        assert GAP_SLOT not in slots, (path, slots)
        assert OK_SLOT in slots, (path, slots)
        blocked_slots = {c.get("slot") or c.get("drum_no")
                         for c in (board.get("blocked") or [])}
        assert GAP_SLOT in blocked_slots, path


# --------------------------------------------------------------------------- #
# 红源 B-3：服务层直连口径与 HTTP 一致（防仅前端/路由半修）
# --------------------------------------------------------------------------- #
def test_dryhint_service_layer_same_verdict(board_env):
    from services import dries_svc
    board = dries_svc.waiting_board()
    gap = next(c for c in board["cards"] if c.get("slot") == GAP_SLOT)
    ok = next(c for c in board["cards"] if c.get("slot") == OK_SLOT)
    assert gap["green"] is False and ok["green"] is True
    assert {c["slot"] for c in board["queue"]} == {OK_SLOT}

    # 配色正式读集合（dyes_svc.list_items）是物理表读取；候场口径必须在烘干服务侧
    # 跨表联查中和齐套集合，而不是把 dye_fatliquor 全量当绿。
    from services import gapzone_svc
    complete = {s["slot"] for s in gapzone_svc.slots_complete()}
    assert OK_SLOT in complete and GAP_SLOT not in complete


# --------------------------------------------------------------------------- #
# 红源 B-4：旁路影子色条沉只读归档，不进正式读集合、不点亮排杆绿
# --------------------------------------------------------------------------- #
def test_dryhint_shadow_strip_stays_archive(board_env):
    cli = board_env["Client"](board_env["login"]())
    st, wish = cli.call("POST", "/api/dyes/wish", {
        "dye_no": "DYE-08-WISH", "drum_no": GAP_SLOT, "fat_pct": 5.5,
        "status": "待染", "note": "缺口期配浆心愿走旁路",
    })
    assert st == 200, (st, wish)
    assert wish.get("mode") == "bypass_shadow", wish

    # 主配色档零改：缺口槽仍只有基线遗留的那一笔
    rows = board_env["db"].connect().execute(
        "SELECT dye_no FROM dye_fatliquor WHERE drum_no=?", (GAP_SLOT,)
    ).fetchall()
    assert [r["dye_no"] for r in rows] == ["DYE-08-LEGACY"]

    # 影子轨只读归档可查，但候场灯仍红
    st, shadows = cli.call("GET", "/api/dyes/shadow")
    assert st == 200
    shadow_items = shadows.get("items", shadows if isinstance(shadows, list) else [])
    assert any(s.get("slot") == GAP_SLOT or s.get("drum_no") == GAP_SLOT
               for s in shadow_items), shadows
    st, board = cli.call("GET", "/api/dries/waiting")
    gap_card = _card(board, GAP_SLOT)
    assert gap_card["green"] is False
    assert GAP_SLOT not in {c.get("slot") for c in board.get("queue", [])}


# --------------------------------------------------------------------------- #
# 红源 B-5：三处表面各自暴露缺口形态（中和目录 / 配色附页 / 烘干候场）
# --------------------------------------------------------------------------- #
def test_three_surfaces_each_expose_gap(board_env):
    cli = board_env["Client"](board_env["login"]())

    st, neuts_board = cli.call("GET", "/api/neuts/zone-board")
    assert st == 200 and any(s.get("slot") == GAP_SLOT for s in neuts_board.get("slots", []))

    st, dyes_board = cli.call("GET", "/api/dyes/gap-board")
    assert st == 200 and isinstance(dyes_board, dict)

    st, dry_board = cli.call("GET", "/api/dries/waiting")
    assert st == 200 and _card(dry_board, GAP_SLOT) is not None

    # 总闸联读快照必须带缺口口径，而不是按“表中有行”假绿
    st, snap = cli.call("GET", "/api/gate/snapshot")
    assert st == 200
    assert "gap" in snap or any("缺口" in str(c.get("title", "")) for c in
                                snap.get("readiness", {}).get("checks", []))
