"""审计日志只读。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from auth import current_user
from db import connect, rows_to_list
from policies import redeem_challenge_state

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(
    user=Depends(current_user),
    action: str | None = Query(None),
    limit: int = Query(200, le=500),
):
    with connect() as conn:
        q = "SELECT * FROM audit_logs WHERE 1=1"
        args: list = []
        if action:
            q += " AND action LIKE ?"
            args.append(f"%{action}%")
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return rows_to_list(conn.execute(q, args).fetchall())


@router.get("/redeem-ledger")
def redeem_ledger(user=Depends(current_user), limit: int = Query(200, le=500)):
    """赎回过账页：审计视角回看每笔入账的挑战锁态，无锁 posted 须显红。"""
    with connect() as conn:
        rows = rows_to_list(
            conn.execute("SELECT * FROM redeem_books ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        )
        out = []
        for row in rows:
            state, ok = redeem_challenge_state(conn, row["intent_id"], row.get("challenge_lock_id"))
            row = dict(row)
            row["challenge_state"] = state
            row["lock_ok"] = ok
            row["effective_status"] = row["status"] if ok or row["status"] != "posted" else "unbacked"
            out.append(row)
        return out
