import html
from aiogram import Dispatcher, types, F
from aiogram.filters.command import Command

from quiz_bank import QUIZ_BANK, LEVEL_INFO
from ui import main_menu_kb, level_select_kb, resume_kb, format_attempt_line, render_question_text
from db import get_state, clear_state, save_state, fetch_stats_rows
from quiz_engine import start_new_quiz, send_question, finish_quiz


def register_handlers(dp: Dispatcher):

    @dp.message(Command("start"))
    async def cmd_start(message: types.Message):
        await message.answer(
            "Добро пожаловать в OUD-Квиз.\n"
            "Нажмите «Начать игру» или используйте /quiz.",
            reply_markup=main_menu_kb(),
        )

    @dp.message(Command("help"))
    @dp.message(F.text == "Помощь")
    async def cmd_help(message: types.Message):
        await message.answer(
            "Команды:\n"
            "/start — меню\n"
            "/quiz — начать квиз (выбор уровня)\n"
            "/stats — статистика\n"
            "/stop — остановить текущий квиз\n\n"
            "Кнопки A/B/C/D под вопросом — выбирайте вариант ответа.",
            reply_markup=main_menu_kb(),
        )

    @dp.message(Command("stats"))
    @dp.message(F.text == "Моя статистика")
    async def cmd_stats(message: types.Message):
        user_id = message.from_user.id
        total_attempts, rows = await fetch_stats_rows(user_id, limit=10)

        if not rows:
            await message.answer("Пока нет завершённых попыток. Начните квиз: /quiz.", reply_markup=main_menu_kb())
            return

        attempt_lines = []
        for (level, score, total, _wrong, finished_at) in rows:
            attempt_lines.append(format_attempt_line(finished_at, level, score, total))

        text = (
            "Статистика\n"
            f"Попыток: {total_attempts}\n"
            + "\n".join(attempt_lines)
        )

        await message.answer(text, reply_markup=main_menu_kb())

    @dp.message(Command("stop"))
    @dp.message(F.text == "Стоп")
    async def cmd_stop(message: types.Message):
        user_id = message.from_user.id
        state = await get_state(user_id)
        if not state:
            await message.answer("Нет активного квиза.", reply_markup=main_menu_kb())
            return
        await clear_state(user_id)
        await message.answer("Текущий квиз остановлен.", reply_markup=main_menu_kb())

    @dp.message(Command("quiz"))
    @dp.message(F.text.in_({"Начать игру", "Начать квиз"}))
    async def cmd_quiz(message: types.Message):
        user_id = message.from_user.id
        state = await get_state(user_id)

        if state and state["pos"] < len(state["order"]):
            await message.answer(
                "У вас есть незавершённый квиз. Продолжить или начать заново?",
                reply_markup=resume_kb(),
            )
            return

        await message.answer("Выберите уровень сложности:", reply_markup=level_select_kb())

    @dp.callback_query(F.data.startswith("resume|"))
    async def cb_resume(callback: types.CallbackQuery):
        user_id = callback.from_user.id
        action = callback.data.split("|", 1)[1]

        await callback.answer()
        await callback.bot.edit_message_reply_markup(
            chat_id=user_id,
            message_id=callback.message.message_id,
            reply_markup=None,
        )

        if action == "yes":
            await callback.message.answer("Продолжаем квиз.")
            await send_question(callback.message, user_id)
            return

        if action == "restart":
            await clear_state(user_id)
            await callback.message.answer("Ок, начинаем заново. Выберите уровень:", reply_markup=level_select_kb())
            return

    @dp.callback_query(F.data.startswith("level|"))
    async def cb_level(callback: types.CallbackQuery):
        user_id = callback.from_user.id
        level = callback.data.split("|", 1)[1]

        await callback.answer()
        await callback.bot.edit_message_reply_markup(
            chat_id=user_id,
            message_id=callback.message.message_id,
            reply_markup=None,
        )

        if level not in QUIZ_BANK:
            await callback.message.answer("Неизвестный уровень.", reply_markup=main_menu_kb())
            return

        await start_new_quiz(user_id, level)
        await callback.message.answer(f"Стартуем. Уровень: {LEVEL_INFO[level]['title']}")
        await send_question(callback.message, user_id)

    @dp.callback_query(F.data.startswith("ans|"))
    async def cb_answer(callback: types.CallbackQuery):
        user_id = callback.from_user.id
        parts = callback.data.split("|")
        if len(parts) != 4:
            await callback.answer("Некорректный ответ.", show_alert=True)
            return

        _, level, qid_s, idx_s = parts
        try:
            qid = int(qid_s)
            chosen = int(idx_s)
        except ValueError:
            await callback.answer("Некорректные данные.", show_alert=True)
            return

        state = await get_state(user_id)
        if not state:
            await callback.answer("Квиз не активен. Нажмите /quiz.", show_alert=True)
            return

        expected_level = state["level"]
        order = state["order"]
        pos = state["pos"]

        if expected_level != level or pos >= len(order) or order[pos] != qid:
            await callback.answer("Этот вопрос уже неактуален.", show_alert=True)
            return

        q = QUIZ_BANK[level][qid]
        correct = int(q["correct_option"])

        if chosen == correct:
            state["score"] += 1
        else:
            state["wrong"].append(qid)

        total = len(order)
        rendered = render_question_text(
            level=level,
            pos=pos,
            total=total,
            score=state["score"],
            q=q,
            chosen_idx=chosen,
            show_result=True,
        )

        await callback.answer()

        await callback.bot.edit_message_text(
            chat_id=user_id,
            message_id=callback.message.message_id,
            text=rendered,
            parse_mode="HTML",
            reply_markup=None,
        )

        state["pos"] += 1
        await save_state(user_id, state)

        if state["pos"] < len(state["order"]):
            await send_question(callback.message, user_id)
        else:
            await finish_quiz(callback.message, user_id)

    @dp.message()
    async def fallback_message(message: types.Message):
        await message.answer(
            "Не понял команду.\nНажмите «Начать игру» или используйте /quiz.",
            reply_markup=main_menu_kb(),
        )
