from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from src.database.connection import users_collection
from src.database.check import check
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

async def format_number(number):
    return f"{number:,}"

async def get_gc_name(context, gc_id):
    try:
        chat = await context.bot.get_chat(int(gc_id))
        return chat.title if chat.title else f"GC {gc_id}"
    except:
        return f"GC {gc_id}"

async def get_user_gc_positions(user_id, gc_ids):
    positions = {}
    for gc_id in gc_ids:
        pipeline = [
            {'$match': {str(gc_id): {'$exists': True}}},
            {'$sort': {str(gc_id): -1, '_id': 1}}
        ]
        all_users = await users_collection.aggregate(pipeline).to_list(length=None)
        
        for position, user in enumerate(all_users, 1):
            if user['_id'] == user_id:
                positions[gc_id] = position
                break
    return positions

async def get_global_rank(user_id):
    all_users = await users_collection.find({}).to_list(length=None)
    
    user_scores = []
    for user in all_users:
        max_score = 0
        for key, value in user.items():
            if key not in ['_id', 'first_name', 'username', 'created_at', 'updated_at', 'last_score_update']:
                if isinstance(value, (int, float)) and value > max_score:
                    max_score = value
        
        user_scores.append({
            'user_id': user['_id'],
            'max_score': max_score
        })
    
    user_scores.sort(key=lambda x: (-x['max_score'], x['user_id']))
    
    for rank, score_data in enumerate(user_scores, 1):
        if score_data['user_id'] == user_id:
            return rank, score_data['max_score']
    
    return None, 0

@check
async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    try:
        user_data = await users_collection.find_one({"_id": user.id})
        
        if not user_data:
            await update.message.reply_text("No profile data found.")
            return
        
        message = f"<b>══════ USER PROFILE ══════</b>\n\n"
        message += f"<blockquote><b>👤 User Information:</b></blockquote>\n"
        message += f"            <i>• First Name: {user.first_name}</i>\n"
        message += f"            <i>• Username: @{user.username if user.username else 'N/A'}</i>\n"
        message += f"            <i>• User ID: <code>{user.id}</code></i>\n\n"
        
        gc_data = []
        for key, value in user_data.items():
            if key not in ['_id', 'first_name', 'username', 'created_at', 'updated_at', 'last_score_update']:
                if isinstance(value, (int, float)):
                    gc_data.append((key, value))
        
        if gc_data:
            message += f"<blockquote><b> Group Participation:</b></blockquote>\n"
            
            gc_ids = [gc[0] for gc in gc_data]
            gc_positions = await get_user_gc_positions(user.id, gc_ids)
            
            for gc_id, points in gc_data:
                gc_name = await get_gc_name(context, gc_id)
                rank = gc_positions.get(gc_id, "N/A")
                message += f"¤ {gc_name} <i>• GC ID: <code>{gc_id}</code> • Points: <code>{await format_number(int(points))}</code> • Rank: #{rank} </i>\n\n"
        else:
            message += f"<blockquote><b> Group Participation:</b></blockquote>\n"
            message += f"<b>• Not participating in any groups</b>\n\n"
        
        global_rank, global_max_points = await get_global_rank(user.id)
        
        message += f"<blockquote><b>Global Statistics:</b></blockquote>\n"
        message += f"<b>• Global Rank: #{global_rank if global_rank else 'N/A'}</b>\n"
        message += f"<b>• Highest Score: {await format_number(int(global_max_points))}</b>\n\n"
        
        message += f"<b>═════════════════════</b>\n"
        message += f"<b>Rank • Compete • Rise</b>\n"
        message += f"<b>Follow @AniBotStudio</b>\n"
        message += f"<b>═════════════════════</b>\n"
        
        keyboard = [[InlineKeyboardButton("Close", callback_data="profile_close")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        photo = Path("src/templates/profile.jpg")
        await update.message.reply_photo(
            photo=photo.open("rb"),
            caption=message,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
        
    except Exception as e:
        logger.error(f"Profile error: {e}")
        await update.message.reply_text("Error loading profile.")

async def profile_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "profile_close":
        await query.message.delete()
        if query.message.reply_to_message:
            try:
                await query.message.reply_to_message.delete()
            except:
                pass

def setup_profile_handlers(application):
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(CallbackQueryHandler(profile_callback, pattern="^profile_"))