# refresh.py
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from src.bot_manager import bot_manager
import logging
import asyncio

logger = logging.getLogger(__name__)

class RefreshManager:
    def __init__(self):
        self.cooldown = {}
        self.locks = {}
    
    async def is_cooldown(self, chat_id):
        if chat_id in self.cooldown:
            remaining = self.cooldown[chat_id] - asyncio.get_event_loop().time()
            if remaining > 0:
                return True, remaining
        return False, 0
    
    async def set_cooldown(self, chat_id, seconds=60):
        self.cooldown[chat_id] = asyncio.get_event_loop().time() + seconds
        asyncio.create_task(self.clear_cooldown(chat_id, seconds))
    
    async def clear_cooldown(self, chat_id, seconds):
        await asyncio.sleep(seconds)
        if chat_id in self.cooldown:
            del self.cooldown[chat_id]

refresh_manager = RefreshManager()

async def refresh_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_chat or update.effective_chat.type not in ['group', 'supergroup']:
        await update.message.reply_text("Group only")
        return
    
    chat_id = update.effective_chat.id
    
    cooldown, remaining = await refresh_manager.is_cooldown(chat_id)
    if cooldown:
        await update.message.reply_text(f"Wait {int(remaining)}s")
        return
    
    try:
        chat_member = await context.bot.get_chat_member(chat_id, update.effective_user.id)
        if chat_member.status not in ["administrator", "creator"]:
            await update.message.reply_text("Admins only")
            return
        
        if chat_id in bot_manager.active_processes:
            process = bot_manager.active_processes[chat_id]
            if process.running:
                await update.message.reply_text("Already running")
                await refresh_manager.set_cooldown(chat_id, 60)
                return
        
        bot_chat_member = await context.bot.get_chat_member(chat_id, context.bot.id)
        if bot_chat_member.status not in ["administrator", "creator"]:
            await update.message.reply_text("Bot needs admin")
            await refresh_manager.set_cooldown(chat_id, 60)
            return
        
        member_count = await context.bot.get_chat_member_count(chat_id)
        if member_count < 50:
            await update.message.reply_text("50+ members required")
            await refresh_manager.set_cooldown(chat_id, 60)
            return
        
        await bot_manager.start_quiz_for_channel(chat_id)
        await update.message.reply_text("Quiz started")
        await refresh_manager.set_cooldown(chat_id, 300)
        
    except Exception as e:
        logger.error(f"Refresh error in {chat_id}: {e}")
        await update.message.reply_text("Error")
        await refresh_manager.set_cooldown(chat_id, 60)

def setup_refresh_handler(application):
    application.add_handler(CommandHandler("refresh", refresh_command))