"""修链轨乙：赎回册把无挑战锁赎映成已过账假绿（失败测）。"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

DB_FILE = ROOT / "data" / "bug_redeem_skip_chal_fake.db"

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.DB_PATH = DB_FILE
    if DB_FILE.exists():
        DB_FILE.unlink()
    dbmod.init_db()
    dirty_code = f"RDM-BUG03-FAKE-{int(time.time() * 1000)}"
    # 历史脏账：意图 3 的赎回册挂在意图 1 的挑战锁上，仍以 posted 落库。
    with dbmod.connect() as conn:
        conn.execute(
            "INSERT INTO redeem_books(book_code,intent_id,challenge_lock_id,mint_voucher_id,status,"
            "redeem_amount,posted_at,posted_by,note) VALUES(?,?,?,?,?,?,?,?,?)",
            (dirty_code, 3, 1, 2, "posted", "1", time.time(), "legacy", "埋雷复现：无本意图挑战锁仍 posted"),
        )
        conn.commit()
    with TestClient(app) as c:
        yield c


def auth(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _dirty_row(client, headers):
    rows = client.get("/api/xchain/redeem-books", headers=headers).json()
    return next(r for r in rows if str(r["book_code"]).startswith("RDM-BUG03-FAKE"))


def test_fake_dirty_posted_not_green(client):
    """赎回册不得把无挑战锁赎映成已过账假绿。"""
    h = auth(client)
    row = _dirty_row(client, h)
    assert row.get("lock_ok") is False, row
    assert row.get("challenge_state") in ("foreign", "missing"), row
    assert row.get("effective_status") != "posted", row


def test_fake_backed_book_keeps_lock_state(client):
    """合法赎回册须附锁态，且仍为 posted。"""
    h = auth(client)
    rows = client.get("/api/xchain/redeem-books", headers=h).json()
    ok = next(r for r in rows if r["book_code"] == "RDM-2001")
    assert ok.get("lock_ok") is True, ok
    assert ok.get("challenge_state") == "active", ok
    assert ok.get("effective_status") == "posted", ok


def test_fake_dashboard_does_not_count_drift_as_posted(client):
    """总览入账数与页灯须按锁态核账，禁叠绿。"""
    h = auth(client, "admin", "bridge123")
    d = client.get("/api/dashboard", headers=h).json()
    assert d["posted_redeems"] == 1, d
    assert d["unbacked_posted_redeems"] == 1, d
    assert d["paint_chip"]["aligned"] is False, d["paint_chip"]
    assert d["paint_chip"]["chip"] != "口径已齐", d["paint_chip"]


def test_fake_ledger_snapshot_exposes_lock_state(client):
    """赎册附锁态截图：沿革服务须可回看无锁 posted 账实漂移。"""
    h = auth(client, "admin", "bridge123")
    r = client.get("/api/history/redeem-drift", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mismatch_count"] == 1, body
    assert body["rows"][0]["book_code"].startswith("RDM-BUG03-FAKE"), body
    assert body["rows"][0]["challenge_state"] in ("foreign", "missing"), body
