import html
from datetime import datetime
from aiogram import types
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from quiz_bank import LEVEL_INFO


def option_label(idx: int) -> str:
    return chr(ord("A") + idx)


def render_question_text(
    level: str,
    pos: int,
    total: int,
    score: int,
    q: dict,
    chosen_idx: int | None = None,
    show_result: bool = False,
) -> str:
    question_text = html.escape(q["question"])
    correct_idx = int(q["correct_option"])

    lines = []
    for idx, opt in enumerate(q["options"]):
        label = option_label(idx)
        opt_text = html.escape(opt)

        mark = ""
        if show_result and chosen_idx is not None:
            if idx == correct_idx:
                mark = " ✅"
            if idx == chosen_idx and idx != correct_idx:
                mark = " ❌"

        lines.append(f"<b>{label})</b> {opt_text}{mark}")

    options_block = "\n".join(lines)
    sep = "━━━━━━━━━━━━━━━━━━"

    header = (
        f"<b>Квиз — {html.escape(LEVEL_INFO[level]['title'])}</b>\n"
        f"<b>Вопрос:</b> {pos + 1}/{total}    <b>Счёт:</b> {score}\n"
        f"{sep}\n"
        f"<b>{question_text}</b>\n\n"
        f"{options_block}"
    )

    if not show_result:
        return header + "\n\n<i>Нажмите кнопку A/B/C/D, чтобы ответить.</i>"

    chosen_label = option_label(chosen_idx) if chosen_idx is not None else "?"
    correct_label = option_label(correct_idx)

    chosen_text = "?"
    if chosen_idx is not None and 0 <= chosen_idx < len(q["options"]):
        chosen_text = html.escape(q["options"][chosen_idx])

    if chosen_idx == correct_idx:
        result_line = (
            f"\n\n<b>Ваш ответ:</b> {chosen_label}) {chosen_text}\n"
            f"<b>Результат:</b> ✅ Верно"
        )
    else:
        correct_text = html.escape(q["options"][correct_idx])
        result_line = (
            f"\n\n<b>Ваш ответ:</b> {chosen_label}) {chosen_text}\n"
            f"<b>Правильный ответ:</b> {correct_label}) {correct_text}\n"
            f"<b>Результат:</b> ❌ Неправильно"
        )

    return header + result_line


def format_attempt_line(finished_at: str, level: str, score: int, total: int) -> str:
    ddmm = "??.??"
    if finished_at:
        try:
            dt = datetime.fromisoformat(finished_at)
            ddmm = dt.strftime("%d.%m")
        except Exception:
            pass

    lvl = LEVEL_INFO.get(level, {}).get("title", level)
    return f"{ddmm} [ {lvl} - {score}/{total}]"


def main_menu_kb():
    builder = ReplyKeyboardBuilder()
    builder.add(types.KeyboardButton(text="Начать игру"))
    builder.add(types.KeyboardButton(text="Моя статистика"))
    builder.add(types.KeyboardButton(text="Помощь"))
    builder.add(types.KeyboardButton(text="Стоп"))
    builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True)


def level_select_kb():
    builder = InlineKeyboardBuilder()
    builder.add(types.InlineKeyboardButton(text="🟢 Легкий (10 вопросов)", callback_data="level|easy"))
    builder.add(types.InlineKeyboardButton(text="🟡 Средний (15 вопросов)", callback_data="level|medium"))
    builder.add(types.InlineKeyboardButton(text="🔴 Сложный (20 вопросов)", callback_data="level|hard"))
    builder.adjust(1)
    return builder.as_markup()


def resume_kb():
    builder = InlineKeyboardBuilder()
    builder.add(types.InlineKeyboardButton(text="▶️ Продолжить", callback_data="resume|yes"))
    builder.add(types.InlineKeyboardButton(text="🔁 Начать заново", callback_data="resume|restart"))
    builder.adjust(1)
    return builder.as_markup()


def generate_options_keyboard(level: str, qid: int, answer_options: list[str]):
    builder = InlineKeyboardBuilder()
    for idx, _ in enumerate(answer_options):
        builder.add(
            types.InlineKeyboardButton(
                text=option_label(idx),
                callback_data=f"ans|{level}|{qid}|{idx}",
            )
        )
    builder.adjust(2)
    return builder.as_markup()
