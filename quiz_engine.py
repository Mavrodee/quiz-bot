from datetime import datetime
from aiogram import types

from quiz_bank import QUIZ_BANK, LEVEL_INFO
from ui import render_question_text, generate_options_keyboard, main_menu_kb
from db import get_state, save_state, clear_state, add_result


def build_order(level: str) -> list[int]:
    n = LEVEL_INFO[level]["count"]
    questions = QUIZ_BANK[level]
    return list(range(min(n, len(questions))))


async def start_new_quiz(user_id: int, level: str, custom_order: list[int] | None = None):
    order = custom_order if custom_order is not None else build_order(level)
    state = {
        "level": level,
        "pos": 0,
        "score": 0,
        "order": order,
        "wrong": [],
        "started_at": datetime.now().isoformat(timespec="seconds"),
    }
    await save_state(user_id, state)


async def send_question(message: types.Message, user_id: int):
    state = await get_state(user_id)
    if not state:
        await message.answer("Сначала начните квиз: /quiz или кнопка «Начать игру».", reply_markup=main_menu_kb())
        return

    level = state["level"]
    order = state["order"]
    pos = state["pos"]
    score = state["score"]
    total = len(order)

    if pos >= total:
        await finish_quiz(message, user_id)
        return

    qid = order[pos]
    q = QUIZ_BANK[level][qid]
    kb = generate_options_keyboard(level, qid, q["options"])

    text = render_question_text(level, pos, total, score, q, chosen_idx=None, show_result=False)

    await message.answer(
        text,
        reply_markup=kb,
        parse_mode="HTML",
    )


async def finish_quiz(message: types.Message, user_id: int):
    state = await get_state(user_id)
    if not state:
        await message.answer("Нет активного квиза.", reply_markup=main_menu_kb())
        return

    level = state["level"]
    total = len(state["order"])
    score = state["score"]
    wrong_count = len(state["wrong"])
    started_at = state["started_at"]

    await add_result(user_id, level, score, total, wrong_count, started_at)
    await clear_state(user_id)

    await message.answer(
        "<b>Квиз завершён</b>\n\n"
        f"<b>Уровень:</b> {LEVEL_INFO[level]['title']}\n"
        f"<b>Результат:</b> {score}/{total}\n"
        f"<b>Ошибок:</b> {wrong_count}\n",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
