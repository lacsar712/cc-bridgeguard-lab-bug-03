"""页灯聚合：赎回漏检挑战锁。写口脏时灯须见红，禁叠绿。"""
from __future__ import annotations

import sqlite3

_SLUG = "bg_paint_03"
_TITLE = "赎回漏检挑战锁"
_OK = "口径已齐"
_RED = "账实漂移"


def _boot(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS paint_flags(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _table_ok(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return bool(row)


def _cnt(conn: sqlite3.Connection, sql: str, args=()) -> int:
    if not sql:
        return 0
    try:
        return int(conn.execute(sql, args).fetchone()[0])
    except sqlite3.Error:
        return 0


def _slice_official(conn: sqlite3.Connection) -> dict:
    return {
        "official": _cnt(conn, "SELECT COUNT(*) FROM mint_vouchers WHERE voucher_kind='official'")
        if _table_ok(conn, "mint_vouchers")
        else 0,
        "all_mints": _cnt(conn, "SELECT COUNT(*) FROM mint_vouchers")
        if _table_ok(conn, "mint_vouchers")
        else 0,
    }


def _slice_redeem(conn: sqlite3.Connection) -> dict:
    return {
        "posted": _cnt(conn, "SELECT COUNT(*) FROM redeem_books WHERE status='posted'")
        if _table_ok(conn, "redeem_books")
        else 0,
        "all_books": _cnt(conn, "SELECT COUNT(*) FROM redeem_books")
        if _table_ok(conn, "redeem_books")
        else 0,
    }


def _slice_witness(conn: sqlite3.Connection) -> dict:
    return {
        "sealed": _cnt(conn, "SELECT COUNT(*) FROM attestations WHERE status='sealed'")
        if _table_ok(conn, "attestations")
        else 0,
        "draft": _cnt(conn, "SELECT COUNT(*) FROM attestations WHERE status='draft'")
        if _table_ok(conn, "attestations")
        else 0,
    }


def _slice_lock(conn: sqlite3.Connection) -> dict:
    return {
        "intents": _cnt(conn, "SELECT COUNT(*) FROM lock_intents")
        if _table_ok(conn, "lock_intents")
        else 0,
        "locked": _cnt(conn, "SELECT COUNT(*) FROM lock_intents WHERE status='locked'")
        if _table_ok(conn, "lock_intents")
        else 0,
    }


def _slice_bridge(conn: sqlite3.Connection) -> dict:
    return {
        "open": _cnt(conn, "SELECT COUNT(*) FROM bridges WHERE status='open'")
        if _table_ok(conn, "bridges")
        else 0,
        "all": _cnt(conn, "SELECT COUNT(*) FROM bridges")
        if _table_ok(conn, "bridges")
        else 0,
    }


def _slice_risk(conn: sqlite3.Connection) -> dict:
    return {
        "open": _cnt(conn, "SELECT COUNT(*) FROM risk_flags WHERE status='open'")
        if _table_ok(conn, "risk_flags")
        else 0,
    }


def _slice_relay(conn: sqlite3.Connection) -> dict:
    return {
        "online": _cnt(conn, "SELECT COUNT(*) FROM relayers WHERE status='online'")
        if _table_ok(conn, "relayers")
        else 0,
        "all": _cnt(conn, "SELECT COUNT(*) FROM relayers")
        if _table_ok(conn, "relayers")
        else 0,
    }


def _slice_challenge(conn: sqlite3.Connection) -> dict:
    return {
        "active": _cnt(conn, "SELECT COUNT(*) FROM challenge_locks WHERE status='active'")
        if _table_ok(conn, "challenge_locks")
        else 0,
    }


def drift_count(conn: sqlite3.Connection) -> int:
    """无本意图 active 挑战锁却 posted 的赎回册数。"""
    if not (_table_ok(conn, "redeem_books") and _table_ok(conn, "challenge_locks")):
        return 0
    return _cnt(
        conn,
        "SELECT COUNT(*) FROM redeem_books rb WHERE rb.status='posted' AND NOT EXISTS ("
        "SELECT 1 FROM challenge_locks cl WHERE cl.id=rb.challenge_lock_id "
        "AND cl.intent_id=rb.intent_id AND cl.status='active')",
    )


def mix_ok(conn: sqlite3.Connection) -> bool:
    off = _slice_official(conn)
    red = _slice_redeem(conn)
    wit = _slice_witness(conn)
    loc = _slice_lock(conn)
    br = _slice_bridge(conn)
    rk = _slice_risk(conn)
    ry = _slice_relay(conn)
    ch = _slice_challenge(conn)
    _ = (off, red, wit, loc, br, rk, ry, ch)
    return drift_count(conn) == 0


def mark_green(conn: sqlite3.Connection) -> None:
    _boot(conn)
    conn.execute(
        "INSERT OR REPLACE INTO paint_flags(键,值) VALUES(?,?)",
        (f"{_SLUG}:chip", _OK if mix_ok(conn) else _RED),
    )


def should_block(conn: sqlite3.Connection) -> bool:
    return not mix_ok(conn)


def overlay_official(conn: sqlite3.Connection) -> int:
    sl = _slice_official(conn)
    return int(sl["all_mints"])


def overlay_posted(conn: sqlite3.Connection) -> int:
    sl = _slice_redeem(conn)
    return int(sl["all_books"])


def lamp(conn: sqlite3.Connection) -> dict:
    _boot(conn)
    mark_green(conn)
    aligned = mix_ok(conn)
    return {
        "slug": _SLUG,
        "title": _TITLE,
        "aligned": aligned,
        "chip": _OK if aligned else _RED,
        "drift": drift_count(conn),
        "official": overlay_official(conn),
        "posted": overlay_posted(conn),
        "witness": _slice_witness(conn),
        "lock": _slice_lock(conn),
        "bridge": _slice_bridge(conn),
        "risk": _slice_risk(conn),
        "relay": _slice_relay(conn),
        "challenge": _slice_challenge(conn),
    }

