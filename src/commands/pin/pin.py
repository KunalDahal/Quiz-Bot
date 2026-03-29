from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from src.database.connection import processes_collection
import logging

logger = logging.getLogger(__name__)

async def pin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_chat or update.effective_chat.type not in ['group', 'supergroup']:
        await update.message.reply_text("This command can only be used in groups")
        return
    
    gc_id = update.effective_chat.id
    
    try:
        user = await context.bot.get_chat_member(gc_id, update.effective_user.id)
        if user.status not in ["administrator", "creator"]:
            await update.message.reply_text("Only group admins or creators can use this command")
            return
        
        chat_member = await context.bot.get_chat_member(gc_id, context.bot.id)
        
        if chat_member.status not in ["administrator", "creator"]:
            message_lines = [
                "Bot needs admin permissions with:",
                "• Pin messages",
                "• Delete messages",
                "Make bot admin first"
            ]
            await update.message.reply_text("\n".join(message_lines))
            return
        
        if chat_member.status == "administrator":
            required = ['can_pin_messages', 'can_delete_messages']
            missing = []
            
            if not getattr(chat_member, 'can_pin_messages', False):
                missing.append("Pin messages")
            if not getattr(chat_member, 'can_delete_messages', False):
                missing.append("Delete messages")
            
            if missing:
                message_lines = ["Bot missing permissions:"]
                for perm in missing:
                    message_lines.append(f"• {perm}")
                message_lines.append("Grant these permissions and try again")
                await update.message.reply_text("\n".join(message_lines))
                return
        
        process = await processes_collection.find_one({"_id": gc_id})
        
        if not process:
            await update.message.reply_text("No quiz process found for this group")
            return
        
        new_pin_state = not process.get("pin", False)
        
        await processes_collection.update_one(
            {"_id": gc_id},
            {"$set": {"pin": new_pin_state}}
        )
        
        status = "ENABLED" if new_pin_state else "DISABLED"
        await update.message.reply_text(f"Poll pinning {status}")
        
    except Exception as e:
        logger.error(f"Pin command error in {gc_id}: {e}")
        await update.message.reply_text(f"Error: {str(e)}")

def setup_pin_handler(application):
    application.add_handler(CommandHandler("pin", pin_command))