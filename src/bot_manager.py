from telegram.constants import ChatType
from src.quiz import Quiz
from src.database.connection import processes_collection
import asyncio
import logging

logger = logging.getLogger(__name__)

class BotManager:
    def __init__(self):
        self.active_processes = {}
        self._initializing = False

    async def get_all_chats(self, application):
        chats = []
        try:
            bot = await application.bot.get_me()
            logger.info(f"Bot username: {bot.username}")
            
            try:
                updates = await application.bot.get_updates(timeout=1, limit=100)
                for update in updates:
                    if update.message and update.message.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                        chats.append(update.message.chat.id)
                    elif update.my_chat_member and update.my_chat_member.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                        chats.append(update.my_chat_member.chat.id)
            except:
                pass
        except Exception as e:
            logger.error(f"get_all_chats error: {e}")
        return list(set(chats))

    async def check_channel_conditions(self, bot, chat_id):
        try:
            await bot.get_chat(chat_id)
            
            try:
                chat_member = await bot.get_chat_member(chat_id, bot.id)
                if chat_member.status not in ["administrator", "creator"]:
                    return False
            except:
                return False
            
            try:
                member_count = await bot.get_chat_member_count(chat_id)
                if member_count < 50:
                    return False
            except:
                return False
            
            return True
        except:
            return False

    async def start_quiz_for_channel(self, chat_id):
        if chat_id in self.active_processes:
            return
        
        try:
            process = Quiz(chat_id)
            self.active_processes[chat_id] = process
            asyncio.create_task(process.start())
            logger.info(f"Started quiz for channel {chat_id}")
        except Exception as e:
            logger.error(f"Failed to start quiz for {chat_id}: {e}")

    async def check_and_start_quizzes(self, application):
        if self._initializing:
            return
        
        self._initializing = True
        
        try:
            bot = await application.bot.get_me()
            all_chats = await self.get_all_chats(application)
            logger.info(f"Found {len(all_chats)} potential channels")
            
            for chat_id in all_chats:
                if chat_id in self.active_processes:
                    continue
                
                conditions_met = await self.check_channel_conditions(application.bot, chat_id)
                if conditions_met:
                    await self.start_quiz_for_channel(chat_id)
                else:
                    logger.info(f"Channel {chat_id} doesn't meet conditions")
            
            running_chats = list(self.active_processes.keys())
            logger.info(f"Active quizzes in {len(running_chats)} channels: {running_chats}")
            
        except Exception as e:
            logger.error(f"check_and_start_quizzes error: {e}")
        finally:
            self._initializing = False

    async def initialize(self, application):
        try:
            cursor = processes_collection.find({"running": True})
            async for process_doc in cursor:
                chat_id = process_doc["_id"]
                try:
                    process = Quiz(chat_id)
                    self.active_processes[chat_id] = process
                    asyncio.create_task(process.start())
                    logger.info(f"Restored quiz for channel {chat_id}")
                except:
                    continue
            
            await self.check_and_start_quizzes(application)
        except Exception as e:
            logger.error(f"initialize error: {e}")

bot_manager = BotManager()

async def handle_bot_added(update, context):
    if update.my_chat_member:
        chat = update.my_chat_member.chat
        new_status = update.my_chat_member.new_chat_member.status
        
        if chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
            if new_status == "administrator":
                try:
                    await bot_manager.start_quiz_for_channel(chat.id)
                except Exception as e:
                    logger.error(f"handle_bot_added error for {chat.id}: {e}")
            elif new_status in ["kicked", "left"]:
                if chat.id in bot_manager.active_processes:
                    try:
                        await bot_manager.active_processes[chat.id].stop()
                        del bot_manager.active_processes[chat.id]
                        logger.info(f"Stopped quiz for channel {chat.id}")
                    except Exception as e:
                        logger.error(f"handle_bot_removed error for {chat.id}: {e}")

async def handle_poll_answer(update, context):
    await Quiz.handle_poll_answer(update, context, bot_manager.active_processes)