# -*- coding: utf-8 -*-
from __future__ import annotations
from db import connect, ensure_db, now_iso
from auth import ensure_users


def seed_data() -> None:
    ensure_users()
    ensure_db()
    with connect() as conn:
        # 任取第一业务表判断是否已有种子
        first = 'raw_hide'
        n = conn.execute(f"SELECT COUNT(*) AS c FROM {first}").fetchone()["c"]
        if n:
            return
        conn.execute("INSERT INTO raw_hide(hide_lot, species, wet_kg, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['HIDE-01', 'SPEC-01', 11.0, '草稿', 'seed-hides', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO lime_unhair(lime_no, hide_lot, lime_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['LIME-02', 'HIDE-02', 12.0, '试灰', 'seed-limes', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO pickle_bath(pickle_no, hide_lot, ph, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['PICK-03', 'HIDE-03', 13.0, '试酸', 'seed-pickles', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO tan_drum(drum_no, hide_lot, chrome_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['DRUM-04', 'HIDE-04', 14.0, '待开', 'seed-drums', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO neutral_retan(neut_no, drum_no, retan_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['NEUT-05', 'DRUM-05', 15.0, '进行中', 'seed-neuts', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO dye_fatliquor(dye_no, drum_no, fat_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['DYE_-06', 'DRUM-06', 16.0, '待染', 'seed-dyes', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO dry_set(dry_no, drum_no, moisture_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['DRY_-07', 'DRUM-07', 17.0, '未干', 'seed-dries', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO tan_cert(cert_no, drum_no, grade, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['CERT-08', 'DRUM-08', 18.0, '草稿', 'seed-certs', 'seeder', now_iso(), now_iso()])
        conn.commit()
