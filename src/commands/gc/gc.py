from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from src.database.user import get_top_groups, get_group_stats, get_group_top_player, group_position_symbols, get_group_position
import logging
from src.database.check import check
from pathlib import Path
from src.database.img import PICS

logger = logging.getLogger(__name__)

async def format_number(number):
    try:
        if isinstance(number, (int, float)):
            return f"{int(number):,}"
        return f"0"
    except:
        return f"0"

async def get_group_name(context, group_id):
    try:
        chat = await context.bot.get_chat(int(group_id))
        return chat.title if chat.title else f"Group {group_id}"
    except:
        return f"Group {group_id}"

@check
async def gc_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        top_groups = await get_top_groups(5)
        
        if not top_groups:
            await update.message.reply_text("No group data available")
            return
        
        group_stats = await get_group_stats()
        
        message = f"<b>══════ TOP V GROUPS ══════</b>\n"
        message += f"<b>Number of Groups : {await format_number(group_stats['unique_groups'])}</b>\n"
        message += f"<b> ═════════════════════</b>\n\n"
        
        user_group_id = None
        if update.message.chat.type in ['group', 'supergroup']:
            user_group_id = update.message.chat.id
        
        for i, group in enumerate(top_groups, 1):
            group_id = group['_id']
            total_points = group.get('total_points', 0)
            total_players = group.get('total_players', 0)
            
            top_player_info = await get_group_top_player(group_id)
            if top_player_info:
                top_player_name, top_player_points = top_player_info
            else:
                top_player_name = "No players"
                top_player_points = 0
            
            group_name = await get_group_name(context, group_id)
            symbol = group_position_symbols.get(i, "🏅")
            
            message += f"<blockquote>{symbol}  {group_name}</blockquote>\n"
            message += f"     <i>• {await format_number(total_points)} pts | {await format_number(total_players)} members</i>\n"
            message += f"     <i>• Top Member : {top_player_name} — {await format_number(top_player_points)} pts</i>\n\n"
        
        message += "<b>═════════════════════</b>\n"
        
        if user_group_id:
            group_position = await get_group_position(user_group_id)
            if group_position and group_position > 5:
                all_groups = await get_top_groups(100)
                user_group_data = None
                
                for group in all_groups:
                    if group['_id'] == user_group_id:
                        user_group_data = group
                        break
                
                if user_group_data:
                    total_points = user_group_data.get('total_points', 0)
                    total_players = user_group_data.get('total_players', 0)
                    
                    top_player_info = await get_group_top_player(user_group_id)
                    if top_player_info:
                        top_player_name, top_player_points = top_player_info
                    else:
                        top_player_name = "No players"
                        top_player_points = 0
                    
                    group_name = await get_group_name(context, user_group_id)
                    
                    message += f"<blockquote>🏅 Your group #{group_position}</blockquote>\n"
                    message += f"     <i>• {await format_number(total_points)} pts | {await format_number(total_players)} members</i>\n"
                    message += f"     <i>• Top Member : {top_player_name} — {await format_number(top_player_points)} pts</i>\n\n"
                    message += "<b>═════════════════════</b>\n"
        
        message += "<b>Rank • Compete • Rise</b>\n"
        message += "<b>Follow @AniBotStudio</b>\n"
        message += "<b>═════════════════════</b>\n"
        
        keyboard = [[InlineKeyboardButton("Close", callback_data="gc_close")]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        photo = Path("src/templates/gc.jpg")
        await update.message.reply_photo(
            photo=photo.open("rb"),
            caption=message,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
                
    except Exception as e:
        logger.error(f"GC command error: {e}", exc_info=True)
        await update.message.reply_text("Error loading group statistics")

async def gc_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "gc_close":
        await query.message.delete()
        if query.message.reply_to_message:
            try:
                await query.message.reply_to_message.delete()
            except:
                pass

def setup_gc_handlers(application):
    application.add_handler(CommandHandler("gc", gc_command))
    application.add_handler(CallbackQueryHandler(gc_callback, pattern="^gc_"))