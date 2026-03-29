from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from functools import wraps
from src.database.user import users_collection

def check(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        user_id = user.id
        
        user_doc = await users_collection.find_one({"user_id": user_id})
        if user_doc:
            if user_doc.get("first_name") != user.first_name:
                await users_collection.update_one(
                    {"user_id": user_id},
                    {"$set": {"first_name": user.first_name}}
                )
        
        try:
            chat_member = await context.bot.get_chat_member(chat_id='@AniBotStudio', user_id=user_id)
            
            status = chat_member.status
            allowed = ['member', 'administrator', 'creator']
            
            if status not in allowed:
                keyboard = [[InlineKeyboardButton("Join Channel", url=f"https://t.me/AniBotStudio")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                if update.callback_query:
                    await update.callback_query.answer()
                    await update.callback_query.message.reply_text(
                        f"Join Ani Index to use this command.",
                        reply_markup=reply_markup
                    )
                elif update.message:
                    await update.message.reply_text(
                        f"Join Ani Index to use this command.",
                        reply_markup=reply_markup
                    )
                return
                
        except Exception as e:
            if update.callback_query:
                await update.callback_query.answer()
                await update.callback_query.message.reply_text(f"Error checking channel: {str(e)}")
            elif update.message:
                await update.message.reply_text(f"Error checking channel: {str(e)}")
            return
            
        return await func(update, context, *args, **kwargs)
    
    return wrapper