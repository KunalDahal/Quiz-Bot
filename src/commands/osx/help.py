from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from src.commands.osx.settings import is_owner

async def owner_help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner commands help - Owner only"""
    
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Owner only")
        return
    
    owner_help = """🔐 *Owner Commands*

*/upload* - Upload quizzes
Reply to .json file
Array of quiz objects
Fields: question, content, difficulty, options, correct_answer

*/add* - Import users
Reply to .json file
Array of user objects
Needs _id (Telegram ID)

*/save* - Backup
Saves users.json, quizzes.json
In collections/ folder

*/load* - Restore
Loads from saved files
Skips duplicates

*/clear* - Clear quizzes
Deletes all questions
Users remain

*JSON Format:*
[{"question":"Q?", "difficulty":"easy", "options":["A","B","C"], "correct_answer":0}]"""
    
    await update.message.reply_text(owner_help, parse_mode='HTML')

def setup_help_handlers(application):
    application.add_handler(CommandHandler("osx", owner_help_command))