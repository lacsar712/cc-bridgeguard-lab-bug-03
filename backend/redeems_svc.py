"""赎回册回写 — 须挑战期锁。"""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from db import audit, connect, row_to_dict, rows_to_list, record_change
from locks import release, try_acquire
from policies import redeem_challenge_state, require_challenge_for_redeem

RACE_KEY = "修链redeem_skip_chal争用"


def redeem_lock_state(conn, rows: list[dict]) -> list[dict]:
    """赎回册读视图附锁态，禁止把无挑战锁赎映成已过账。"""
    out = []
    for row in rows:
        state, ok = redeem_challenge_state(conn, row["intent_id"], row.get("challenge_lock_id"))
        row = dict(row)
        row["challenge_state"] = state
        row["lock_ok"] = ok
        row["effective_status"] = row["status"] if ok or row["status"] != "posted" else "unbacked"
        out.append(row)
    return out


router = APIRouter(prefix="/api/xchain/redeem-books", tags=["redeem-books"])


class RedeemBody(BaseModel):
    book_code: str = Field(min_length=2, max_length=40)
    intent_id: int
    challenge_lock_id: int
    mint_voucher_id: int
    redeem_amount: str = "0"
    note: str = ""


@router.get("")
def list_books(user=Depends(current_user)):
    with connect() as conn:
        rows = rows_to_list(conn.execute("SELECT * FROM redeem_books ORDER BY id DESC").fetchall())
        return redeem_lock_state(conn, rows)


@router.post("/post")
def post_redeem_book(body: RedeemBody, user=Depends(require_roles("operator", "admin"))):
    with connect() as conn:
        if not try_acquire(conn, RACE_KEY, user["username"], "赎回落挑战锁写入"):
            raise HTTPException(409, f"写路径资源被占用：{RACE_KEY}")
        conn.commit()
        try:
            before = conn.execute("SELECT COUNT(*) c FROM redeem_books WHERE status='posted'").fetchone()["c"]
            require_challenge_for_redeem(conn, body.intent_id, body.challenge_lock_id)
            mint = conn.execute(
                "SELECT * FROM mint_vouchers WHERE id=? AND voucher_kind='official' AND status='active'",
                (body.mint_voucher_id,),
            ).fetchone()
            if not mint or mint["intent_id"] != body.intent_id:
                raise HTTPException(409, "须持有效正式凭证")
            if conn.execute("SELECT id FROM redeem_books WHERE book_code=?", (body.book_code,)).fetchone():
                raise HTTPException(409, "册号重复")
            cur = conn.execute(
                "INSERT INTO redeem_books(book_code,intent_id,challenge_lock_id,mint_voucher_id,status,redeem_amount,"
                "posted_at,posted_by,note) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    body.book_code,
                    body.intent_id,
                    body.challenge_lock_id,
                    body.mint_voucher_id,
                    "posted",
                    body.redeem_amount or mint["minted_amount"],
                    time.time(),
                    user["username"],
                    body.note,
                ),
            )
            bid = cur.lastrowid
            after = conn.execute("SELECT COUNT(*) c FROM redeem_books WHERE status='posted'").fetchone()["c"]
            if after != before + 1:
                raise HTTPException(500, "赎回册计数异常")
            conn.execute("UPDATE lock_intents SET status='redeeming' WHERE id=?", (body.intent_id,))
            audit(conn, user["username"], "redeem.post", body.book_code, body.redeem_amount)
            record_change(conn, "redeem_books", bid, "status", "draft", "posted", user["username"])
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            try:
                release(conn, RACE_KEY, user["username"])
                conn.commit()
            except Exception:
                conn.rollback()
        row = conn.execute("SELECT * FROM redeem_books WHERE id=?", (bid,)).fetchone()
        return redeem_lock_state(conn, [row_to_dict(row)])[0]


@router.post("/shadow")
def shadow_redeem(body: RedeemBody, user=Depends(require_roles("operator", "admin"))):
    with connect() as conn:
        if conn.execute("SELECT id FROM redeem_books WHERE book_code=?", (body.book_code,)).fetchone():
            raise HTTPException(409, "册号重复")
        cur = conn.execute(
            "INSERT INTO redeem_books(book_code,intent_id,challenge_lock_id,mint_voucher_id,status,redeem_amount,"
            "posted_at,posted_by,note) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                body.book_code,
                body.intent_id,
                body.challenge_lock_id,
                body.mint_voucher_id,
                "draft",
                body.redeem_amount,
                None,
                user["username"],
                body.note,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM redeem_books WHERE id=?", (cur.lastrowid,)).fetchone()
        return redeem_lock_state(conn, [row_to_dict(row)])[0]
