import os
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from dotenv import load_dotenv
from json_store_api import get_lesson_by_number
from tests_api import get_tests_by_lesson, check_answer

# Logger
logging.basicConfig(level=logging.INFO)

# Load environment variables
load_dotenv()
API_TOKEN = os.getenv('MAIN_BOT_TOKEN')
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Prepare Reply Keyboard for start (one-time use)
start_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Start Learning")]],
    resize_keyboard=True,
    one_time_keyboard=True
)


# Define states
class UserStates(StatesGroup):
    watching = State()
    taking_test = State()


# /start handler with button
@dp.message(Command('start'))
async def cmd_start(message: types.Message, state: FSMContext):
    # Initialize user progress when starting
    await state.update_data(completed_lessons=[])
    await message.answer(
        "Ласкаво просимо! Натисни кнопку нижче, щоб почати навчання.",
        reply_markup=start_kb
    )


# Handler for "Start learning" button: send first lesson with inline buttons
@dp.message(F.text.lower() == "start learning")
async def cmd_start_learning(message: types.Message, state: FSMContext):
    lesson_no = 1
    lesson = get_lesson_by_number(lesson_no)
    if not lesson:
        return await message.reply("Урок 1 не знайдено.")

    # send lesson
    await bot.copy_message(
        chat_id=message.chat.id,
        from_chat_id=lesson['chat_id'],
        message_id=lesson['message_id']
    )

    # set state
    await state.set_state(UserStates.watching)
    await state.update_data(current=lesson_no)

    # Create buttons for lesson actions (no next button initially)
    lesson_buttons = await create_lesson_buttons(lesson_no, state)
    await message.answer("Оберіть дію:", reply_markup=lesson_buttons)


async def create_lesson_buttons(lesson_no: int, state: FSMContext) -> InlineKeyboardMarkup:
    """Create inline buttons for lesson actions"""
    buttons = []

    # Get user's completed lessons
    data = await state.get_data()
    completed_lessons = data.get("completed_lessons", [])

    # Check if there's a test for this lesson
    tests = get_tests_by_lesson(lesson_no)
    if tests:
        # If lesson is not completed, show test button
        if lesson_no not in completed_lessons:
            buttons.append([InlineKeyboardButton(text="📝 Пройти тест", callback_data=f"test_{lesson_no}")])
        else:
            # If lesson is completed, show that test is passed
            buttons.append(
                [InlineKeyboardButton(text="✅ Тест пройдено успішно", callback_data=f"test_passed_{lesson_no}")])

    # Show Next button only if current lesson is completed OR if there's no test for this lesson
    if lesson_no in completed_lessons or not tests:
        next_lesson = get_lesson_by_number(lesson_no + 1)
        if next_lesson:
            buttons.append([InlineKeyboardButton(text="➡️ Наступний урок", callback_data=f"next_{lesson_no}")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


# Callback handler for "Next" button
@dp.callback_query(F.data.startswith("next_"))
async def handle_next_lesson(callback: CallbackQuery, state: FSMContext):
    current_lesson = int(callback.data.split("_")[1])
    next_lesson_no = current_lesson + 1

    # Check if user completed current lesson (if it has a test)
    data = await state.get_data()
    completed_lessons = data.get("completed_lessons", [])
    current_tests = get_tests_by_lesson(current_lesson)

    if current_tests and current_lesson not in completed_lessons:
        await callback.answer("Спочатку пройдіть тест для поточного уроку!", show_alert=True)
        return

    lesson = get_lesson_by_number(next_lesson_no)
    if not lesson:
        await callback.message.edit_text(
            "📚 Це останній урок курсу!\n\n🎉 Вітаємо з завершенням навчання! 🎉\n\nВи можете переглянути будь-який урок за допомогою команди /lesson <номер>"
        )
        await callback.answer("Курс завершено!", show_alert=True)
        await state.clear()
        return

    # Send next lesson
    await bot.copy_message(
        chat_id=callback.message.chat.id,
        from_chat_id=lesson['chat_id'],
        message_id=lesson['message_id']
    )

    await state.update_data(current=next_lesson_no)

    # Create buttons for this lesson
    lesson_buttons = await create_lesson_buttons(next_lesson_no, state)
    await callback.message.answer("Оберіть дію:", reply_markup=lesson_buttons)

    await callback.answer()


# helper to send question #idx from state
async def _send_test_question(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    test_list = data["test_list"]
    idx = data["test_idx"]

    # if we're past the end, finish up
    if idx >= len(test_list):
        # Check if user answered all questions correctly
        lesson_no = data["test_lesson"]
        correct_answers = data.get("test_correct_answers", 0)
        total_questions = len(test_list)

        if correct_answers == total_questions:
            # All answers correct - mark lesson as completed
            completed_lessons = data.get("completed_lessons", [])
            if lesson_no not in completed_lessons:
                completed_lessons.append(lesson_no)
                await state.update_data(completed_lessons=completed_lessons)

            await callback.message.edit_text(
                f"🎉 Відмінно! Ви правильно відповіли на всі питання ({correct_answers}/{total_questions})!\n\n"
                "✅ Тест пройдено успішно!"
            )

            # Create updated buttons for the lesson
            lesson_buttons = await create_lesson_buttons(lesson_no, state)
            await callback.message.answer("Тепер ви можете перейти до наступного уроку:", reply_markup=lesson_buttons)
        else:
            # Not all answers correct - test failed
            await callback.message.edit_text(
                f"❌ Тест не пройдено!\n\n"
                f"Правильних відповідей: {correct_answers}/{total_questions}\n"
                f"Для проходження потрібно відповісти правильно на всі питання.\n\n"
                "💡 Спробуйте ще раз!"
            )

            # Create retry button
            retry_button = InlineKeyboardMarkup(
                inline_keyboard=[[
                    InlineKeyboardButton(text="🔄 Пройти тест знову", callback_data=f"test_{lesson_no}")
                ]]
            )
            await callback.message.answer("Ви можете пройти тест повторно:", reply_markup=retry_button)

        await state.set_state(UserStates.watching)
        return

    q = test_list[idx]
    opts = q["options"]
    # build inline keyboard with question index in callback_data
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{chr(65 + i)}) {o}",
                    callback_data=f"answer_{data['test_lesson']}_{idx}_{i}"
                )
            ]
            for i, o in enumerate(opts)
        ]
    )

    await callback.message.edit_text(
        f"📝 Тест до уроку {data['test_lesson']}\n\n❓ Питання {idx + 1}/{len(test_list)}\n\n{q['question']}",
        reply_markup=kb
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("test_"))
async def handle_test_start(callback: CallbackQuery, state: FSMContext):
    lesson_no = int(callback.data.split("_", 1)[1])

    # Check if test is already passed
    data = await state.get_data()
    completed_lessons = data.get("completed_lessons", [])
    if lesson_no in completed_lessons:
        await callback.answer("Ви вже успішно пройшли цей тест!", show_alert=True)
        return

    raw = get_tests_by_lesson(lesson_no)
    if not raw:
        return await callback.answer("Тест для цього уроку недоступний", show_alert=True)

    # normalize to list
    test_list = raw if isinstance(raw, list) else [raw]

    # init state - reset counters for retake
    await state.set_state(UserStates.taking_test)
    await state.update_data(
        test_lesson=lesson_no,
        test_list=test_list,
        test_idx=0,
        test_correct_answers=0  # Reset correct answers counter
    )

    # send first question
    await _send_test_question(callback, state)


@dp.callback_query(F.data.startswith("answer_"))
async def handle_test_answer(callback: CallbackQuery, state: FSMContext):
    # parse callback_data: answer_<lesson>_<q_idx>_<your_choice>
    _, lesson_s, qidx_s, choice_s = callback.data.split("_")
    lesson_no, qidx, choice = int(lesson_s), int(qidx_s), int(choice_s)

    data = await state.get_data()
    test_list = data["test_list"]
    q = test_list[qidx]

    # determine correct index
    if "correct_answer" in q:
        correct_idx = q["correct_answer"]
    else:
        # e.g. correct = "B"
        correct_idx = ord(q["correct"]) - 65

    # check answer and update score
    is_correct = choice == correct_idx
    if is_correct:
        feedback = "✅ Правильно!"
        correct_answers = data.get("test_correct_answers", 0) + 1
        await state.update_data(test_correct_answers=correct_answers)
    else:
        corr_letter = chr(65 + correct_idx)
        feedback = (
            f"❌ Неправильно.\n"
            f"Правильна відповідь: {corr_letter}) {q['options'][correct_idx]}"
        )

    # optionally add explanation
    if q.get("explanation"):
        feedback += f"\n\n💡 {q['explanation']}"

    # increment index and update state
    next_idx = qidx + 1
    await state.update_data(test_idx=next_idx)

    # Show feedback and continue
    await callback.message.edit_text(feedback)
    await callback.answer()

    # Wait a moment then send next question
    import asyncio
    await asyncio.sleep(2)
    await _send_test_question(callback, state)


# Handler for already passed test button
@dp.callback_query(F.data.startswith("test_passed_"))
async def handle_test_passed(callback: CallbackQuery):
    await callback.answer("Ви вже успішно пройшли цей тест!", show_alert=True)


# /lesson <number> handler
@dp.message(Command('lesson'))
async def cmd_lesson(message: types.Message, state: FSMContext):
    try:
        args = message.text.split()[1]
        if not args.isdigit():
            return await message.reply("Використай: /lesson <номер_уроку>")

        lesson_no = int(args)
        lesson = get_lesson_by_number(lesson_no)
        if not lesson:
            return await message.reply("Урок не знайдено.")

        await bot.copy_message(
            chat_id=message.chat.id,
            from_chat_id=lesson['chat_id'],
            message_id=lesson['message_id']
        )

        # Update current lesson and show buttons
        await state.update_data(current=lesson_no)
        lesson_buttons = await create_lesson_buttons(lesson_no, state)
        await message.answer("Оберіть дію:", reply_markup=lesson_buttons)

    except IndexError:
        await message.reply("Використай: /lesson <номер_уроку>")


# /test <number> handler - direct access to test
@dp.message(Command('test'))
async def cmd_test(message: types.Message, state: FSMContext):
    try:
        args = message.text.split()[1]
        if not args.isdigit():
            return await message.reply("Використай: /test <номер_уроку>")

        lesson_no = int(args)

        # Check if test is already passed
        data = await state.get_data()
        completed_lessons = data.get("completed_lessons", [])
        if lesson_no in completed_lessons:
            return await message.reply("Ви вже успішно пройшли цей тест!")

        tests = get_tests_by_lesson(lesson_no)
        if not tests:
            return await message.reply("Тест для цього уроку недоступний.")

        # normalize to list
        test_list = tests if isinstance(tests, list) else [tests]

        # Set test state - reset counters for fresh start
        await state.set_state(UserStates.taking_test)
        await state.update_data(
            test_lesson=lesson_no,
            test_list=test_list,
            test_idx=0,
            test_correct_answers=0  # Reset counter
        )

        # Send first question
        q = test_list[0]
        opts = q["options"]
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"{chr(65 + i)}) {o}",
                        callback_data=f"answer_{lesson_no}_0_{i}"
                    )
                ]
                for i, o in enumerate(opts)
            ]
        )

        await message.answer(
            f"📝 Тест до уроку {lesson_no}\n\n❓ Питання 1/{len(test_list)}\n\n{q['question']}",
            reply_markup=kb
        )

    except IndexError:
        await message.reply("Використай: /test <номер_уроку>")


# Add command to check progress
@dp.message(Command('progress'))
async def cmd_progress(message: types.Message, state: FSMContext):
    data = await state.get_data()
    completed_lessons = data.get("completed_lessons", [])
    current_lesson = data.get("current", 1)

    if not completed_lessons:
        await message.reply("Ви ще не завершили жодного уроку.")
    else:
        completed_str = ", ".join(map(str, sorted(completed_lessons)))
        await message.reply(
            f"📊 Ваш прогрес:\n"
            f"Поточний урок: {current_lesson}\n"
            f"Завершені уроки: {completed_str}\n"
            f"Всього завершено: {len(completed_lessons)} уроків"
        )


async def main():
    await dp.start_polling(bot)


if __name__ == '__main__':
    import asyncio

    asyncio.run(main())