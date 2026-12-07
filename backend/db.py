# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("LEATHERTAN_DATA") or "/data")
DB_PATH = DATA / "leathertan.sqlite3"


def data_dir() -> Path:
    """运行时读取数据目录：测试用 monkeypatch 切换 LEATHERTAN_DATA 后立即生效。"""
    return Path(os.environ.get("LEATHERTAN_DATA") or "/data")


def db_path() -> Path:
    return data_dir() / "leathertan.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_hide(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  hide_lot TEXT NOT NULL,
  species TEXT NOT NULL,
  wet_kg REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS lime_unhair(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lime_no TEXT NOT NULL,
  hide_lot TEXT NOT NULL,
  lime_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS pickle_bath(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pickle_no TEXT NOT NULL,
  hide_lot TEXT NOT NULL,
  ph REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS tan_drum(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  drum_no TEXT NOT NULL,
  hide_lot TEXT NOT NULL,
  chrome_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS neutral_retan(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  neut_no TEXT NOT NULL,
  drum_no TEXT NOT NULL,
  retan_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS dye_fatliquor(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dye_no TEXT NOT NULL,
  drum_no TEXT NOT NULL,
  fat_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS dry_set(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dry_no TEXT NOT NULL,
  drum_no TEXT NOT NULL,
  moisture_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS tan_cert(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cert_no TEXT NOT NULL,
  drum_no TEXT NOT NULL,
  grade REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT, row_id INTEGER, action TEXT, detail TEXT, actor TEXT, created_at TEXT
);
-- lt06 分区缺口台账：一个槽位（drum_no）一枚稳定缺口戳，缺口戳不洗（补齐只改状态、不删行）
CREATE TABLE IF NOT EXISTS gap_zone(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slot_key TEXT UNIQUE NOT NULL,
  stamp_token TEXT NOT NULL,
  gap_code TEXT NOT NULL DEFAULT 'ZONE_INCOMPLETE',
  reason TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'scan',
  status TEXT NOT NULL DEFAULT '缺口',
  last_actor TEXT,
  first_seen_at TEXT,
  updated_at TEXT,
  cleared_at TEXT,
  detail_json TEXT
);
-- lt06 形态乙旁路：缺口期配色心愿队列（主配色档 dye_fatliquor 零改）
CREATE TABLE IF NOT EXISTS dye_wish(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  wish_no TEXT UNIQUE NOT NULL,
  slot_key TEXT NOT NULL,
  dye_no TEXT NOT NULL,
  fat_pct REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT '待物化',
  payload_json TEXT,
  actor TEXT,
  session_id TEXT,
  shadow_id INTEGER,
  created_at TEXT,
  updated_at TEXT,
  archived_at TEXT
);
-- lt06 形态乙影子草稿色条：只读归档轨，永不混入配色正式读集合
CREATE TABLE IF NOT EXISTS dye_shadow(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  strip_no TEXT UNIQUE NOT NULL,
  slot_key TEXT NOT NULL,
  dye_no TEXT NOT NULL,
  fat_pct REAL NOT NULL DEFAULT 0,
  reason TEXT,
  gap_stamp TEXT,
  track TEXT NOT NULL DEFAULT 'shadow_archive',
  read_only INTEGER NOT NULL DEFAULT 1,
  wish_id INTEGER,
  actor TEXT,
  created_at TEXT,
  archived_at TEXT
);
-- lt06 争用门的库级兜底：同一槽位的正式色浆主行至多一笔（应用层另有按槽锁串行）
CREATE UNIQUE INDEX IF NOT EXISTS ux_dye_slot_formal ON dye_fatliquor(drum_no);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def audit(table: str, row_id: int, action: str, detail: str, actor: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) VALUES (?,?,?,?,?,?)",
            (table, row_id, action, detail, actor, now_iso()),
        )
        conn.commit()
