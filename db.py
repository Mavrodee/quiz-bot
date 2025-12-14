import aiosqlite
import json
import os
import logging
from datetime import datetime

from config import DB_FILENAME

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, DB_FILENAME)

REQUIRED_STATE_COLS = {"user_id", "level", "pos", "score", "order_json", "wrong_json", "started_at"}


async def table_columns(db: aiosqlite.Connection, table: str) -> set[str]:
    async with db.execute(f"PRAGMA table_info({table})") as cur:
        rows = await cur.fetchall()
    return {r[1] for r in rows}


async def ensure_schema_and_migrate(build_order_func):
    """
    build_order_func(level) нужен для миграции старой таблицы (question_index -> новый state).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='quiz_state'"
        ) as cur:
            exists = await cur.fetchone()

        if not exists:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS quiz_state (
                    user_id INTEGER PRIMARY KEY,
                    level TEXT,
                    pos INTEGER,
                    score INTEGER,
                    order_json TEXT,
                    wrong_json TEXT,
                    started_at TEXT
                )
            """)
        else:
            cols = await table_columns(db, "quiz_state")
            if ("question_index" in cols) or (not REQUIRED_STATE_COLS.issubset(cols)):
                logging.warning("Detected old/invalid quiz_state schema. Recreating with migration...")
                await db.execute("ALTER TABLE quiz_state RENAME TO quiz_state_old")

                await db.execute("""
                    CREATE TABLE quiz_state (
                        user_id INTEGER PRIMARY KEY,
                        level TEXT,
                        pos INTEGER,
                        score INTEGER,
                        order_json TEXT,
                        wrong_json TEXT,
                        started_at TEXT
                    )
                """)

                old_cols = await table_columns(db, "quiz_state_old")
                if "question_index" in old_cols:
                    async with db.execute("SELECT user_id, question_index FROM quiz_state_old") as cur2:
                        old_rows = await cur2.fetchall()

                    for user_id, question_index in old_rows:
                        level = "easy"
                        order = build_order_func(level)
                        pos = min(int(question_index or 0), len(order))
                        state = (
                            user_id,
                            level,
                            pos,
                            0,
                            json.dumps(order, ensure_ascii=False),
                            json.dumps([], ensure_ascii=False),
                            datetime.now().isoformat(timespec="seconds"),
                        )
                        await db.execute(
                            """
                            INSERT OR REPLACE INTO quiz_state(user_id, level, pos, score, order_json, wrong_json, started_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            state,
                        )

                await db.execute("DROP TABLE quiz_state_old")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                level TEXT,
                score INTEGER,
                total INTEGER,
                wrong_count INTEGER,
                started_at TEXT,
                finished_at TEXT
            )
        """)
        await db.commit()


async def get_state(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT level, pos, score, order_json, wrong_json, started_at FROM quiz_state WHERE user_id=?",
            (user_id,),
        ) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            level, pos, score, order_json, wrong_json, started_at = row
            return {
                "level": level,
                "pos": int(pos or 0),
                "score": int(score or 0),
                "order": json.loads(order_json) if order_json else [],
                "wrong": json.loads(wrong_json) if wrong_json else [],
                "started_at": started_at,
            }


async def save_state(user_id: int, state: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO quiz_state(user_id, level, pos, score, order_json, wrong_json, started_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                state["level"],
                state["pos"],
                state["score"],
                json.dumps(state["order"], ensure_ascii=False),
                json.dumps(state["wrong"], ensure_ascii=False),
                state["started_at"],
            ),
        )
        await db.commit()


async def clear_state(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM quiz_state WHERE user_id=?", (user_id,))
        await db.commit()


async def add_result(user_id: int, level: str, score: int, total: int, wrong_count: int, started_at: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO quiz_results(user_id, level, score, total, wrong_count, started_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                level,
                score,
                total,
                wrong_count,
                started_at,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        await db.commit()


async def fetch_stats_rows(user_id: int, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM quiz_results WHERE user_id=?",
            (user_id,),
        ) as cur_count:
            total_attempts = (await cur_count.fetchone())[0] or 0

        async with db.execute(
            """
            SELECT level, score, total, wrong_count, finished_at
            FROM quiz_results
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ) as cur:
            rows = await cur.fetchall()

    return total_attempts, rows
