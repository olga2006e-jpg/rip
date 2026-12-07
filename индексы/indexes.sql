-- ========================================
-- ШАГ 1: Проверяем количество записей
-- ========================================
SELECT COUNT(*) as total_records FROM maintenances;

-- ========================================
-- ШАГ 2: EXPLAIN ANALYZE БЕЗ индексов
-- ========================================

-- Запрос 1: Фильтрация по статусу
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
ORDER BY created_at DESC 
LIMIT 10 OFFSET 0;

-- Запрос 2: Фильтрация по тарифу (price_per_km)
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
  AND price_per_km >= 50 
  AND price_per_km <= 200 
ORDER BY price_per_km ASC 
LIMIT 10 OFFSET 0;

-- Запрос 3: Поиск по дате создания
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
  AND created_at >= '2024-01-01' 
ORDER BY created_at DESC 
LIMIT 10 OFFSET 0;

-- ========================================
-- ШАГ 3: Создаем индексы
-- ========================================

-- Индекс для фильтрации по статусу
CREATE INDEX idx_maintenances_status ON maintenances(status);

-- Индекс для фильтрации по тарифу
CREATE INDEX idx_maintenances_price_per_km ON maintenances(price_per_km);

-- Индекс для сортировки по дате создания
CREATE INDEX idx_maintenances_created_at ON maintenances(created_at DESC);

-- Составной индекс для частого запроса (статус + тариф)
CREATE INDEX idx_maintenances_status_price ON maintenances(status, price_per_km);

-- ========================================
-- ШАГ 4: Обновляем статистику
-- ========================================
ANALYZE maintenances;

-- ========================================
-- ШАГ 5: EXPLAIN ANALYZE С индексами
-- ========================================

-- Тот же запрос 1: Фильтрация по статусу
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
ORDER BY created_at DESC 
LIMIT 10 OFFSET 0;

-- Тот же запрос 2: Фильтрация по тарифу
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
  AND price_per_km >= 50 
  AND price_per_km <= 200 
ORDER BY price_per_km ASC 
LIMIT 10 OFFSET 0;

-- Тот же запрос 3: Поиск по дате создания
EXPLAIN ANALYZE 
SELECT * FROM maintenances 
WHERE status = 'published' 
  AND created_at >= '2024-01-01' 
ORDER BY created_at DESC 
LIMIT 10 OFFSET 0;

-- ========================================
-- ШАГ 6: Удаление индексов (если нужно)
-- ========================================
-- DROP INDEX idx_maintenances_status;
-- DROP INDEX idx_maintenances_price_per_km;
-- DROP INDEX idx_maintenances_created_at;
-- DROP INDEX idx_maintenances_status_price;