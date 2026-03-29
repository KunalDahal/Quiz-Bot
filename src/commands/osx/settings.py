from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters
from src.database.connection import users_collection, quizzes_collection, processes_collection
import json
import logging
import os
from bson import ObjectId
from dotenv import load_dotenv
from pathlib import Path
import asyncio
from telegram import Bot

load_dotenv()
logger = logging.getLogger(__name__)

SHARED_FOLDER = Path("/app/oakbot/collections/")
SHARED_FOLDER.mkdir(parents=True, exist_ok=True)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

def is_owner(user_id):
    owner_ids = os.getenv("OWNER_IDS", "")
    return user_id in [int(id.strip()) for id in owner_ids.split(",") if id.strip().isdigit()]

async def fetch_chat_info(gc_id, bot):
    try:
        chat = await bot.get_chat(gc_id)
        return {
            'title': chat.title,
            'username': chat.username
        }
    except Exception as e:
        logger.error(f"Failed to fetch chat info for {gc_id}: {e}")
        return {'title': None, 'username': None}

async def clear_all_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    try:
        users_count = await users_collection.count_documents({})
        quizzes_count = await quizzes_collection.count_documents({})
        processes_count = await processes_collection.count_documents({})
        
        await users_collection.delete_many({})
        await quizzes_collection.delete_many({})
        await processes_collection.delete_many({})
        
        await update.message.reply_text(
            f"Cleared all collections:\n"
            f"• {users_count} users\n"
            f"• {quizzes_count} quizzes\n"
            f"• {processes_count} processes\n"
            f"Collections recreated empty."
        )
        
    except Exception as e:
        logger.error(f"Clear all error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def upload_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    if not (update.message.reply_to_message and update.message.reply_to_message.document):
        await update.message.reply_text("Reply to JSON file")
        return
    
    doc = update.message.reply_to_message.document
    if not doc.file_name.endswith('.json'):
        await update.message.reply_text("Need .json file")
        return
    
    try:
        file = await doc.get_file()
        file_bytes = await file.download_as_bytearray()
        quizzes = json.loads(file_bytes.decode('utf-8'))
        
        if not isinstance(quizzes, list):
            await update.message.reply_text("JSON must be array")
            return
        
        added = failed = 0
        for quiz in quizzes:
            try:
                required = ['question', 'difficulty', 'options', 'correct_answer']
                if not all(key in quiz for key in required):
                    failed += 1
                    continue
                
                if not isinstance(quiz['options'], list) or len(quiz['options']) < 2:
                    failed += 1
                    continue
                
                if not isinstance(quiz['correct_answer'], int):
                    failed += 1
                    continue
                
                if quiz['correct_answer'] < 0 or quiz['correct_answer'] >= len(quiz['options']):
                    failed += 1
                    continue
                
                await quizzes_collection.insert_one({
                    'question': quiz['question'],
                    'difficulty': quiz['difficulty'],
                    'options': quiz['options'],
                    'correct_answer': quiz['correct_answer']
                })
                added += 1
            except:
                failed += 1
        
        await update.message.reply_text(f"Upload: Added {added}, Failed {failed}")
        
    except json.JSONDecodeError:
        await update.message.reply_text("Invalid JSON")
    except Exception as e:
        logger.error(f"Upload error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def add_users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    if not (update.message.reply_to_message and update.message.reply_to_message.document):
        await update.message.reply_text("Reply to JSON file")
        return
    
    doc = update.message.reply_to_message.document
    if not doc.file_name.endswith('.json'):
        await update.message.reply_text("Need .json file")
        return
    
    try:
        file = await doc.get_file()
        file_bytes = await file.download_as_bytearray()
        users = json.loads(file_bytes.decode('utf-8'))
        
        if not isinstance(users, list):
            await update.message.reply_text("JSON must be array")
            return
        
        added = skipped = failed = 0
        for user in users:
            try:
                user_id_val = user.get('_id')
                if isinstance(user_id_val, str) and user_id_val.isdigit():
                    user['_id'] = int(user_id_val)
                elif user_id_val is None:
                    failed += 1
                    continue
                
                if await users_collection.find_one({"_id": user['_id']}):
                    skipped += 1
                else:
                    await users_collection.insert_one(user)
                    added += 1
            except:
                failed += 1
        
        await update.message.reply_text(f"Users: Added {added}, Skipped {skipped}, Failed {failed}")
        
    except json.JSONDecodeError:
        await update.message.reply_text("Invalid JSON")
    except Exception as e:
        logger.error(f"Add users error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def save_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    try:
        users = [user async for user in users_collection.find({})]
        quizzes = [quiz async for quiz in quizzes_collection.find({})]
        processes = [process async for process in processes_collection.find({})]
        
        with open(SHARED_FOLDER / "users.json", 'w', encoding='utf-8') as f:
            json.dump(users, f, default=str)
        with open(SHARED_FOLDER / "quizzes.json", 'w', encoding='utf-8') as f:
            json.dump(quizzes, f, default=str)
        with open(SHARED_FOLDER / "processes.json", 'w', encoding='utf-8') as f:
            json.dump(processes, f, default=str)
        
        await update.message.reply_text(f"Saved: {len(users)} users, {len(quizzes)} quizzes, {len(processes)} processes")
        
    except Exception as e:
        logger.error(f"Save error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def load_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    try:
        users_file = SHARED_FOLDER / "users.json"
        quizzes_file = SHARED_FOLDER / "quizzes.json"
        processes_file = SHARED_FOLDER / "processes.json"
        
        if not users_file.exists() and not quizzes_file.exists() and not processes_file.exists():
            await update.message.reply_text("No files found")
            return
        
        added_users = skipped_users = added_quizzes = skipped_quizzes = added_processes = skipped_processes = 0
        
        if users_file.exists():
            with open(users_file, 'r', encoding='utf-8') as f:
                users = json.load(f)
            
            for user in users:
                try:
                    if await users_collection.find_one({"_id": user["_id"]}):
                        skipped_users += 1
                    else:
                        await users_collection.insert_one(user)
                        added_users += 1
                except:
                    pass
        
        if quizzes_file.exists():
            with open(quizzes_file, 'r', encoding='utf-8') as f:
                quizzes = json.load(f)
            
            for quiz in quizzes:
                try:
                    quiz_id = quiz.get("_id")
                    existing = await quizzes_collection.find_one({"_id": ObjectId(quiz_id) if isinstance(quiz_id, str) and ObjectId.is_valid(quiz_id) else quiz_id})
                    
                    if existing:
                        skipped_quizzes += 1
                    else:
                        if "_id" in quiz and isinstance(quiz["_id"], str) and ObjectId.is_valid(quiz["_id"]):
                            quiz["_id"] = ObjectId(quiz["_id"])
                        await quizzes_collection.insert_one(quiz)
                        added_quizzes += 1
                except:
                    pass
        
        if processes_file.exists():
            with open(processes_file, 'r', encoding='utf-8') as f:
                processes = json.load(f)
            
            bot = Bot(token=TELEGRAM_BOT_TOKEN)
            
            for process in processes:
                try:
                    process_id = process.get("_id")
                    existing = await processes_collection.find_one({"_id": ObjectId(process_id) if isinstance(process_id, str) and ObjectId.is_valid(process_id) else process_id})
                    
                    if existing:
                        skipped_processes += 1
                    else:
                        if "_id" in process and isinstance(process["_id"], str) and ObjectId.is_valid(process["_id"]):
                            process["_id"] = ObjectId(process["_id"])
                        
                        required_fields = ["chat_title", "chat_username", "pin"]
                        needs_update = False
                        
                        for field in required_fields:
                            if field not in process:
                                process[field] = None
                                needs_update = True
                        
                        if process["chat_title"] is None or process["chat_username"] is None or needs_update:
                            chat_info = await fetch_chat_info(process["_id"], bot)
                            process["chat_title"] = chat_info['title']
                            process["chat_username"] = chat_info['username']
                        
                        if "pin" not in process or process["pin"] is None:
                            process["pin"] = False
                        
                        await processes_collection.insert_one(process)
                        added_processes += 1
                except Exception as e:
                    logger.error(f"Error loading process {process_id}: {e}")
                    pass
        
        await update.message.reply_text(
            f"Loaded - Users: +{added_users}, skip:{skipped_users} | "
            f"Quizzes: +{added_quizzes}, skip:{skipped_quizzes} | "
            f"Processes: +{added_processes}, skip:{skipped_processes}"
        )
        
    except Exception as e:
        logger.error(f"Load error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    try:
        result = await quizzes_collection.delete_many({})
        await update.message.reply_text(f"Cleared {result.deleted_count} quizzes")
    except Exception as e:
        logger.error(f"Clear error: {e}")
        await update.message.reply_text(f"Error: {e}")

async def handle_users_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    if update.message.caption and update.message.caption.startswith('/'):
        return
    await update.message.reply_text("Reply with /add to import users")

def setup_settings_handlers(application):
    application.add_handler(CommandHandler("clear_all", clear_all_command))
    application.add_handler(CommandHandler("upload", upload_command))
    application.add_handler(CommandHandler("add", add_users_command))
    application.add_handler(CommandHandler("save", save_command))
    application.add_handler(CommandHandler("load", load_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(MessageHandler(filters.Document.ALL & ~filters.COMMAND, handle_users_file))