import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

# ============================================================
#  ВАШ ТОКЕН
# ============================================================
TELEGRAM_TOKEN = "8987775970:AAHGDQOyb0YT-_uEakhzWsN_-kBKCEFht4g"


# ============================================================
#  ╔══════════════════════════════════════════════════════╗
#  ║              РЕДАКТИРУЙТЕ ТОЛЬКО ЭТОТ БЛОК             ║
#  ╚══════════════════════════════════════════════════════╝
#
#  Здесь хранятся все ваши квесты. Чтобы:
#
#  • ДОБАВИТЬ ТОЧКУ  — скопируйте блок { "lat": ... } целиком
#                      и вставьте ниже, поменяв данные
#  • ДОБАВИТЬ КВЕСТ  — скопируйте блок "Название": [ ... ]
#                      и вставьте новый
#  • ПОМЕНЯТЬ ТЕКСТ  — просто перепишите текст в кавычках
#
#  ПОЯСНЕНИЯ К ПОЛЯМ ТОЧКИ:
#    lat, lon  — координаты (широта, долгота) куда идти
#    where     — где примерно лежит листок с загадкой
#    navigate  — подсказка КАК ДОБРАТЬСЯ (для кнопки "Я заблудился")
#                можно оставить пустой ""
#    photos    — список фото-навигаторов (file_id), показываются
#                по кнопке "Я заблудился" вместе с текстом navigate.
#                  • НЕТ фото   →  "photos": []
#                  • ОДНО фото  →  "photos": ["AgACAg..."]
#                  • НЕСКОЛЬКО  →  "photos": ["AgACAg...", "AgACAg..."]
#                Как узнать file_id: отправьте боту фото командой,
#                описанной в инструкции (бот вернёт вам id).
#    riddle    — текст загадки
#    answers   — список правильных ответов (можно несколько!)
#    hint      — подсказка по загадке (для кнопки "Подсказка")
#
# ============================================================

QUESTS = {

    # ===== ЭКСПЕРИМЕНТАЛЬНЫЙ КВЕСТ (3 точки по комнатам) =====
    # Координаты пока заглушки (0.0) — впишите настоящие, когда
    # будете делать реальный квест. Чтобы узнать координаты:
    # откройте карту, нажмите на нужное место → скопируйте два числа.
    "Тестовый квест по дому": [

        # --- ТОЧКА 1: КУХНЯ ---
        {
            "lat": 0.0,
            "lon": 0.0,
            "where": "Вы на кухне. Загадка спрятана внутри, там где хранится посуда — загляните в шкафчик.",
            "navigate": "Кухня — первая комната налево от входа.",
            "photos": [],
            "riddle": "Стоит на месте, а люди в нём собираются всей семьёй, едят и смотрят кино. Куда идти дальше?",
            "answers": ["зал", "в зал", "гостиная", "в гостиную"],
            "hint": "Это самая большая комната, где стоит диван и телевизор.",
        },

        # --- ТОЧКА 2: ЗАЛ ---
        {
            "lat": 0.0,
            "lon": 0.0,
            "where": "Вы в зале. Загадка спрятана там, где можно сесть и устроиться поудобнее — проверьте под подушками дивана.",
            "navigate": "Зал — большая комната с диваном и телевизором.",
            "photos": [],
            "riddle": "Чтобы найти следующую загадку, поднимись туда, где спят — но не на этом этаже, а выше. Что это за место?",
            "answers": ["зал на втором этаже", "второй этаж", "наверху", "верхний зал", "зал наверху"],
            "hint": "Нужно подняться по лестнице на второй этаж.",
        },

        # --- ТОЧКА 3: ЗАЛ НА ВТОРОМ ЭТАЖЕ (ФИНАЛ) ---
        {
            "lat": 0.0,
            "lon": 0.0,
            "where": "Вы в зале на втором этаже — финальная точка! Последняя загадка спрятана у окна, на подоконнике за шторой.",
            "navigate": "Поднимитесь по лестнице на второй этаж, зал прямо.",
            "photos": [],
            "riddle": "Я открываюсь и закрываюсь, впускаю свет и воздух, но я не дверь. Что я?",
            "answers": ["окно", "окошко"],
            "hint": "Через меня ты смотришь на улицу.",
        },
    ],

}

# ============================================================
#  ╔══════════════════════════════════════════════════════╗
#  ║         НИЖЕ КОД БОТА — МЕНЯТЬ НЕ НУЖНО                ║
#  ╚══════════════════════════════════════════════════════╝
# ============================================================

logging.basicConfig(level=logging.INFO)

# Хранилище прогресса участников: {user_id: {"quest": название, "step": номер}}
progress = {}


def normalize(text: str) -> str:
    """Приводит ответ к единому виду: убирает пробелы по краям, нижний регистр, ё→е"""
    return text.strip().lower().replace("ё", "е")


def answer_matches(user_answer: str, correct_answers: list) -> bool:
    """Проверяет ответ с игнорированием регистра, пробелов и буквы ё"""
    user = normalize(user_answer)
    for correct in correct_answers:
        if user == normalize(correct):
            return True
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start — показывает список квестов"""
    keyboard = [
        [InlineKeyboardButton(name, callback_data=f"quest|{name}")]
        for name in QUESTS.keys()
    ]
    await update.message.reply_text(
        "👋 Добро пожаловать в исторический квест!\n\n"
        "Выберите квест, который хотите пройти:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ------------------------------------------------------------
#  СЛУЖЕБНАЯ КОМАНДА: узнать file_id фотографии
#  Отправьте боту команду /getid, затем пришлите фото —
#  бот ответит его file_id, который нужно вставить в "photos".
# ------------------------------------------------------------
async def getid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_photo_for_id"] = True
    await update.message.reply_text(
        "📷 Пришлите мне фото — я отвечу его file_id.\n"
        "Скопируйте этот код в поле \"photos\" нужной точки.\n\n"
        "Чтобы выйти из этого режима — нажмите /start."
    )


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Если включён режим /getid — возвращает file_id присланного фото"""
    if context.user_data.get("awaiting_photo_for_id"):
        # Берём самую большую версию фото (последнюю в списке)
        file_id = update.message.photo[-1].file_id
        await update.message.reply_text(
            f"✅ Вот file_id этого фото:\n\n`{file_id}`\n\n"
            "Скопируйте его (нажмите на текст) и вставьте в \"photos\".",
            parse_mode="Markdown"
        )


async def send_point(chat_id, user_id, context):
    """Отправляет координаты текущей точки с двумя кнопками"""
    data = progress[user_id]
    quest = QUESTS[data["quest"]]
    step = data["step"]
    point = quest[step]

    # Отправляем геолокацию
    await context.bot.send_location(
        chat_id=chat_id,
        latitude=point["lat"],
        longitude=point["lon"]
    )

    keyboard = [
        [InlineKeyboardButton("📍 Я на месте", callback_data="arrived")],
        [InlineKeyboardButton("😕 Я заблудился", callback_data="lost")],
    ]
    await context.bot.send_message(
        chat_id=chat_id,
        text=f"🧭 Точка {step + 1} из {len(quest)}\n\n"
             f"Отправляйтесь по координатам выше. Когда будете на месте — нажмите кнопку.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    # Выбор квеста
    if data.startswith("quest|"):
        quest_name = data.split("|", 1)[1]
        progress[user_id] = {"quest": quest_name, "step": 0}
        await query.edit_message_text(f"🚩 Квест «{quest_name}» начат!\nУдачи!")
        await send_point(query.message.chat_id, user_id, context)
        return

    # Проверка что участник в квесте
    if user_id not in progress:
        await query.edit_message_text("Сначала выберите квест: /start")
        return

    point = QUESTS[progress[user_id]["quest"]][progress[user_id]["step"]]

    # Нажал "Я на месте"
    if data == "arrived":
        keyboard = [[InlineKeyboardButton("📜 Нашёл загадку", callback_data="found")]]
        await query.edit_message_text(
            f"🔍 {point['where']}\n\n"
            f"Найдите листок и нажмите кнопку.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    # Нажал "Я заблудился"
    elif data == "lost":
        chat_id = query.message.chat_id

        # Повторно отправляем координаты
        await context.bot.send_location(
            chat_id=chat_id,
            latitude=point["lat"],
            longitude=point["lon"]
        )

        # Отправляем фото-навигаторы (если есть)
        photos = point.get("photos", [])
        if len(photos) == 1:
            await context.bot.send_photo(chat_id=chat_id, photo=photos[0])
        elif len(photos) > 1:
            media = [InputMediaPhoto(p) for p in photos]
            await context.bot.send_media_group(chat_id=chat_id, media=media)

        # Текстовая подсказка как добраться
        nav_text = point.get("navigate", "").strip()
        if nav_text:
            message_text = f"🗺 Как добраться:\n\n{nav_text}"
        else:
            message_text = "🗺 Вот координаты ещё раз. Сверьтесь с картой — точка совсем рядом!"

        keyboard = [
            [InlineKeyboardButton("📍 Я на месте", callback_data="arrived")],
            [InlineKeyboardButton("😕 Я заблудился", callback_data="lost")],
        ]
        await context.bot.send_message(
            chat_id=chat_id,
            text=message_text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    # Нашёл загадку
    elif data == "found":
        keyboard = [[InlineKeyboardButton("💡 Подсказка", callback_data="hint")]]
        await query.edit_message_text(
            f"📜 Загадка:\n\n{point['riddle']}\n\n"
            f"✍️ Напишите ответ в чат.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        context.user_data["awaiting_answer"] = True

    # Запросил подсказку
    elif data == "hint":
        await query.message.reply_text(f"💡 Подсказка: {point['hint']}")


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстового ответа на загадку"""
    user_id = update.effective_user.id

    if user_id not in progress:
        await update.message.reply_text("Чтобы начать квест, нажмите /start")
        return

    if not context.user_data.get("awaiting_answer"):
        return

    point = QUESTS[progress[user_id]["quest"]][progress[user_id]["step"]]

    if answer_matches(update.message.text, point["answers"]):
        context.user_data["awaiting_answer"] = False
        progress[user_id]["step"] += 1
        quest = QUESTS[progress[user_id]["quest"]]

        # Квест пройден?
        if progress[user_id]["step"] >= len(quest):
            await update.message.reply_text(
                "🎉 Поздравляем! Вы прошли весь квест!\n\n"
                "Чтобы пройти другой квест — нажмите /start"
            )
            del progress[user_id]
        else:
            await update.message.reply_text("✅ Верно! Вот следующая точка:")
            await send_point(update.effective_chat.id, user_id, context)
    else:
        await update.message.reply_text("❌ Неверно. Попробуйте ещё раз или нажмите «Подсказка».")


def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("getid", getid))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("✅ Квест-бот запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
