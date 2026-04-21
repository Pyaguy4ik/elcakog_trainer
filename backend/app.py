#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Китайский тренажер - бэкенд на Flask
Работает с MongoDB, предоставляет API для фронтенда
"""

import os
import re
import json
import random
from datetime import datetime
from functools import wraps

from flask import Flask, request, jsonify, session
from flask_cors import CORS
from pymongo import MongoClient
from bson.objectid import ObjectId
from dotenv import load_dotenv

# Загружаем переменные окружения из .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

# Настройка CORS для работы с фронтендом
CORS(app, supports_credentials=True, origins=['http://localhost', 'http://127.0.0.1', 'http://elcakog.ru'])

# Подключение к MongoDB
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
MONGO_DB = os.getenv('MONGO_DB', 'chinese_trainer')

client = MongoClient(MONGO_URI)
db = client[MONGO_DB]
words_collection = db['words']
users_collection = db['users']
stats_collection = db['stats']

# ========== Вспомогательные функции ==========

def normalize_pinyin(pinyin):
    """Приводит пиньинь к базовой форме без тонов и лишних пробелов для сравнения"""
    # Удаляем цифры (тоны), знаки пунктуации, приводим к нижнему регистру
    normalized = re.sub(r'[0-9\s]+', ' ', pinyin.lower())
    normalized = re.sub(r'[^\w\s]', '', normalized)
    # Убираем множественные пробелы
    normalized = ' '.join(normalized.split())
    return normalized.strip()

def compare_pinyin(user_answer, correct_pinyin):
    """Сравнивает ответ пользователя с правильным пиньинем (без учёта тонов и регистра)"""
    user_norm = normalize_pinyin(user_answer)
    correct_norm = normalize_pinyin(correct_pinyin)
    return user_norm == correct_norm

def word_to_dict(word):
    """Преобразует документ MongoDB в словарь с строковым id"""
    if word is None:
        return None
    word_dict = dict(word)
    word_dict['id'] = str(word_dict.pop('_id'))
    return word_dict

def login_required(f):
    """Декоратор для проверки авторизации (опционально)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Требуется авторизация'}), 401
        return f(*args, **kwargs)
    return decorated_function

# ========== API для слов ==========

@app.route('/api/words', methods=['GET'])
def get_words():
    """Получить список всех слов (или отфильтрованных по поиску)"""
    try:
        query = request.args.get('q', '').strip()
        limit = int(request.args.get('limit', 10000))
        
        filter_query = {}
        if query:
            # Поиск по нескольким полям
            filter_query = {
                '$or': [
                    {'simplified': {'$regex': query, '$options': 'i'}},
                    {'pinyin': {'$regex': query, '$options': 'i'}},
                    {'translation': {'$regex': query, '$options': 'i'}},
                    {'example': {'$regex': query, '$options': 'i'}},
                    {'example_translation': {'$regex': query, '$options': 'i'}}
                ]
            }
        
        words_cursor = words_collection.find(filter_query).limit(limit)
        words = [word_to_dict(w) for w in words_cursor]
        
        return jsonify(words)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/words/<word_id>', methods=['GET'])
def get_word(word_id):
    """Получить одно слово по ID"""
    try:
        word = words_collection.find_one({'_id': ObjectId(word_id)})
        if not word:
            return jsonify({'error': 'Слово не найдено'}), 404
        return jsonify(word_to_dict(word))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/words', methods=['POST'])
def add_word():
    """Добавить новое слово (пользовательское)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Нет данных'}), 400
        
        required_fields = ['simplified', 'pinyin', 'translation']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({'error': f'Поле {field} обязательно'}), 400
        
        new_word = {
            'simplified': data['simplified'].strip(),
            'pinyin': data['pinyin'].strip(),
            'translation': data['translation'].strip(),
            'example': data.get('example', '').strip(),
            'example_translation': data.get('example_translation', '').strip(),
            'user_added': True,
            'created_at': datetime.utcnow()
        }
        
        result = words_collection.insert_one(new_word)
        new_word['_id'] = result.inserted_id
        
        return jsonify(word_to_dict(new_word)), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/words/<word_id>', methods=['DELETE'])
def delete_word(word_id):
    """Удалить пользовательское слово (только если user_added=True)"""
    try:
        word = words_collection.find_one({'_id': ObjectId(word_id)})
        if not word:
            return jsonify({'error': 'Слово не найдено'}), 404
        
        if not word.get('user_added', False):
            return jsonify({'error': 'Нельзя удалить системное слово'}), 403
        
        result = words_collection.delete_one({'_id': ObjectId(word_id)})
        if result.deleted_count == 0:
            return jsonify({'error': 'Ошибка удаления'}), 500
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/practice', methods=['POST'])
def get_practice_words():
    """Получить слова для тренировки по массиву ID"""
    try:
        data = request.get_json()
        word_ids = data.get('word_ids', [])
        
        if not word_ids:
            return jsonify({'error': 'Не указаны ID слов'}), 400
        
        # Преобразуем строки в ObjectId
        object_ids = []
        for wid in word_ids:
            try:
                object_ids.append(ObjectId(wid))
            except:
                continue
        
        words_cursor = words_collection.find({'_id': {'$in': object_ids}})
        words = [word_to_dict(w) for w in words_cursor]
        
        # Перемешиваем для разнообразия
        random.shuffle(words)
        
        return jsonify(words)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/check', methods=['POST'])
def check_answer():
    """Проверить ответ пользователя (режим письма)"""
    try:
        data = request.get_json()
        word_id = data.get('word_id')
        user_answer = data.get('answer', '').strip()
        
        if not word_id or not user_answer:
            return jsonify({'error': 'Не указан ID слова или ответ'}), 400
        
        word = words_collection.find_one({'_id': ObjectId(word_id)})
        if not word:
            return jsonify({'error': 'Слово не найдено'}), 404
        
        correct = compare_pinyin(user_answer, word['pinyin'])
        
        response = {
            'correct': correct,
            'correct_answer': word['pinyin'],
            'translation': word['translation'],
            'example': word.get('example', ''),
            'example_translation': word.get('example_translation', '')
        }
        
        # Если пользователь авторизован, сохраняем статистику (опционально)
        if 'user_id' in session:
            stats_collection.update_one(
                {'user_id': session['user_id']},
                {
                    '$inc': {
                        'total_answers': 1,
                        'correct_answers': 1 if correct else 0
                    },
                    '$set': {'last_activity': datetime.utcnow()}
                },
                upsert=True
            )
        
        return jsonify(response)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/random_words', methods=['GET'])
def get_random_words():
    """Получить N случайных слов (для игры без предварительного выбора)"""
    try:
        count = int(request.args.get('count', 20))
        count = min(count, 100)  # ограничение
        
        pipeline = [{'$sample': {'size': count}}]
        words_cursor = words_collection.aggregate(pipeline)
        words = [word_to_dict(w) for w in words_cursor]
        
        return jsonify(words)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== API для авторизации (опционально, можно не использовать) ==========

@app.route('/api/auth/register', methods=['POST'])
def register():
    """Регистрация нового пользователя"""
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        
        if not username or len(username) < 3:
            return jsonify({'error': 'Имя пользователя должно быть не менее 3 символов'}), 400
        if len(password) < 6:
            return jsonify({'error': 'Пароль должен быть не менее 6 символов'}), 400
        
        # Проверяем, существует ли пользователь
        existing = users_collection.find_one({'username': username})
        if existing:
            return jsonify({'error': 'Пользователь с таким именем уже существует'}), 409
        
        # В реальном проекте пароль нужно хешировать! Здесь для простоты храним как есть.
        new_user = {
            'username': username,
            'email': email if email else None,
            'password': password,  # ОЧЕНЬ ПЛОХО ДЛЯ ПРОДАКШЕНА! Используй bcrypt
            'created_at': datetime.utcnow()
        }
        
        result = users_collection.insert_one(new_user)
        user_id = str(result.inserted_id)
        
        # Создаем запись в статистике
        stats_collection.insert_one({
            'user_id': user_id,
            'total_answers': 0,
            'correct_answers': 0,
            'words_added': 0,
            'games_played': 0,
            'created_at': datetime.utcnow()
        })
        
        # Автоматически логиним после регистрации
        session['user_id'] = user_id
        session['username'] = username
        
        return jsonify({
            'success': True,
            'user': {'id': user_id, 'username': username}
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Вход пользователя"""
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        user = users_collection.find_one({'username': username})
        if not user or user.get('password') != password:
            return jsonify({'error': 'Неверное имя пользователя или пароль'}), 401
        
        user_id = str(user['_id'])
        session['user_id'] = user_id
        session['username'] = username
        
        return jsonify({
            'success': True,
            'user': {'id': user_id, 'username': username}
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    """Выход из системы"""
    session.clear()
    return jsonify({'success': True})

@app.route('/api/auth/check', methods=['GET'])
def check_auth():
    """Проверка статуса авторизации"""
    if 'user_id' in session:
        return jsonify({
            'authenticated': True,
            'user': {'id': session['user_id'], 'username': session.get('username')}
        })
    else:
        return jsonify({'authenticated': False})

@app.route('/api/auth/stats', methods=['GET'])
@login_required
def get_user_stats():
    """Получить статистику пользователя"""
    try:
        stats = stats_collection.find_one({'user_id': session['user_id']})
        if not stats:
            return jsonify({'stats': {}})
        
        # Убираем служебные поля
        stats.pop('_id', None)
        stats.pop('user_id', None)
        return jsonify({'stats': stats})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== Здоровье сервера ==========

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'service': 'chinese-trainer-backend'})

# ========== Запуск ==========

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=False)
