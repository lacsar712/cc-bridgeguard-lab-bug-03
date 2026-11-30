"""修链轨丙：并发双路抢「修链redeem_skip_chal争用」，败方零正式改。"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

DB_FILE = ROOT / "data" / "bug_redeem_skip_chal_race.db"
RACE_KEY = "修链redeem_skip_chal争用"

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.DB_PATH = DB_FILE
    if DB_FILE.exists():
        DB_FILE.unlink()
    dbmod.init_db()
    with TestClient(app) as c:
        yield c


def auth(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def posted_count(client, headers) -> int:
    rows = client.get("/api/xchain/redeem-books", headers=headers).json()
    return sum(1 for r in rows if r.get("status") == "posted")


def redeem_payload(code):
    return {
        "book_code": code,
        "intent_id": 3,
        "challenge_lock_id": 2,
        "mint_voucher_id": 2,
    }


def test_duel_bug_redeem_skip_chal_holder_blocks_writer(client):
    """争用键被另一路持有时，写方整笔拒写且零正式改。"""
    admin = auth(client, "admin", "bridge123")
    operator = auth(client)
    assert client.post(
        "/api/locks/acquire", headers=admin, json={"resource_key": RACE_KEY, "reason": "duel_bug_redeem_skip_chal"}
    ).status_code == 200
    n0 = posted_count(client, operator)
    code = f"RDM-BUG03-RACE-{int(time.time() * 1000)}"
    r = client.post("/api/xchain/redeem-books/post", headers=operator, json=redeem_payload(code))
    assert r.status_code == 409, r.text
    assert posted_count(client, operator) == n0
    rows = client.get("/api/xchain/redeem-books", headers=operator).json()
    assert not any(row["book_code"] == code for row in rows)
    assert client.post(
        "/api/locks/release", headers=admin, json={"resource_key": RACE_KEY}
    ).status_code == 200


def test_duel_bug_redeem_skip_chal_release_then_write(client):
    """释放争用键后合法写方复通，且争用键可在写闸回看。"""
    admin = auth(client, "admin", "bridge123")
    operator = auth(client)
    events = client.get("/api/locks", headers=admin).json()
    assert any(e["resource_key"] == RACE_KEY for e in events), events
    code = f"RDM-BUG03-RACE-OK-{int(time.time() * 1000)}"
    r = client.post("/api/xchain/redeem-books/post", headers=operator, json=redeem_payload(code))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "posted"


def test_duel_bug_redeem_skip_chal_pressure(client):
    """双路压测：两轮争用，败方均零正式改。"""
    admin = auth(client, "admin", "bridge123")
    operator = auth(client)
    for i in range(2):
        assert client.post(
            "/api/locks/acquire", headers=admin, json={"resource_key": RACE_KEY, "reason": f"duel-{i}"}
        ).status_code == 200
        n0 = posted_count(client, operator)
        code = f"RDM-BUG03-RACE-P{i}-{int(time.time() * 1000)}-{i}"
        r = client.post("/api/xchain/redeem-books/post", headers=operator, json=redeem_payload(code))
        assert r.status_code == 409, r.text
        assert posted_count(client, operator) == n0
        assert client.post(
            "/api/locks/release", headers=admin, json={"resource_key": RACE_KEY}
        ).status_code == 200
