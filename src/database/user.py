from src.database.connection import users_collection

async def create_user(userdetails, gc_id):
    await users_collection.update_one(
        {"_id": userdetails.id},
        {"$setOnInsert": {
            "_id": userdetails.id,
            "first_name": userdetails.first_name,
            "username": userdetails.username,
            str(gc_id): 0
        }},
        upsert=True
    )

async def add_score(gc_id, score, user_id):
    await users_collection.update_one(
        {"_id": user_id},
        {"$inc": {str(gc_id): score}},
        upsert=True
    )

global_position_symbols = {
    1: "♔",
    2: "♕",  
    3: "♖",
    4: "♗",
    5: "♘",
}

async def get_global_top_players(limit=5):
    pipeline = [
        {
            '$project': {
                '_id': 1,
                'first_name': 1,
                'username': 1,
                'points_fields': {
                    '$objectToArray': '$$ROOT'
                }
            }
        },
        {
            '$addFields': {
                'points_fields': {
                    '$filter': {
                        'input': '$points_fields',
                        'as': 'field',
                        'cond': {
                            '$and': [
                                {'$ne': ['$$field.k', '_id']},
                                {'$ne': ['$$field.k', 'first_name']},
                                {'$ne': ['$$field.k', 'username']},
                                {'$ne': ['$$field.k', 'created_at']},
                                {'$ne': ['$$field.k', 'updated_at']},
                                {'$ne': ['$$field.k', 'last_score_update']}
                            ]
                        }
                    }
                }
            }
        },
        {
            '$addFields': {
                'max_points': {
                    '$max': '$points_fields.v'
                }
            }
        },
        {
            '$match': {
                'max_points': {'$gt': 0}
            }
        },
        {
            '$sort': {'max_points': -1, '_id': 1}
        },
        {
            '$limit': limit
        }
    ]
    
    top_players = await users_collection.aggregate(pipeline).to_list(length=limit)
    return top_players

async def get_global_stats():
    total_players = await users_collection.count_documents({})
    
    pipeline = [
        {
            '$project': {
                'points_fields': {
                    '$objectToArray': '$$ROOT'
                }
            }
        },
        {
            '$addFields': {
                'points_fields': {
                    '$filter': {
                        'input': '$points_fields',
                        'as': 'field',
                        'cond': {
                            '$and': [
                                {'$ne': ['$$field.k', '_id']},
                                {'$ne': ['$$field.k', 'first_name']},
                                {'$ne': ['$$field.k', 'username']},
                                {'$ne': ['$$field.k', 'created_at']},
                                {'$ne': ['$$field.k', 'updated_at']},
                                {'$ne': ['$$field.k', 'last_score_update']}
                            ]
                        }
                    }
                }
            }
        },
        {
            '$unwind': '$points_fields'
        },
        {
            '$group': {
                '_id': '$points_fields.k',
                'count': {'$sum': 1}
            }
        },
        {
            '$group': {
                '_id': None,
                'unique_groups': {'$sum': 1}
            }
        }
    ]
    
    groups_result = await users_collection.aggregate(pipeline).to_list(length=1)
    unique_groups = groups_result[0]['unique_groups'] if groups_result else 0
    
    return {
        'total_players': total_players,
        'unique_groups': unique_groups
    }

group_position_symbols = {
    1: "🏆",
    2: "🎖️",
    3: "🥇",  
    4: "🥈",
    5: "🥉",
}

async def get_top_groups(limit=5):
    pipeline = [
        {
            '$project': {
                'points_fields': {
                    '$objectToArray': '$$ROOT'
                }
            }
        },
        {
            '$unwind': '$points_fields'
        },
        {
            '$match': {
                'points_fields.k': {'$not': {'$in': ['_id', 'first_name', 'username', 'created_at', 'updated_at', 'last_score_update']}}
            }
        },
        {
            '$group': {
                '_id': '$points_fields.k',
                'total_points': {'$sum': '$points_fields.v'},
                'total_players': {'$sum': 1}
            }
        },
        {
            '$sort': {'total_points': -1}
        },
        {
            '$limit': limit
        }
    ]
    
    top_groups = await users_collection.aggregate(pipeline).to_list(length=limit)
    return top_groups

async def get_group_stats():
    total_players = await users_collection.count_documents({})
    
    pipeline = [
        {
            '$project': {
                'points_fields': {
                    '$objectToArray': '$$ROOT'
                }
            }
        },
        {
            '$unwind': '$points_fields'
        },
        {
            '$match': {
                'points_fields.k': {'$not': {'$in': ['_id', 'first_name', 'username', 'created_at', 'updated_at', 'last_score_update']}}
            }
        },
        {
            '$group': {
                '_id': '$points_fields.k'
            }
        },
        {
            '$group': {
                '_id': None,
                'unique_groups': {'$sum': 1}
            }
        }
    ]
    
    groups_result = await users_collection.aggregate(pipeline).to_list(length=1)
    unique_groups = groups_result[0]['unique_groups'] if groups_result else 0
    
    return {
        'total_players': total_players,
        'unique_groups': unique_groups
    }

async def get_group_top_player(group_id):
    pipeline = [
        {
            '$match': {
                str(group_id): {'$exists': True}
            }
        },
        {
            '$project': {
                '_id': 1,
                'first_name': 1,
                'username': 1,
                'points': f'${str(group_id)}'
            }
        },
        {
            '$sort': {'points': -1}
        },
        {
            '$limit': 1
        }
    ]
    
    result = await users_collection.aggregate(pipeline).to_list(length=1)
    if result:
        player = result[0]
        display_name = player.get('first_name', 'Unknown')
        return display_name, player.get('points', 0)
    return None, 0

position_symbols = {
    1: "🏆",
    2: "🎖️",
    3: "🥇",  
    4: "🥈",
    5: "🥉",
}
async def get_group_position(group_id):

    pipeline = [
        {
            '$project': {
                'points_fields': {
                    '$objectToArray': '$$ROOT'
                }
            }
        },
        {
            '$unwind': '$points_fields'
        },
        {
            '$match': {
                'points_fields.k': {'$not': {'$in': ['_id', 'first_name', 'username', 'created_at', 'updated_at', 'last_score_update']}}
            }
        },
        {
            '$group': {
                '_id': '$points_fields.k',
                'total_points': {'$sum': '$points_fields.v'},
                'total_players': {'$sum': 1}
            }
        },
        {
            '$sort': {'total_points': -1}
        }
    ]
    
    all_groups = await users_collection.aggregate(pipeline).to_list(length=None)
    
    for position, group in enumerate(all_groups, 1):
        if str(group['_id']) == str(group_id):
            return position
    
    return None
async def get_top_local_players(gc_id, limit=5):
    pipeline = [
        {'$match': {str(gc_id): {'$exists': True}}},
        {'$project': {
            '_id': 1,
            'first_name': 1,
            'username': 1,
            'points': f'${str(gc_id)}'
        }},
        {'$sort': {'points': -1, '_id': 1}},
        {'$limit': limit}
    ]
    
    top_players = await users_collection.aggregate(pipeline).to_list(length=limit)
    return top_players

async def get_gc_stats(gc_id):
    total_participants = await users_collection.count_documents({str(gc_id): {'$exists': True}})
    
    pipeline = [
        {'$match': {str(gc_id): {'$exists': True}}},
        {'$group': {
            '_id': None,
            'total_points': {'$sum': f'${str(gc_id)}'}
        }}
    ]
    
    stats_result = await users_collection.aggregate(pipeline).to_list(length=1)
    total_points = stats_result[0]['total_points'] if stats_result else 0
    
    return {
        'total_participants': total_participants,
        'total_points': total_points
    }

async def get_user_position(gc_id, user_id):
    pipeline = [
        {'$match': {str(gc_id): {'$exists': True}}},
        {'$sort': {str(gc_id): -1, '_id': 1}}
    ]
    
    all_users = await users_collection.aggregate(pipeline).to_list(length=None)
    
    for position, user in enumerate(all_users, 1):
        if user['_id'] == user_id:
            return position, user.get(str(gc_id), 0)
    
    return None, 0

async def get_top_player_details(gc_id):
    top_players = await get_top_local_players(gc_id, 1)
    if not top_players:
        return None
    
    top_player = top_players[0]
    username = top_player.get('username', '')
    display_name = f"@{username}" if username else top_player.get('first_name', 'Unknown')
    points = top_player.get('points', 0)
    
    return {
        'display_name': display_name,
        'points': points
    }