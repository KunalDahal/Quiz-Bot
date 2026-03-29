from telegram.ext import Application, ChatMemberHandler, CommandHandler, PollAnswerHandler
from telegram import Update
from src.database.connection import TELEGRAM_BOT_TOKEN
from src.commands.start.start import setup_start_handlers
from src.commands.local.lead import setup_leaderboard_handlers
from src.commands.glob.globall import setup_global_handlers
from src.commands.gc.gc import setup_gc_handlers
from src.commands.profile.profile import setup_profile_handlers
from src.commands.osx.settings import setup_settings_handlers
from src.commands.osx.help import setup_help_handlers
from src.commands.pin.pin import setup_pin_handler
from src.bot_manager import handle_bot_added,handle_poll_answer,bot_manager
from src.commands.refresh.refresh import setup_refresh_handler
import logging
import asyncio

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def start(update, context):
    await update.message.reply_text("Quiz bot active")

def main():
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(bot_manager.initialize(application))
    
    application.add_handler(ChatMemberHandler(handle_bot_added, ChatMemberHandler.MY_CHAT_MEMBER))
    application.add_handler(PollAnswerHandler(handle_poll_answer))
    
    setup_leaderboard_handlers(application)
    setup_global_handlers(application)
    setup_gc_handlers(application)
    setup_profile_handlers(application)
    setup_settings_handlers(application)
    setup_start_handlers(application)
    setup_help_handlers(application)
    setup_pin_handler(application)
    
    setup_refresh_handler(application)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()