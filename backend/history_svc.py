"""变更时间线。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/timeline")
def timeline(user=Depends(current_user), limit: int = Query(100, le=500)):
    with connect() as conn:
        changes = rows_to_list(
            conn.execute(
                "SELECT * FROM change_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        )
        audits = rows_to_list(
            conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        )
        return {"changes": changes, "audits": audits}


@router.get("/entity/{entity_type}/{entity_id}")
def entity_history(entity_type: str, entity_id: int, user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(
            conn.execute(
                "SELECT * FROM change_history WHERE entity_type=? AND entity_id=? ORDER BY id",
                (entity_type, entity_id),
            ).fetchall()
        )


@router.get("/redeem-drift")
def redeem_drift(user=Depends(current_user)):
    """赎册锁态截图：无本意图 active 挑战锁仍 posted 的账实漂移。"""
    with connect() as conn:
        rows = rows_to_list(
            conn.execute(
                "SELECT rb.*, cl.lock_code, cl.status challenge_lock_status, cl.intent_id challenge_intent_id "
                "FROM redeem_books rb LEFT JOIN challenge_locks cl ON cl.id=rb.challenge_lock_id "
                "WHERE rb.status='posted' ORDER BY rb.id"
            ).fetchall()
        )
        out = []
        for row in rows:
            if row["challenge_lock_id"] is None or row["challenge_lock_status"] is None:
                state = "missing"
            elif row["challenge_intent_id"] != row["intent_id"]:
                state = "foreign"
            elif row["challenge_lock_status"] == "active":
                state = "active"
            else:
                state = row["challenge_lock_status"]
            if state == "active":
                continue
            row = dict(row)
            row["challenge_state"] = state
            out.append(row)
        return {"mismatch_count": len(out), "rows": out}
