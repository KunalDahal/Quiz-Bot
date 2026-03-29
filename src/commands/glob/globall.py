from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from src.database.connection import users_collection
import logging
from src.database.check import check
from pathlib import Path
from src.database.img import PICS

logger = logging.getLogger(__name__)

async def format_number(number):
    try:
        if isinstance(number, (int, float)):
            return f"{int(number):,}"
        return "0"
    except:
        return "0"

@check
async def global_leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        user_id = update.message.from_user.id
        
        all_players = await users_collection.find({}).to_list(length=None)
        
        player_scores = []
        group_ids = set()
        
        for player in all_players:
            highest_score = 0
            
            for key, value in player.items():
                if isinstance(value, (int, float)) and value > 0:
                    try:
                        key_str = str(key)
                        if key_str.isdigit() and int(key_str) < 0:
                            group_ids.add(key_str)
                            if value > highest_score:
                                highest_score = value
                        elif key_str.startswith('-'):
                            group_ids.add(key_str)
                            if value > highest_score:
                                highest_score = value
                    except:
                        continue
            
            if highest_score > 0:
                player_scores.append({
                    '_id': player['_id'],
                    'username': player.get('username', ''),
                    'first_name': player.get('first_name', 'Unknown'),
                    'highest_score': highest_score
                })
        
        if not player_scores:
            await update.message.reply_text("No global scores yet")
            return
        
        player_scores.sort(key=lambda x: (-x['highest_score'], -x['_id']))
        
        message = f"<b>══════ GLOBAL LEADERBOARD ══════</b>\n"
        message += f"<b>Groups : {await format_number(len(group_ids))}</b>\n"
        message += f"<b>Players : {await format_number(len(player_scores))}</b>\n"
        message += f"<b> ═════════════════════</b>\n\n"
        
        top_5 = player_scores[:5]
        
        symbols = ["♔", "♕", "♖", "♗", "♘"]
        
        for i, player in enumerate(top_5):
            symbol = symbols[i] if i < len(symbols) else "♙"
            display_name = player['first_name']
            
            message += f"<blockquote>{symbol}  {display_name}</blockquote>\n"
            message += f"     <i>• ID: {player['_id']}</i>\n"
            message += f"     <i>• {await format_number(player['highest_score'])} pts</i>\n\n"
        
        user_position = None
        user_points = 0
        for position, player in enumerate(player_scores, 1):
            if player['_id'] == user_id:
                user_position = position
                user_points = player['highest_score']
                break
        
        if user_position and user_position > 5:
            user_info = player_scores[user_position - 1]
            user_display_name = user_info['first_name']
            
            message += "<b>═════════════════════</b>\n"
            message += f"<blockquote>♙ {user_display_name}</blockquote>\n"
            message += f"     <i>• ID: {user_id}</i>\n"
            message += f"     <i>• {await format_number(user_points)} pts</i>\n"
            message += f"     <i>• Position: #{user_position}</i>\n\n"
        
        message += "<b>═════════════════════</b>\n"
        message += "<b>Rank • Compete • Rise</b>\n"
        message += "<b>Follow @AniBotStudio</b>\n"
        message += "<b>═════════════════════</b>\n"
        
        keyboard = [[InlineKeyboardButton("Close", callback_data="global_lb_close")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        photo = Path("src/templates/global.jpg")
        await update.message.reply_photo(
            photo=photo.open("rb"),
            caption=message,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
                
    except Exception as e:
        logger.error(f"Global leaderboard error: {e}", exc_info=True)
        await update.message.reply_text("Error loading global leaderboard")

async def leaderboard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "global_lb_close":
        await query.message.delete()
        if query.message.reply_to_message:
            try:
                await query.message.reply_to_message.delete()
            except:
                pass

def setup_global_handlers(application):
    application.add_handler(CommandHandler("global", global_leaderboard_command))
    application.add_handler(CallbackQueryHandler(leaderboard_callback, pattern="^global_lb_"))