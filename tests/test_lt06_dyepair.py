# -*- coding: utf-8 -*-
"""lt06 · 红源 C：同槽两翼并发落浆（争用）——同槽双岗位抢加色至多一笔。

夹具八号槽 DRUM-08 已齐套（中和终态已完成），因此两翼请求都能通过缺口门闩，
争用点落在“同槽并发正式落浆”。基线上 check-then-insert 无锁无唯一约束，
两个线程/两个会话会各插一行（红）。修复后必须：
- 正式主档该槽恰好 1 行；
- 恰好一笔成功（200），另一笔被争用门挡回（4xx，SlotRace 口径），
  且不得把 sqlite3.IntegrityError 泄漏成 500；
- 服务层直连并发同样至多一笔。
"""
from __future__ import annotations

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from http_core import handle  # noqa: E402

SLOT = "DRUM-08"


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
def pair_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "lt06_pair"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("LEATHERTAN_DATA", str(data_dir))
    import db
    monkeypatch.setattr(db, "DATA", data_dir)
    monkeypatch.setattr(db, "DB_PATH", data_dir / "leathertan.sqlite3")
    from seed import seed_data
    seed_data()
    import auth
    auth._SESSIONS.clear()

    # 齐套八号槽：让争用发生在落浆口本身，而不是缺口门
    from services import neuts_svc
    neuts_svc.create_item({
        "neut_no": "NEUT-08", "drum_no": SLOT, "retan_pct": 8.5,
        "status": "已完成", "note": "八号槽齐套，待两翼抢加色",
    }, "fixture-pair")
    return {"login": _login, "Client": LtClient, "db": db}


def _slot_rows(env):
    with env["db"].connect() as conn:
        rows = conn.execute(
            "SELECT id, dye_no, drum_no FROM dye_fatliquor WHERE drum_no=?",
            (SLOT,),
        ).fetchall()
    return [dict(r) for r in rows]


# --------------------------------------------------------------------------- #
# 红源 C-1：HTTP 双会话 + 屏障并发，同槽至多一笔
# --------------------------------------------------------------------------- #
def test_dyepair_concurrent_http_two_sessions_at_most_one(pair_env):
    t1, t2 = pair_env["login"](), pair_env["login"]()
    assert t1 != t2
    c1, c2 = pair_env["Client"](t1), pair_env["Client"](t2)
    barrier = threading.Barrier(2)
    outcomes: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def wing(cli, dye_no):
        barrier.wait()  # 尽量同刻落浆，放大 check-then-insert 竞态
        st, data = cli.call("POST", "/api/dyes", {
            "dye_no": dye_no, "drum_no": SLOT, "fat_pct": 6.2,
            "status": "待染", "note": "同槽抢加色",
        })
        with lock:
            outcomes.append((st, data))

    threads = [
        threading.Thread(target=wing, args=(c1, "DYE-08-WING-1")),
        threading.Thread(target=wing, args=(c2, "DYE-08-WING-2")),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert len(outcomes) == 2
    statuses = sorted(st for st, _ in outcomes)
    # 不允许 500（唯一约束泄漏/未捕获异常）
    assert all(st != 500 for st, _ in outcomes), outcomes
    ok = [o for o in outcomes if o[0] == 200]
    rejected = [o for o in outcomes if o[0] in (400, 409)]
    assert len(ok) == 1, outcomes
    assert len(rejected) == 1, outcomes
    err = str(rejected[0][1].get("error", ""))
    assert ("一笔" in err or "争用" in err or "重复" in err or "冲突" in err
            or "already" in err.lower()), err

    rows = _slot_rows(pair_env)
    assert len(rows) == 1, rows


# --------------------------------------------------------------------------- #
# 红源 C-2：服务层直连线程池并发（绕过 HTTP/会话），同样至多一笔且无 IntegrityError 外泄
# --------------------------------------------------------------------------- #
def test_dyepair_service_threadpool_at_most_one(pair_env):
    from services import dyes_svc
    barrier = threading.Barrier(2)
    errors: list[BaseException] = []
    oks: list[dict] = []
    elock = threading.Lock()

    def drop(dye_no):
        barrier.wait()
        try:
            item = dyes_svc.create_item({
                "dye_no": dye_no, "drum_no": SLOT, "fat_pct": 6.2,
                "status": "待染",
            }, actor="pair-worker")
            with elock:
                oks.append(item)
        except Exception as e:  # 争用败方必须是业务异常（ValueError 系），不是 sqlite3 错误
            with elock:
                errors.append(e)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(drop, "DYE-08-SVC-1"),
                pool.submit(drop, "DYE-08-SVC-2")]
        for f in futs:
            f.result(timeout=30)

    assert len(oks) == 1, oks
    assert len(errors) == 1, errors
    assert isinstance(errors[0], ValueError), errors[0]
    assert type(errors[0]).__module__.startswith("services"), type(errors[0])
    rows = _slot_rows(pair_env)
    assert len(rows) == 1


# --------------------------------------------------------------------------- #
# 红源 C-3：不同槽位并发互不影响（门闩按槽隔离，不误杀）
# --------------------------------------------------------------------------- #
def test_dyepair_distinct_slots_both_land(pair_env):
    from services import neuts_svc, dyes_svc
    neuts_svc.create_item({
        "neut_no": "NEUT-18", "drum_no": "DRUM-18", "retan_pct": 8.0,
        "status": "已完成",
    }, "fixture-pair")
    results = {}
    rlock = threading.Lock()

    def drop(slot, dye_no):
        item = dyes_svc.create_item({
            "dye_no": dye_no, "drum_no": slot, "fat_pct": 6.0, "status": "待染",
        }, actor="pair-worker")
        with rlock:
            results[slot] = item

    with ThreadPoolExecutor(max_workers=2) as pool:
        fs = [pool.submit(drop, SLOT, "DYE-08-SOLO"),
              pool.submit(drop, "DRUM-18", "DYE-18-SOLO")]
        for f in fs:
            f.result(timeout=30)
    assert set(results) == {SLOT, "DRUM-18"}
    with pair_env["db"].connect() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM dye_fatliquor").fetchone()["c"]
    # 种子自带 1 行 DYE_-06/DRUM-06 + 本用例 2 行
    assert n >= 3
