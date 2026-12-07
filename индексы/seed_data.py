"""
Скрипт для генерации 100 000 тестовых записей в таблицу maintenances.
Запуск: python seed_data.py
"""
import asyncio
import random
from datetime import datetime, timedelta
from sqlalchemy import text
from db.session import async_session_maker

async def seed_maintenances():
    """Генерирует 100 000 записей в таблицу maintenances"""
    num_entries = 100000
    
    # Примеры названий и описаний для генерации
    titles = [
        "Фура Mercedes Actros", "Камаз 5490", "Volvo FH16", "Scania R-series",
        "MAN TGX", "DAF XF", "Iveco S-Way", "Рено Magnum",
        "Холодильник 20 тонн", "Тент 40 футов", "Контейнеровоз", "Самосвал 10 тонн",
        "Автоцистерна", "Лесовоз", "Зерновоз", "Скотовоз"
    ]
    
    descriptions = [
        "Надежный транспорт для дальних перевозок",
        "Экономичный расход топлива, комфортная кабина",
        "Высокая грузоподъемность, современное оснащение",
        "Опытный водитель, соблюдение сроков",
        "Страхование груза, отслеживание в реальном времени",
        "Работаем по всей России, гибкие тарифы"
    ]
    
    statuses = ["published", "published", "published", "draft", "deleted"]
    
    async with async_session_maker() as session:
        # Получаем ID существующих пользователей (для author_id)
        result = await session.execute(text("SELECT id FROM users LIMIT 10"))
        user_ids = [row[0] for row in result.fetchall()]
        
        if not user_ids:
            print("❌ Нет пользователей в БД. Сначала зарегистрируйте хотя бы одного.")
            return
        
        print(f"✅ Найдено {len(user_ids)} пользователей для генерации данных")
        print(f"📝 Начинаем генерацию {num_entries} записей...")
        
        batch_size = 1000
        total_inserted = 0
        
        for batch_start in range(0, num_entries, batch_size):
            batch_end = min(batch_start + batch_size, num_entries)
            
            # Генерируем значения для батча
            values = []
            for i in range(batch_start, batch_end):
                title = random.choice(titles)
                description = random.choice(descriptions)
                status = random.choice(statuses)
                speed_kmh = random.randint(40, 120)
                price_per_km = random.randint(10, 500)
                author_id = random.choice(user_ids)
                
                # Случайная дата в пределах последнего года
                days_ago = random.randint(0, 365)
                created_at = datetime.utcnow() - timedelta(days=days_ago)
                published_at = created_at if status == "published" else None
                
                values.append(f"""
                    (
                        '{title} #{i}',
                        '{description}',
                        '{status}',
                        '',
                        '',
                        {speed_kmh},
                        {price_per_km},
                        '{created_at.isoformat()}',
                        {'NULL' if published_at is None else f"'{published_at.isoformat()}'"},
                        {author_id},
                        {random.randint(0, 100)}
                    )
                """)
            
            # Вставляем батч
            sql = f"""
                INSERT INTO maintenances 
                (title, description, status, image_url, video_url, speed_kmh, price_per_km, created_at, published_at, author_id, likes)
                VALUES {','.join(values)}
            """
            
            await session.execute(text(sql))
            await session.commit()
            
            total_inserted += batch_size
            print(f"✅ Вставлено {total_inserted} из {num_entries}")
        
        print(f"🎉 Готово! Успешно сгенерировано {total_inserted} записей")

if __name__ == "__main__":
    asyncio.run(seed_maintenances())