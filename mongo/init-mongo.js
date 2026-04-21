// Переключаемся на базу данных
db = db.getSiblingDB('chinese_trainer');

// Создаём коллекцию (если ещё не существует)
db.createCollection('words');

// Индексы для быстрого поиска
db.words.createIndex({ "simplified": 1 });
db.words.createIndex({ "pinyin": 1 });
db.words.createIndex({ "translation": 1 });

// НЕ вставляем тестовые слова — они будут загружены отдельным скриптом импорта
print('MongoDB initialized: indexes created');
