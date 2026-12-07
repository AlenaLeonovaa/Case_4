import os
import re
import math
import hashlib
from collections import Counter
from typing import List, Dict, Any, Optional, Tuple
# Импортируем модули команды
import utils
import navigation
import analysis


def find_files_windows(pattern: str, path: str, case_sensitive: bool = False) -> List[str]:
    found_files = []

    # Формируем регулярное выражение из wildcard-шаблона (* и ?)
    # Экранируем спецсимволы, затем заменяем * на .* и ? на .
    regex_pattern = re.escape(pattern).replace(r'\*', '.*').replace(r'\?', '.')
    flags = 0 if case_sensitive else re.IGNORECASE
    regex = re.compile(f"^{regex_pattern}$", flags)

    # Используем рекурсивный обход через функцию инженера
    # или стандартный os.walk, так как это поиск.
    # Используем рекурсивный обход через функцию инженера навигации
    all_files = navigation.list_directory(path, recursive=True)

    for file_path in all_files:
        # Берем имя файла для проверки на соответствие маске
        file_name = os.path.basename(file_path)
        if regex.match(file_name):
            found_files.append(file_path)

    # Используем функцию аналитика для отслеживания прогресса
    analysis.count_files(path)
    return found_files


def find_by_windows_extension(extensions: List[str], path: str) -> List[str]:
    found_files = []

    # Автоматически добавляем точку, если ее нет
    clean_extensions = []
    for ext in extensions:
        if not ext.startswith('.'):
            clean_extensions.append('.' + ext.lower())
        else:
            clean_extensions.append(ext.lower())

    # Вызываем функцию аналитика для оптимизации
    # Она соберет статистику по типам, но нам нужны сами файлы
    analysis.analyze_windows_file_types(path)

    # Получаем файлы через навигатор
    all_files = navigation.list_directory(path, recursive=True)

    for file_path in all_files:
        _, ext = os.path.splitext(file_path)  # Берем расширение из полного пути
        if ext.lower() in clean_extensions:
            found_files.append(file_path)

    return found_files


def find_large_files_windows(min_size_mb: float, path: str) -> List[Dict[str, Any]]:
    large_files = []
    min_size_bytes = min_size_mb * 1024 * 1024

    all_files = navigation.list_directory(path, recursive=True)

    for file_path in all_files:
        try:
            # Получаем размер через аналитика
            file_size = os.path.getsize(file_path)
            if file_size >= min_size_bytes:
                large_files.append({
                    'path': file_path,
                    'size_mb': round(file_size / (1024 * 1024), 2),
                    'type': os.path.splitext(file_path)[1]
                })
        except OSError:
            continue

    return large_files


def find_windows_system_files(path: str) -> List[str]:
    system_files = []
    system_extensions = ['.exe', '.dll', '.sys']

    # Используем функцию навигации для получения спецпапок
    special_folders = navigation.get_windows_special_folders()

    # Ищем в переданной папке и в системных папках
    target_paths = [path]
    if 'Windows' in special_folders:
        target_paths.append(special_folders['Windows'])

    for target_path in target_paths:
        # Идем через навигатор
        all_files = navigation.list_directory(target_path, recursive=True)
        for file_path in all_files:
            _, ext = os.path.splitext(file_path)
            if ext.lower() in system_extensions:
                system_files.append(file_path)

    return system_files


def format_windows_search_results(results: List[Any], search_type: str) -> None:
    if not results:
        print("Ничего не найдено.")
        return

    print(f"\n--- Результаты поиска: {search_type} ---")

    if search_type == "large_files":
        for res in results:
            # Используем format_size из utils
            size_str = utils.format_size(int(res['size_mb'] * 1024 * 1024))
            print(f"Путь: {res['path']} | Размер: {size_str} | Тип: {res['type']}")

    elif search_type == "attributes":
        # Используем get_windows_file_attributes_stats из analysis
        stats = analysis.get_windows_file_attributes_stats(results[0] if results else "")
        print(f"Статистика атрибутов: {stats}")
        for file_path in results:
            print(f"Файл: {file_path}")

    else:
        for item in results:
            attrs = analysis.get_windows_file_attributes_stats(item)
            print(f"- {item} | Атрибуты: {attrs}")

def search_menu_handler(current_path: str) -> bool:
    print("\n=== МЕНЮ ПОИСКА ===")
    print("1. Поиск по маске (например, *.txt)")
    print("2. Поиск по расширениям (например, exe, dll)")
    print("3. Поиск крупных файлов")
    print("4. Поиск системных файлов")
    print("0. Вернуться назад")

    choice = input("Выберите действие: ")

    # Используем match case
    match choice:
        case "1":
            pattern = input("Введите маску: ")
            res = find_files_windows(pattern, current_path)
            format_windows_search_results(res, "mask")
        case "2":
            exts = input("Введите расширения через запятую: ").split(',')
            res = find_by_windows_extension(exts, current_path)
            format_windows_search_results(res, "extensions")
        case "3":
            try:
                size_mb = float(input("Введите минимальный размер в МБ: "))
                res = find_large_files_windows(size_mb, current_path)
                format_windows_search_results(res, "large_files")
            except ValueError:
                print("Ошибка: введите число.")
        case "4":
            res = find_windows_system_files(current_path)
            format_windows_search_results(res, "system_files")
        case "0":
            return False
        case _:
            print("Неверный ввод.")

    return True


def recursive_content_search(
        root_path: str,
        search_pattern: str,
        file_extensions: Optional[List[str]] = None,
        content_cache: Optional[Dict[str, List[int]]] = None,
        max_depth: int = 10,
        current_depth: int = 0
) -> List[Tuple[str, List[int]]]:
    if content_cache is None:
        content_cache = {}

    results = []

    # 1. Защита от бесконечной рекурсии
    if current_depth > max_depth:
        return results

    # Создаем regex заранее
    regex = re.compile(search_pattern)

    try:
        with os.scandir(root_path) as entries:
            for entry in entries:
                # Защита от циклов (symlinks)
                if entry.is_symlink():
                    continue

                if entry.is_dir():
                    # Рекурсивный вызов
                    sub_results = recursive_content_search(
                        entry.path, search_pattern, file_extensions,
                        content_cache, max_depth, current_depth + 1
                    )
                    results.extend(sub_results)

                elif entry.is_file():
                    # Фильтрация по расширениям
                    if file_extensions:
                        _, ext = os.path.splitext(entry.name)
                        if ext.lower() not in [e.lower() for e in file_extensions]:
                            continue

                    # Кэширование
                    if entry.path in content_cache:
                        line_numbers = content_cache[entry.path]
                    else:
                        line_numbers = []
                        # Построчное чтение (оптимизация)
                        try:
                            with open(entry.path, 'r', encoding='utf-8', errors='ignore') as f:
                                for i, line in enumerate(f, 1):
                                    if regex.search(line):
                                        line_numbers.append(i)
                        except Exception:
                            # Запасной вариант для cp1251
                            try:
                                with open(entry.path, 'r', encoding='cp1251', errors='ignore') as f:
                                    for i, line in enumerate(f, 1):
                                        if regex.search(line):
                                            line_numbers.append(i)
                            except Exception:
                                continue

                        # Сохраняем в кэш номера строк
                        content_cache[entry.path] = line_numbers

                    # Если есть совпадения - добавляем в результаты
                    if line_numbers:
                        results.append((entry.path, line_numbers))

    except PermissionError:
        pass

    return results


def smart_recursive_search(
        root_path: str,
        query: str,
        search_context: Optional[Dict] = None,
        relevance_threshold: float = 0.5,
        max_depth: int = 10,
        current_depth: int = 0,
        cache: Optional[Dict] = None
) -> List[Tuple[str, float]]:
    if cache is None:
        cache = {}
    if search_context is None:
        search_context = {}

    if current_depth > max_depth:
        return []

    # 1. Кэширование
    cache_key = f"{root_path}_{query}"
    if cache_key in cache:
        return cache[cache_key]

    results = []
    all_files = []
    doc_counts = Counter()

    # Сбор файлов для TF-IDF
    try:
        with os.scandir(root_path) as entries:
            for entry in entries:
                if entry.is_symlink():
                    continue
                if entry.is_dir():
                    results.extend(smart_recursive_search(
                        entry.path, query, search_context, relevance_threshold,
                        max_depth, current_depth + 1, cache
                    ))
                elif entry.is_file():
                    all_files.append(entry.name)
                    for word in entry.name.lower().split():
                        doc_counts[word] += 1
    except PermissionError:
        pass

    # 2. TF-IDF оценка
    total_docs = len(all_files)
    query_words = query.lower().split()

    for file_name in all_files:
        score = 0.0
        file_words = file_name.lower().split()

        for word in query_words:
            # TF (Term Frequency)
            tf = file_words.count(word) / len(file_words) if file_words else 0
            # IDF (Inverse Document Frequency)
            idf = math.log((total_docs + 1) / (doc_counts[word] + 1)) + 1
            score += tf * idf

        # 3. Нормализация и порог
        if score >= relevance_threshold:
            results.append((os.path.join(root_path, file_name), score))

    # 4. Сортировка по релевантности
    results.sort(key=lambda x: x[1], reverse=True)

    # 5. Сохранение в кэш
    cache[cache_key] = results
    return results


def recursive_security_scan(
        root_path: str,
        security_rules: Dict,
        scan_context: Optional[Dict] = None,
        max_depth: int = 10,
        current_depth: int = 0
) -> Dict[str, List[Dict]]:
    if scan_context is None:
        scan_context = {'visited': set(), 'trusted_paths': set()}

    report = {'threats': [], 'suspicious': [], 'info': []}

    if current_depth > max_depth:
        return report

    try:
        with os.scandir(root_path) as entries:
            for entry in entries:
                if entry.is_symlink():
                    continue

                if entry.is_dir():
                    sub_report = recursive_security_scan(
                        entry.path, security_rules, scan_context,
                        max_depth, current_depth + 1
                    )
                    for key in report:
                        report[key].extend(sub_report[key])

                elif entry.is_file():
                    path = entry.path

                    # 1. Проверка на скрытые файлы
                    if entry.name.startswith('.'):
                        report['info'].append({'path': path, 'reason': 'Hidden file'})

                    # 2. Проверка исполняемых файлов
                    if entry.name.lower().endswith(('.exe', '.dll', '.bat')):
                        # Проверка нетипичных мест
                        if 'Downloads' in path or 'Temp' in path:
                            report['threats'].append({'path': path, 'reason': 'Executable in unusual location'})

                        # 3. Хеширование
                        try:
                            hasher = hashlib.md5()
                            with open(path, 'rb') as f:
                                for chunk in iter(lambda: f.read(4096), b''):
                                    hasher.update(chunk)
                            file_hash = hasher.hexdigest()

                            # Проверка в правилах безопасности
                            if file_hash in security_rules.get('bad_hashes', []):
                                report['threats'].append({'path': path, 'reason': 'Malicious hash'})
                            else:
                                report['suspicious'].append({'path': path, 'hash': file_hash})
                        except PermissionError:
                            report['suspicious'].append({'path': path, 'reason': 'Permission denied'})
    except PermissionError:
        pass

    return report