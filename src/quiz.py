import asyncio
import random
import logging
from datetime import datetime
from telegram import Bot
from src.database.connection import TELEGRAM_BOT_TOKEN, processes_collection, users_collection, quizzes_collection

logger = logging.getLogger(__name__)

class Quiz:
    poll_to_chat = {}
    
    def __init__(self, gc_id=None):
        self.gc_id = gc_id
        self.running = True
        self.bot = None
        self.current_poll = None
        self.current_quiz_id = None
        self._lock = asyncio.Lock()
        self._initialized = False
        self.pin_enabled = False
        self.pinned_message_id = None
        self.chat_info = None

    async def initialize_bot(self):
        if not self.gc_id:
            return False
        
        if not self._initialized:
            self.bot = Bot(token=TELEGRAM_BOT_TOKEN)
            try:
                await self.bot.get_me()
                self._initialized = True
            except Exception as e:
                logger.error(f"Failed to initialize bot: {e}")
                return False
        
        try:
            chat = await self.bot.get_chat(self.gc_id)
            self.chat_info = {
                'title': chat.title,
                'username': chat.username
            }
            return True
        except Exception as e:
            logger.error(f"Bot not in channel {self.gc_id} or error: {e}")
            return False

    async def check_admin_permissions(self):
        try:
            chat_member = await self.bot.get_chat_member(self.gc_id, self.bot.id)
            
            if chat_member.status not in ["administrator", "creator"]:
                logger.info(f"Bot is not admin in {self.gc_id}")
                return False
            
            if chat_member.status == "administrator":
                if not (hasattr(chat_member, 'can_delete_messages') and 
                       hasattr(chat_member, 'can_pin_messages')):
                    logger.info(f"Bot doesn't have required permissions in {self.gc_id}")
                    return False
            
            return True
        except Exception as e:
            logger.error(f"Failed to check admin permissions for {self.gc_id}: {e}")
            return False

    async def check_member_count(self):
        try:
            member_count = await self.bot.get_chat_member_count(self.gc_id)
            return member_count >= 50
        except Exception as e:
            return False

    async def fetch_random_quiz(self):
        try:
            total_quizzes = await quizzes_collection.count_documents({})
            
            if total_quizzes == 0:
                return None
            
            random_skip = random.randint(0, total_quizzes - 1)
            
            quiz = await quizzes_collection.find_one(
                {}, 
                skip=random_skip
            )
            
            if quiz:
                await quizzes_collection.delete_one({"_id": quiz["_id"]})
            
            return quiz
        except Exception as e:
            logger.error(f"Failed to fetch random quiz: {e}")
            return None

    async def mark_quiz_as_used(self, quiz_id):
        try:
            await quizzes_collection.delete_one({"_id": quiz_id})
            logger.info(f"Deleted quiz {quiz_id} from database")
        except Exception as e:
            logger.error(f"Failed to delete quiz {quiz_id}: {e}")

    async def load_pin_setting(self):
        try:
            process_data = await processes_collection.find_one({"_id": self.gc_id})
            if process_data and "pin" in process_data:
                self.pin_enabled = process_data["pin"]
        except Exception as e:
            logger.error(f"Failed to load pin setting for {self.gc_id}: {e}")
            self.pin_enabled = False

    async def update_process_info(self, message_id=None):
        try:
            update_data = {
                "chat_title": self.chat_info['title'] if self.chat_info else None,
                "chat_username": self.chat_info['username'] if self.chat_info else None,
            }
            if message_id:
                update_data["msg_id"] = message_id
            
            await processes_collection.update_one(
                {"_id": self.gc_id},
                {"$set": update_data},
                upsert=True
            )
        except Exception as e:
            logger.error(f"Failed to update process info for {self.gc_id}: {e}")

    async def post_quiz(self):
        if not await self.initialize_bot():
            return None
        
        if not await self.check_admin_permissions():
            logger.info(f"Bot doesn't have required permissions in {self.gc_id}")
            return None
        
        if not await self.check_member_count():
            logger.info(f"Channel {self.gc_id} doesn't have enough members")
            return None
        
        await self.load_pin_setting()
        await self.update_process_info()
        
        async with self._lock:
            quiz = await self.fetch_random_quiz()
            if not quiz:
                logger.warning("No quizzes available in database")
                return None
            
            try:
                original_options = quiz['options']
                original_correct = quiz['correct_answer']
                
                indices = list(range(len(original_options)))
                random.shuffle(indices)
                
                shuffled_options = [original_options[i] for i in indices]
                shuffled_correct = indices.index(original_correct)
                
                level_score = {
                    "Warrior": 2, "Knight": 4, "Elite": 6, "Master": 8,
                    "Grandmaster": 10, "Challenger": 12, "Legend": 14,
                    "Mythic": 16, "Immortal": 18, "Divine": 20
                }
                difficulty = quiz['difficulty']
                points = level_score.get(difficulty, 2)
                poll = await self.bot.send_poll(
                    chat_id=self.gc_id,
                    question=quiz['question'],
                    options=shuffled_options,
                    type="quiz",
                    correct_option_id=shuffled_correct,
                    is_anonymous=False,
                    explanation=f"Difficulty Points: {points}",
                    open_period=600
                )
                
                self.current_quiz_id = quiz['_id']
                self.current_poll = {
                    'poll_id': poll.poll.id,
                    'message_id': poll.message_id,
                    'correct': shuffled_correct,
                    'options': shuffled_options,
                    'difficulty': quiz['difficulty'],
                    'chat_id': self.gc_id,
                    'quiz_id': quiz['_id'],
                    'is_active': True,
                    'posted_at': datetime.now(),
                    'original_correct': original_correct,
                    'original_options': original_options
                }
                
                Quiz.poll_to_chat[poll.poll.id] = self.gc_id
                await self.update_process_info(poll.message_id)
                logger.info(f"Stored poll {poll.poll.id} for channel {self.gc_id}")
                
                if self.pin_enabled:
                    try:
                        await self.bot.pin_chat_message(
                            chat_id=self.gc_id,
                            message_id=poll.message_id,
                            disable_notification=True
                        )
                        self.pinned_message_id = poll.message_id
                        logger.info(f"Pinned message {poll.message_id} in channel {self.gc_id}")
                    except Exception as e:
                        logger.warning(f"Failed to pin message in {self.gc_id}: {e}")
                
                await self.mark_quiz_as_used(quiz['_id'])
                
                return self.current_poll
                
            except Exception as e:
                logger.error(f"Failed to post quiz in {self.gc_id}: {e}")
                return None

    async def delete_quiz_post(self, message_id):
        try:
            await self.bot.delete_message(self.gc_id, message_id)
        except Exception as e:
            logger.warning(f"Could not delete message {message_id} in {self.gc_id}: {e}")

    async def unpin_message(self, message_id):
        try:
            await self.bot.unpin_chat_message(
                chat_id=self.gc_id,
                message_id=message_id
            )
            self.pinned_message_id = None
        except Exception as e:
            logger.warning(f"Could not unpin message {message_id} in {self.gc_id}: {e}")

    async def create_or_update_user(self, userdetails):
        try:
            await users_collection.update_one(
                {"_id": userdetails.id},
                {
                    "$set": {
                        "first_name": userdetails.first_name,
                        "username": userdetails.username,
                        "updated_at": datetime.now()
                    },
                    "$setOnInsert": {
                        "_id": userdetails.id,
                        str(self.gc_id): 0,
                        "created_at": datetime.now()
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"Failed to create/update user {userdetails.id}: {e}")

    async def add_score_safe(self, user_id, score):
        async with self._lock:
            try:
                await users_collection.update_one(
                    {"_id": user_id},
                    {
                        "$inc": {str(self.gc_id): score},
                        "$set": {"last_score_update": datetime.now()}
                    }
                )
                logger.info(f"Added {score} points to user {user_id} in channel {self.gc_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to add score to user {user_id} in channel {self.gc_id}: {e}")
                return False

    async def process_correct_answer(self, userdetails, difficulty):
        level_score = {
            "Warrior": 2, "Knight": 4, "Elite": 6, "Master": 8,
            "Grandmaster": 10, "Challenger": 12, "Legend": 14,
            "Mythic": 16, "Immortal": 18, "Divine": 20
        }
        
        score = level_score.get(difficulty, 2)
        
        await self.create_or_update_user(userdetails)
        await self.add_score_safe(userdetails.id, score)

    async def start(self):
        if not await self.initialize_bot():
            self.running = False
            return
        
        await processes_collection.update_one(
            {"_id": self.gc_id},
            {"$set": {
                "running": True, 
                "started_at": datetime.now(),
                "chat_title": self.chat_info['title'] if self.chat_info else None,
                "chat_username": self.chat_info['username'] if self.chat_info else None
            }},
            upsert=True
        )
        
        await self.load_pin_setting()
        
        while self.running:
            try:
                poll_data = await self.post_quiz()
                if poll_data:
                    await asyncio.sleep(610)
                    
                    async with self._lock:
                        if self.pin_enabled and self.pinned_message_id:
                            await self.unpin_message(self.pinned_message_id)
                        
                        if self.current_poll and self.current_poll.get('message_id'):
                            await self.delete_quiz_post(self.current_poll['message_id'])
                            if self.current_poll.get('poll_id') in Quiz.poll_to_chat:
                                del Quiz.poll_to_chat[self.current_poll['poll_id']]
                            self.current_poll['is_active'] = False
                            self.pinned_message_id = None
                    
                    await asyncio.sleep(50 * 60 + random.uniform(10, 120))
                
            except Exception as e:
                logger.error(f"Error in quiz loop for {self.gc_id}: {e}")
                await asyncio.sleep(10)

    async def stop(self):
        self.running = False
        
        if self.current_poll and self.bot:
            try:
                if self.pin_enabled and self.pinned_message_id:
                    await self.unpin_message(self.pinned_message_id)
                
                await self.bot.stop_poll(self.gc_id, self.current_poll['message_id'])
                if self.current_poll.get('poll_id') in Quiz.poll_to_chat:
                    del Quiz.poll_to_chat[self.current_poll['poll_id']]
                await self.delete_quiz_post(self.current_poll['message_id'])
            except Exception as e:
                logger.warning(f"Error stopping poll in {self.gc_id}: {e}")
        
        await processes_collection.update_one(
            {"_id": self.gc_id},
            {"$set": {
                "running": False, 
                "stopped_at": datetime.now(),
                "chat_title": self.chat_info['title'] if self.chat_info else None,
                "chat_username": self.chat_info['username'] if self.chat_info else None
            }},
            upsert=True
        )

    @staticmethod
    async def create_process(gc_id):
        process = Quiz(gc_id)
        await asyncio.sleep(random.uniform(0, 30))
        asyncio.create_task(process.start())
        return process

    @staticmethod
    async def handle_bot_added(update, context, active_processes):
        if update.my_chat_member:
            new_status = update.my_chat_member.new_chat_member.status
            chat = update.effective_chat
            
            if new_status == "administrator":
                if chat.id not in active_processes:
                    logger.info(f"Bot added as admin to {chat.id}, starting quiz")
                    process = await Quiz.create_process(chat.id)
                    active_processes[chat.id] = process
            elif new_status in ["kicked", "left"]:
                if chat.id in active_processes:
                    logger.info(f"Bot removed from {chat.id}, stopping quiz")
                    await active_processes[chat.id].stop()
                    del active_processes[chat.id]

    @staticmethod
    async def handle_poll_answer(update, context, active_processes):
        poll_answer = update.poll_answer
        user = poll_answer.user
        option_ids = poll_answer.option_ids
        poll_id = poll_answer.poll_id
        
        if not option_ids:
            return
        
        chat_id = Quiz.poll_to_chat.get(poll_id)
        if not chat_id:
            logger.warning(f"Received poll answer for unknown poll ID: {poll_id}")
            return
        
        logger.info(f"Processing poll answer from user {user.id} for channel {chat_id}")
        
        process = active_processes.get(chat_id)
        if not process:
            logger.warning(f"No active process found for chat ID: {chat_id}")
            return
        
        async with process._lock:
            if (process.current_poll and 
                process.current_poll['poll_id'] == poll_id and
                process.current_poll.get('is_active', True)):
                
                if option_ids[0] == process.current_poll['correct']:
                    logger.info(f"User {user.id} answered correctly in channel {chat_id}")
                    asyncio.create_task(
                        process.process_correct_answer(user, process.current_poll['difficulty'])
                    )
                else:
                    logger.info(f"User {user.id} answered incorrectly in channel {chat_id}")
            else:
                logger.warning(f"Poll {poll_id} is not active in channel {chat_id}")