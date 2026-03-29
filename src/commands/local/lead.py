from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from src.database.user import get_top_local_players, get_gc_stats, position_symbols, get_user_position, get_group_top_player
import logging
from src.database.check import check
from pathlib import Path
from src.database.img import PICS

logger = logging.getLogger(__name__)

async def format_number(number):
    return f"{number:,}"

@check
async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.chat.type not in ['group', 'supergroup']:
        await update.message.reply_text("Use in groups only")
        return
    
    gc_id = update.message.chat.id
    user_id = update.message.from_user.id
    
    try:
        top_players = await get_top_local_players(gc_id, 5)
        
        if not top_players:
            await update.message.reply_text("No scores yet")
            return
        
        gc_stats = await get_gc_stats(gc_id)
        
        message = f"<b>══════ TOP V MEMBERS ══════</b>\n"
        message += f"<b>Members : {await format_number(gc_stats['total_participants'])}</b>\n"
        message += f"<b>GC Points : {await format_number(gc_stats['total_points'])}</b>\n"
        message += f"<b> ═════════════════════</b>\n\n"
        
        user_in_top_5 = False
        
        for i, player in enumerate(top_players, 1):
            points = player.get('points', 0)
            symbol = position_symbols.get(i, "🏅")
            username = player.get('username', '')
            display_name = f"@{username}" if username else player.get('first_name', 'Unknown')
            
            if player['_id'] == user_id:
                user_in_top_5 = True
            
            message += f"<blockquote>{symbol}  {display_name}</blockquote>\n"
            message += f"     <i>• {await format_number(int(points))} pts</i>\n\n"
        
        if not user_in_top_5:
            user_position, user_points = await get_user_position(gc_id, user_id)
            
            if user_position and user_position > 5:
                message += "<b>═════════════════════</b>\n"
                message += f"<blockquote>🏅 Your Position #{user_position}</blockquote>\n"
                message += f"     <i>• {await format_number(int(user_points))} pts</i>\n\n"
        
        message += "<b>═════════════════════</b>\n"
        message += "<b>Rank • Compete • Rise</b>\n"
        message += "<b>Follow @AniBotStudio</b>\n"
        message += "<b>═════════════════════</b>\n"
        
        keyboard = [[InlineKeyboardButton("Close", callback_data="lb_close")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        photo = Path("src/templates/local.jpg")
        await update.message.reply_photo(
            photo=photo.open("rb"),
            caption=message,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
                
    except Exception as e:
        logger.error(f"Leaderboard error: {e}")
        await update.message.reply_text("Error loading leaderboard")

async def leaderboard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "lb_close":
        await query.message.delete()
        if query.message.reply_to_message:
            try:
                await query.message.reply_to_message.delete()
            except:
                pass

def setup_leaderboard_handlers(application):
    application.add_handler(CommandHandler("local", leaderboard_command))
    application.add_handler(CallbackQueryHandler(leaderboard_callback, pattern="^lb_"))