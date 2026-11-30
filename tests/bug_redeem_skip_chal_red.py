"""修链轨甲：无挑战锁仍 posted 赎回（失败测）。"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

DB_FILE = ROOT / "data" / "bug_redeem_skip_chal_red.db"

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


def test_red_challenge_lock_of_other_intent_rejected(client):
    """无挑战锁仍入账：整笔拒写，正式赎回册零增。"""
    h = auth(client)
    n0 = posted_count(client, h)
    code = f"RDM-BUG03-RED-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/redeem-books/post",
        headers=h,
        json={
            "book_code": code,
            "intent_id": 3,
            "challenge_lock_id": 1,  # 锁属于意图 1，意图 3 的挑战锁为 2
            "mint_voucher_id": 2,
        },
    )
    assert r.status_code == 409, r.text
    assert posted_count(client, h) == n0
    rows = client.get("/api/xchain/redeem-books", headers=h).json()
    assert not any(row["book_code"] == code for row in rows)


def test_red_unknown_challenge_lock_rejected(client):
    """挑战锁缺失须回滚，不得落 posted。"""
    h = auth(client)
    n0 = posted_count(client, h)
    code = f"RDM-BUG03-RED-X-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/redeem-books/post",
        headers=h,
        json={
            "book_code": code,
            "intent_id": 3,
            "challenge_lock_id": 999,
            "mint_voucher_id": 2,
        },
    )
    assert r.status_code == 409, r.text
    assert posted_count(client, h) == n0


def test_red_challenge_open_requires_eligible_intent(client):
    """挑战期服务跨文件闸：草案意图不得直接开挑战期。"""
    h = auth(client)
    code = f"INT-BUG03-RED-{int(time.time() * 1000)}"
    intent = client.post(
        "/api/xchain/lock-intents",
        headers=h,
        json={
            "intent_code": code,
            "bridge_id": 1,
            "src_chain_id": 1,
            "asset_symbol": "WETH",
            "amount_wei": "1",
            "depositor": "0xbug03",
        },
    ).json()
    assert intent["status"] == "draft"
    r = client.post(
        "/api/xchain/challenge-locks",
        headers=h,
        json={"lock_code": f"CHL-BUG03-RED-{int(time.time() * 1000)}", "intent_id": intent["id"]},
    )
    assert r.status_code == 409, r.text
