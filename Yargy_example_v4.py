import gzip
import json
import re
from typing import Optional, List
from dataclasses import dataclass, asdict

@dataclass
class Entry:
    name: str
    birth_date: Optional[str]
    birth_place: Optional[str]

class PersonExtractor:
    def __init__(self):
        # Регулярные выражения для извлечения информации о людях
        self.patterns = self._compile_patterns()
    
    def _compile_patterns(self):
        """Компилирует регулярные выражения для поиска"""
        return [
            # Паттерн 1: Имя родился(ась) [дата] [в городе] Место
            re.compile(
                r'([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){1,2})\s+'  # Имя (1-3 слова с заглавной)
                r'родил(?:ся|ась)\s+'  # ключевое слово
                r'(?:(?P<date>\d{1,2}\s+[а-яё]+\s+\d{4})\s+)?'  # дата (опционально)
                r'(?:в\s+(?:городе|селе|деревне|посёлке|поселке)?\s*)?'  # предлог места
                r'(?P<place>[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)*)?'  # место (опционально)
            ),
            
            # Паттерн 2: Имя (родился: дата, место: ...)
            re.compile(
                r'([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){1,2})\s*'  # Имя
                r'\(?(?:родился|родилась):?\s*'  # ключевое слово
                r'(?P<date>\d{1,2}\s*[а-яё]+\s*\d{4})?,?\s*'  # дата
                r'(?:место\s+рождения:?\s*)?'  # место рождения
                r'(?P<place>[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)*)?'  # место
            ),
            
            # Паттерн 3: Имя ... дата рождения ... место ...
            re.compile(
                r'([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){1,2})[^.]*?'  # Имя
                r'(?:дата\s+рождения|родился|родилась)[^:]*?[:—]\s*'  # ключевое слово
                r'(?P<date>\d{1,2}\s*[а-яё]+\s*\d{4})[^.]*?'  # дата
                r'(?:место\s+рождения[^:]*?[:—]\s*)?'  # место рождения
                r'(?P<place>[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)*)?'  # место
            ),
            
            # Паттерн 4: Имя, который родился в ...
            re.compile(
                r'([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){1,2}),\s+'  # Имя с запятой
                r'(?:который|которая)\s+родил(?:ся|ась)\s+'  # который родился
                r'(?:в\s+)?(?P<date>\d{4}\s+году)?\s*'  # год (опционально)
                r'(?:в\s+(?:городе|селе|деревне)?\s*)?'  # предлог места
                r'(?P<place>[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)*)?'  # место
            )
        ]
    
    def clean_text(self, text: str) -> str:
        """Очищает текст от лишних пробелов и символов"""
        text = re.sub(r'\s+', ' ', text)  # Заменяем множественные пробелы на один
        text = text.strip()
        return text
    
    def extract_from_text(self, text: str) -> List[Entry]:
        """Извлекает информацию о людях из текста"""
        entries = []
        
        # Приводим текст к нижнему регистру для проверки
        text_lower = text.lower()
        
        # Пропускаем тексты без упоминаний о рождении
        if 'родил' not in text_lower:
            return entries
        
        # Разбиваем текст на предложения для более точного поиска
        sentences = re.split(r'[.!?]', text)
        
        for sentence in sentences:
            if not sentence or 'родил' not in sentence.lower():
                continue
            
            # Ищем по всем паттернам
            for pattern in self.patterns:
                matches = pattern.finditer(sentence)
                for match in matches:
                    name = match.group(1)
                    date = match.group('date')
                    place = match.group('place')
                    
                    # Очищаем и валидируем данные
                    if name:
                        name = self.clean_text(name)
                        
                        # Проверяем, что имя состоит из 2-3 слов (не менее 2)
                        name_parts = name.split()
                        if len(name_parts) < 2:
                            continue  # Пропускаем, если только одно слово
                        
                        if date:
                            date = self.clean_text(date)
                            # Приводим месяц к полному названию
                            month_mapping = {
                                'янв': 'января', 'фев': 'февраля', 'мар': 'марта',
                                'апр': 'апреля', 'май': 'мая', 'мая': 'мая',
                                'июн': 'июня', 'июл': 'июля', 'авг': 'августа',
                                'сен': 'сентября', 'окт': 'октября', 'ноя': 'ноября',
                                'дек': 'декабря'
                            }
                            for short, full in month_mapping.items():
                                if short in date:
                                    date = date.replace(short, full)
                                    break
                        
                        if place:
                            place = self.clean_text(place)
                            # Убираем лишние слова
                            place = re.sub(r'^(в|г|городе|селе|деревне|посёлке|поселке)\s+', '', place, flags=re.IGNORECASE)
                            place = self.clean_text(place)
                        
                        # Создаем запись
                        entry = Entry(name, date, place)
                        entries.append(entry)
        
        return entries
    
    def extract_from_file(self, filepath: str) -> List[Entry]:
        """Извлекает информацию из gzip-файла"""
        all_entries = []
        processed_lines = 0
        
        try:
            with gzip.open(filepath, 'rt', encoding='utf-8', errors='ignore') as f:
                for line_num, line in enumerate(f, 1):
                    processed_lines += 1
                    
                    # Выводим прогресс каждые 10000 строк
                    if line_num % 10000 == 0:
                        print(f"Обработано строк: {line_num}")
                    
                    if not line.strip():
                        continue
                    
                    try:
                        # Разделяем строку по табуляции
                        parts = line.split('\t')
                        if len(parts) >= 3:
                            # category = parts[0]  # Рубрика
                            # title = parts[1]    # Заголовок
                            text = '\t'.join(parts[2:])  # Текст статьи
                            
                            # Извлекаем информацию из текста
                            entries = self.extract_from_text(text)
                            all_entries.extend(entries)
                    except Exception as e:
                        print(f"Ошибка в строке {line_num}: {e}")
                        continue
        
        except Exception as e:
            print(f"Ошибка при чтении файла {filepath}: {e}")
        
        print(f"\nВсего обработано строк: {processed_lines}")
        return all_entries
    
    def remove_duplicates(self, entries: List[Entry]) -> List[Entry]:
        """Удаляет дубликаты записей"""
        unique_entries = []
        seen = set()
        
        for entry in entries:
            # Создаем ключ для сравнения
            key = (entry.name, entry.birth_date, entry.birth_place)
            if key not in seen:
                seen.add(key)
                unique_entries.append(entry)
        
        return unique_entries


def main():
    extractor = PersonExtractor()
    
    print("Начинаю обработку файла news.txt.gz...")
    entries = extractor.extract_from_file('/home/aleks/Загрузки/news.txt.gz')
    
    # Удаляем дубликаты
    unique_entries = extractor.remove_duplicates(entries)
    
    # Сохраняем результаты в JSON
    results = []
    for entry in unique_entries:
        results.append({
            'name': entry.name,
            'birth_date': entry.birth_date,
            'birth_place': entry.birth_place
        })
    
    with open('extracted_persons.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    # Сохраняем результаты в CSV
    import csv
    with open('extracted_persons.csv', 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['name', 'birth_date', 'birth_place'])
        for entry in unique_entries:
            writer.writerow([
                entry.name,
                entry.birth_date if entry.birth_date else '',
                entry.birth_place if entry.birth_place else ''
            ])
    
    # Статистика
    print(f"\nСтатистика:")
    print(f"Найдено записей: {len(entries)}")
    print(f"Уникальных записей: {len(unique_entries)}")
    
    # Подсчет записей с полной информацией
    complete_records = sum(1 for e in unique_entries if e.birth_date and e.birth_place)
    print(f"Полных записей (с датой и местом): {complete_records}")
    print(f"Записей только с датой: {sum(1 for e in unique_entries if e.birth_date and not e.birth_place)}")
    print(f"Записей только с местом: {sum(1 for e in unique_entries if not e.birth_date and e.birth_place)}")
    
    # Вывод примеров
    if unique_entries:
        print(f"\nПервые 15 извлеченных записей:")
        for i, entry in enumerate(unique_entries[:15]):
            print(f"{i+1:3d}. {entry.name}")
            if entry.birth_date:
                print(f"     Дата: {entry.birth_date}")
            if entry.birth_place:
                print(f"     Место: {entry.birth_place}")
            print()
    else:
        print("Записей не найдено")


# Альтернативная версия с использованием Yargy (если нужно)
class YargyPersonExtractor:
    def __init__(self):
        try:
            from yargy import Parser, rule, or_
            from yargy.predicates import gram, type as token_type
            from yargy.pipelines import morph_pipeline
            from yargy.interpretation import fact
            
            # Создаем парсер
            self.setup_yargy_parser()
            self.use_yargy = True
        except ImportError:
            print("Yargy не установлен, использую регулярные выражения")
            self.use_yargy = False
            self.regex_extractor = PersonExtractor()
    
    def setup_yargy_parser(self):
        from yargy import Parser, rule, or_
        from yargy.predicates import gram, type as token_type
        from yargy.pipelines import morph_pipeline
        from yargy.interpretation import fact
        
        # Определяем факты
        Person = fact('Person', ['name', 'date', 'place'])
        
        # Правила для имени
        NAME = rule(
            gram('Name').interpretation(Person.name),
            gram('Surn').interpretation(Person.name).optional(),
            gram('Patr').interpretation(Person.name).optional()
        )
        
        # Правила для даты
        MONTHS = morph_pipeline([
            'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
            'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'
        ])
        
        DATE = rule(
            token_type('INT').interpretation(Person.date),
            MONTHS.interpretation(Person.date),
            token_type('INT').interpretation(Person.date).optional()
        )
        
        # Правила для места
        PLACE = rule(
            gram('Geox').interpretation(Person.place)
        )
        
        # Основное правило
        BIRTH_RULE = rule(
            NAME.interpretation(Person.name),
            morph_pipeline(['родился', 'родилась']).interpretation(Person.name),
            DATE.interpretation(Person.date).optional(),
            morph_pipeline(['в', 'в городе']).optional(),
            PLACE.interpretation(Person.place).optional()
        ).interpretation(Person)
        
        self.parser = Parser(BIRTH_RULE)
    
    def extract_from_text(self, text: str):
        if self.use_yargy:
            entries = []
            for match in self.parser.findall(text):
                fact = match.fact
                name = ' '.join([fact.name] if isinstance(fact.name, str) else fact.name)
                date = ' '.join([fact.date] if isinstance(fact.date, str) else fact.date) if fact.date else None
                place = fact.place if fact.place else None
                
                if name:
                    entries.append(Entry(name, date, place))
            return entries
        else:
            return self.regex_extractor.extract_from_text(text)


if __name__ == '__main__':
    main()