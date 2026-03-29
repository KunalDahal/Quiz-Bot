from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import ContextTypes, CommandHandler
import logging
from src.database.img import get_random_image
from src.database.connection import users_collection
from datetime import datetime
from src.database.check import check

logger = logging.getLogger(__name__)

START_BOT_TEXT = """
══════════════════════════
<b>✦ Welcome, <code>{public_name}</code>, to Anime Quiz Bot ✦</b>
══════════════════════════
"""

ABOUT_BOT_TEXT = '''
<blockquote><b>Anime Quiz Bot</b></blockquote>

<b>Setup</b>
1. Add <code>@oakquizbot</code> to your group  
2. Group must have <b>50+ members</b>  
3. Promote bot as <b>Admin</b> (Delete & Pin only)  
4. Use <code>/pin</code> to pin quizzes (admins only)  
5. Quizzes post every <b>1 hour</b>

<i>If quizzes don’t start, use <code>/refresh</code> once.
Still not working? Remove & re-add the bot.</i>

<blockquote><b>About</b></blockquote>
<b>@oakquizbot</b> is an automated anime quiz bot inspired by
<b>Professor Samuel Oak</b>.  
It runs timed quizzes, tracks scores, and ranks players globally.

<b>Features</b>
• 10-minute quizzes  
• New quiz every hour  
• Group & Global rankings  
• 4+ anime quiz sets  
• Real-time score updates  
• Yearly leaderboard reset  
• Trivia mode coming soon

━━━━━━━━━━━━
<b>Credits:</b> @AniBotStudio
'''



COMMANDS_TEXT = '''
<blockquote><b>Commands List</b></blockquote>
────────────────────────
<code>/local</code>   – View your score in the current group chat  
<code>/global</code>  – View global ranking across all groups  
<code>/profile</code> – View your quiz profile with stats  
<code>/gc</code>      – View the top-ranked group chat  
<code>/start</code>   – Show this welcome message
<code>/pin</code> – Toggle pinning of quiz polls sent by the bot in your group chat.
────────────────────────
<blockquote><b>⚠️ Note:</b> To use all these commands, you need to be subscribed to <code>@AniBotStudio</code></blockquote>
────────────────────────
'''

async def create_or_update_user(user_id, first_name, username):
    try:
        await users_collection.update_one(
            {"_id": user_id},
            {
                "$set": {
                    "first_name": first_name,
                    "username": username,
                },
                "$setOnInsert": {
                    "created_at": datetime.now(),
                }
            },
            upsert=True
        )
    except Exception as e:
        logger.error(f"Failed to create/update user {user_id}: {e}")

@check
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user = update.effective_user
        user_id = user.id
        
        await create_or_update_user(
            user_id, 
            user.first_name, 
            user.username
        )
        
        public_name = user.first_name or user.username or "User"
        
        keyboard = [
            [
                InlineKeyboardButton("About Bot", callback_data="about_bot"),
                InlineKeyboardButton("Commands", callback_data="commands")
            ],
            [
                InlineKeyboardButton(
                "Add to Group",
                url="https://t.me/oakquizbot?startgroup=true",
            ),
                InlineKeyboardButton("AniBot Studio", url="https://t.me/AniBotStudio")
            ],
            [
                InlineKeyboardButton("Close", callback_data="close")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            with open("src/templates/start.jpg", "rb") as photo:
                await update.message.reply_photo(
                    photo=photo,
                    caption=START_BOT_TEXT.format(public_name=public_name),
                    reply_markup=reply_markup,
                    parse_mode='HTML'
                )
        except Exception as e:
            logger.warning(f"Couldn't send image, sending text only: {e}")
            await update.message.reply_text(
                START_BOT_TEXT.format(public_name=public_name),
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
            
    except Exception as e:
        logger.error(f"Error in start_command: {e}")
        await update.message.reply_text(
            "An error occurred. Please try again later.",
            parse_mode='HTML'
        )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    has_caption = query.message.caption is not None
    
    if data == "about_bot":
        keyboard = [
            [
                InlineKeyboardButton("Back", callback_data="back_to_start"),
                InlineKeyboardButton("Close", callback_data="close")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if has_caption:
            await query.edit_message_caption(
                caption=ABOUT_BOT_TEXT,
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
        else:
            await query.edit_message_text(
                text=ABOUT_BOT_TEXT,
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
    
    elif data == "commands":
        keyboard = [
            [
                InlineKeyboardButton("Back", callback_data="back_to_start"),
                InlineKeyboardButton("Close", callback_data="close")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if has_caption:
            await query.edit_message_caption(
                caption=COMMANDS_TEXT,
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
        else:
            await query.edit_message_text(
                text=COMMANDS_TEXT,
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
    
    elif data == "back_to_start":
        user = query.from_user
        public_name = user.first_name or user.username or "User"
        
        keyboard = [
            [
                InlineKeyboardButton("About Bot", callback_data="about_bot"),
                InlineKeyboardButton("Commands", callback_data="commands")
            ],
            [
                InlineKeyboardButton(
                "Add to Group",
                url="https://t.me/oakquizbot?startgroup=true",
            ),
                InlineKeyboardButton("AniBot Studio", url="https://t.me/AniBotStudio")
            ],
            [
                InlineKeyboardButton("Close", callback_data="close")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        try:
            start_image_path = "src/templates/start.jpg"
            if has_caption:
                await query.message.delete()
                await query.message.reply_photo(
                    photo=start_image_path,
                    caption=START_BOT_TEXT.format(public_name=public_name),
                    reply_markup=reply_markup,
                    parse_mode="HTML"
                )
        except Exception as e:
            logger.warning(f"Couldn't send image, sending text only: {e}")
            await query.edit_message_text(
                text=START_BOT_TEXT.format(public_name=public_name),
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
    
    elif data == "close":
        await query.delete_message()

def setup_start_handlers(application):
    application.add_handler(CommandHandler("start", start_command))
    from telegram.ext import CallbackQueryHandler
    application.add_handler(CallbackQueryHandler(button_callback))