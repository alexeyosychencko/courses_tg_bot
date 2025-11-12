# import os
# import logging
# from aiogram import Bot, Dispatcher, F, types
# from aiogram.filters import Command
# from aiogram.fsm.state import State, StatesGroup
# from aiogram.fsm.storage.memory import MemoryStorage
# from aiogram.fsm.context import FSMContext
# from dotenv import load_dotenv
# from json_store_api import create_lesson, get_lesson_by_number, delete_lesson_by_number
#
# # Logger
# logging.basicConfig(level=logging.INFO)
#
# # Load environment variables
# load_dotenv()
# API_TOKEN = os.getenv('ADMIN_BOT_TOKEN')
# ADMIN_IDS = list(map(int, os.getenv('ADMIN_IDS', '').split(',')))
# CHANNEL_ID=os.getenv('CHANNEL_ID')
#
# # Initialize bot and dispatcher
# bot = Bot(token=API_TOKEN)
# storage = MemoryStorage()
# dp = Dispatcher(storage=storage)
#
# # FSM state for single-message lesson input
# class LessonStates(StatesGroup):
#     waiting_for_lesson = State()
#
# # /start handler
# @dp.message(Command('start'))
# async def cmd_start(message: types.Message):
#     if message.from_user.id not in ADMIN_IDS:
#         return
#     await message.answer(
#         "Привіт, Admin! Використай /add <номер> і надішли урок одним повідомленням з відео й текстом у caption."
#     )
#
# # /add <number> handler: переходить у режим очікування уроку
# @dp.message(Command('add'), F.from_user.id.in_(ADMIN_IDS))
# async def cmd_add(message: types.Message, state: FSMContext):
#     args = message.text.split()[1]
#     print(args)
#     if not args.isdigit():
#         return await message.reply("Використай: /add <номер_уроку>")
#     await state.update_data(lesson_number=int(args))
#     await state.set_state(LessonStates.waiting_for_lesson)
#     await message.reply(f"Очікую урок №{args}. Надішліть відео з caption (текст уроку).")
#
# # Handler for lesson message (video + caption)
# @dp.message(LessonStates.waiting_for_lesson)
# async def process_lesson(message: types.Message, state: FSMContext):
#     data = await state.get_data()
#     lesson_number = data['lesson_number']
#     if not message.caption:
#         return await message.reply("Будь ласка, додайте текст уроку в caption відео.")
#     forwarded = await bot.forward_message(
#         chat_id=CHANNEL_ID,  # e.g. a private channel both bots are in
#         from_chat_id=message.chat.id,  # the admin’s private‐chat ID
#         message_id=message.message_id  # the admin’s uploaded message
#     )
#     create_lesson(
#         number=lesson_number,
#         chat_id=forwarded.chat.id,
#         message_id=forwarded.message_id
#     )
#     await state.clear()
#     await message.reply(
#         f"Урок №{lesson_number} збережено в Google Sheets ✅"
#     )
#
# # Прегляд уроку для адміна
# @dp.message(Command('get'), F.from_user.id.in_(ADMIN_IDS))
# async def cmd_get(message: types.Message):
#     args = message.text.split()[1]
#     if not args.isdigit():
#         return await message.reply("Використай: /get <номер_уроку>")
#     lesson = get_lesson_by_number(int(args))
#     if not lesson:
#         return await message.reply("Урок не знайдено.")
#     await bot.copy_message(
#         chat_id=message.chat.id,
#         from_chat_id=lesson['chat_id'],
#         message_id=lesson['message_id']
#     )
#
# # /delete <number> handler: видалення уроку
# @dp.message(Command('delete'), F.from_user.id.in_(ADMIN_IDS))
# async def cmd_delete(message: types.Message):
#     args = message.text.split()[1]
#     if not args.isdigit():
#         return await message.reply("Використай: /delete <номер_уроку>")
#     success = delete_lesson_by_number(int(args))
#     if success:
#         await message.reply(f"Урок №{args} успішно видалений ✅")
#     else:
#         await message.reply(f"Урок №{args} не знайдено.")
#
# # Optional /list command
# @dp.message(Command('list'), F.from_user.id.in_(ADMIN_IDS))
# async def cmd_list(message: types.Message):
#     await message.reply("Список уроків дивись в Google Sheets.")
#
# if __name__ == '__main__':
#     dp.run_polling(bot)

import os
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

from json_store_api import (
    create_lesson,
    get_lesson_by_number,
    delete_lesson_by_number
)
from tests_api import (
    add_test,
    get_tests_by_lesson,
    delete_test as delete_test_api
)

# Logger
logging.basicConfig(level=logging.INFO)

# Load environment variables
load_dotenv()
API_TOKEN   = os.getenv('ADMIN_BOT_TOKEN')
ADMIN_IDS   = list(map(int, os.getenv('ADMIN_IDS', '').split(',')))
CHANNEL_ID  = int(os.getenv('CHANNEL_ID'))

# Initialize bot and dispatcher
bot     = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp      = Dispatcher(storage=storage)

# FSM states
class LessonStates(StatesGroup):
    waiting_for_lesson = State()

class TestStates(StatesGroup):
    waiting_for_test = State()

# /start handler
@dp.message(Command('start'))
async def cmd_start(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer(
        "Привіт, Admin!\n"
        "• /add <номер> — додати урок\n"
        "• /get <номер> — переглянути урок\n"
        "• /delete <номер> — видалити урок\n\n"
        "Тепер також є тест-меню:\n"
        "• /addtest <номер> — додати тест до уроку\n"
        "• /listtests <номер> — перелік тестів\n"
        "• /deletetest <номер> <id> — видалити тест"
    )

@dp.message(Command('commands'))
async def cmd_start(message: types.Message):
    await message.answer(
        "Привіт, Admin!\n"
        "• /add <номер> — додати урок\n"
        "• /get <номер> — переглянути урок\n"
        "• /delete <номер> — видалити урок\n\n"
        "Тепер також є тест-меню:\n"
        "• /addtest <номер> — додати тест до уроку\n"
        "• /listtests <номер> — перелік тестів\n"
        "• /deletetest <номер> <id> — видалити тест"
    )

# 1) Lesson management

@dp.message(Command('add'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_add(message: types.Message, state: FSMContext):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return await message.reply("Використай: /add <номер_уроку>")
    await state.update_data(lesson_number=int(parts[1]))
    await state.set_state(LessonStates.waiting_for_lesson)
    await message.reply(f"Очікую урок №{parts[1]}. Надішліть одним повідомленням (відео + caption).")

@dp.message(LessonStates.waiting_for_lesson, F.from_user.id.in_(ADMIN_IDS))
async def process_lesson(message: types.Message, state: FSMContext):
    data = await state.get_data()
    num  = data['lesson_number']
    if not message.video or not message.caption:
        return await message.reply("Будь ласка, відео + текст уроку в caption одного повідомлення.")
    # Forward into shared channel
    forwarded = await bot.forward_message(
        chat_id=CHANNEL_ID,
        from_chat_id=message.chat.id,
        message_id=message.message_id
    )
    # Save lesson record
    create_lesson(
        number=num,
        chat_id=forwarded.chat.id,
        message_id=forwarded.message_id
    )
    await state.clear()
    await message.reply(f"Урок №{num} збережено ✅")

@dp.message(Command('get'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_get(message: types.Message):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return await message.reply("Використай: /get <номер_уроку>")
    lesson = get_lesson_by_number(int(parts[1]))
    if not lesson:
        return await message.reply("Урок не знайдено.")
    await bot.copy_message(
        chat_id=message.chat.id,
        from_chat_id=lesson['chat_id'],
        message_id=lesson['message_id']
    )

@dp.message(Command('delete'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_delete(message: types.Message):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return await message.reply("Використай: /delete <номер_уроку>")
    if delete_lesson_by_number(int(parts[1])):
        await message.reply(f"Урок №{parts[1]} успішно видалений ✅")
    else:
        await message.reply(f"Урок №{parts[1]} не знайдено.")

# 2) Test management

@dp.message(Command('addtest'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_addtest(message: types.Message, state: FSMContext):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return await message.reply("Використай: /addtest <номер_уроку>")
    await state.update_data(test_lesson=int(parts[1]))
    await state.set_state(TestStates.waiting_for_test)
    await message.reply(
        "Очікую тест до уроку №{0} у форматі:\n"
        "`Питання | Варіант A | Варіант B | Варіант C | Варіант D | ПравильнаБуква`\n"
        "Наприклад:\n"
        "`Що таке фокус? | Увага | Концентрація | Енергія | Відпочинок | B`"
        .format(parts[1]),
        parse_mode="Markdown"
    )

@dp.message(TestStates.waiting_for_test, F.from_user.id.in_(ADMIN_IDS))
async def process_test(message: types.Message, state: FSMContext):
    data = await state.get_data()
    lesson_num = data['test_lesson']
    text = message.text or ""
    parts = [p.strip() for p in text.split("|")]
    if len(parts) != 6 or len(parts[5]) != 1:
        return await message.reply(
            "Невірний формат. Використай:\n"
            "Питання | A | B | C | D | ПравильнаБуква"
        )
    question = parts[0]
    options  = parts[1:5]
    correct  = parts[5].upper()
    success = add_test(lesson_num, question, options, correct)
    await state.clear()
    if success:
        await message.reply(f"Тест до уроку №{lesson_num} додано ✅")
    else:
        await message.reply("Не вдалося додати тест. Перевір права доступу до файлу.")

@dp.message(Command('listtests'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_listtests(message: types.Message):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        return await message.reply("Використай: /listtests <номер_уроку>")
    lesson_num = int(parts[1])
    tests = get_tests_by_lesson(lesson_num)
    if not tests:
        return await message.reply(f"Для уроку №{lesson_num} ще немає тестів.")
    lines = [f"{q['id']}. {q['question']} (Правильна: {q['correct']})" for q in tests]
    await message.reply("📋 Тести:\n" + "\n".join(lines))

@dp.message(Command('deletetest'), F.from_user.id.in_(ADMIN_IDS))
async def cmd_deletetest(message: types.Message):
    parts = message.text.split()
    if len(parts) < 3 or not (parts[1].isdigit() and parts[2].isdigit()):
        return await message.reply("Використай: /deletetest <номер_уроку> <id_питання>")
    lesson_num = int(parts[1])
    test_id    = int(parts[2])
    if delete_test_api(lesson_num, test_id):
        await message.reply(f"Тест #{test_id} з уроку №{lesson_num} видалено ✅")
    else:
        await message.reply("Не вдалося знайти чи видалити вказаний тест.")

# Start polling
if __name__ == '__main__':
    dp.run_polling(bot)
