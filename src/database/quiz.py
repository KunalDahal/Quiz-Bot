import random
from src.database.connection import quizzes_collection

async def fetch_quiz():
    count = await quizzes_collection.count_documents({})
    if count == 0:
        return None
    random_index = random.randint(0, count - 1)
    cursor = quizzes_collection.find().skip(random_index).limit(1)
    async for quiz in cursor:
        return quiz
    return None