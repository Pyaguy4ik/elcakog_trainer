#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import sys
from pymongo import MongoClient
from pymongo.errors import BulkWriteError

MONGO_URI = "mongodb://mongo:27017/"
DB_NAME = "chinese_trainer"
COLLECTION_NAME = "words"

def import_words(json_file_path):
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    with open(json_file_path, 'r', encoding='utf-8') as f:
        try:
            words_data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"Ошибка чтения JSON: {e}")
            sys.exit(1)

    if not isinstance(words_data, list):
        print("Ожидается массив объектов JSON.")
        sys.exit(1)

    documents = []
    skipped = 0
    for idx, item in enumerate(words_data):
        if not all(k in item for k in ('simplified', 'pinyin', 'translation')):
            print(f"Пропущена запись #{idx}: отсутствуют обязательные поля")
            skipped += 1
            continue

        doc = {
            "simplified": item["simplified"].strip(),
            "pinyin": item["pinyin"].strip(),
            "translation": item["translation"].strip(),
            "example": item.get("example", "").strip(),
            "example_translation": item.get("example_translation", "").strip(),
        }
        documents.append(doc)

    if not documents:
        print("Нет корректных записей для импорта.")
        return

    try:
        result = collection.insert_many(documents, ordered=False)
        inserted = len(result.inserted_ids)
    except BulkWriteError as bwe:
        inserted = bwe.details.get('nInserted', 0)
        errors = bwe.details.get('writeErrors', [])
        print(f"Вставлено {inserted} записей. Ошибок: {len(errors)}")
        for err in errors[:5]:
            print(f"  Ошибка: {err.get('errmsg')}")
    else:
        print(f"Успешно импортировано {inserted} слов.")

    print(f"Пропущено некорректных записей: {skipped}")
    print(f"Общее количество слов в коллекции: {collection.count_documents({})}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Использование: python import_words.py <путь_к_json_файлу>")
        sys.exit(1)
    import_words(sys.argv[1])
