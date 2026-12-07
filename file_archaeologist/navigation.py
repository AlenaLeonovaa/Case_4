import fnmatch
import os
import stat
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple, Union

import utils

PathString = Union[str, Path]


def get_current_drive() -> str:
    """Получение текущего диска Windows."""
    if not utils.is_windows_os():
        return ""

    cwd = os.getcwd()
    drive, _ = os.path.splitdrive(cwd)

    return drive


def list_available_drives() -> List[str]:
    """Получение списка доступных дисков Windows."""
    if not utils.is_windows_os():
        return []

    drives = []

    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = f"{letter}:\\"

        if os.path.exists(drive):
            drives.append(f"{letter}:")

    return drives


def list_directory(path: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """Отображение содержимого каталога в Windows."""
    if not utils.is_windows_os():
        return False, []

    if not os.path.isdir(path):
        return False, []

    items = utils.safe_windows_listdir(path)
    result = []

    for name in items:
        full_path = os.path.join(path, name)

        try:
            file_info = os.stat(full_path)
            is_dir = os.path.isdir(full_path)

            mod_time = datetime.fromtimestamp(
                file_info.st_mtime
            ).strftime("%Y-%m-%d %H:%M")

            result.append({
                "name": name,
                "type": "dir" if is_dir else "file",
                "size": 0 if is_dir else file_info.st_size,
                "modified": mod_time,
                "hidden": utils.is_hidden_windows_file(full_path)
            })

        except OSError:
            continue

    return True, result


def format_directory_output(items: List[Dict[str, Any]]) -> None:
    """Форматированный вывод содержимого каталога Windows."""
    if not items:
        print("  (пусто)")
        return

    print(
        f"{'Тип':<7} {'Размер':<10} "
        f"{'Дата изменения':<18} {'Имя'}"
    )
    print("-" * 65)

    for item in items:
        type_str = "[DIR]" if item["type"] == "dir" else "[FILE]"

        if item["type"] == "dir":
            size_str = "<DIR>"
        else:
            size_str = utils.format_size(item["size"])

        name = item["name"]

        if item["hidden"]:
            name += " [HIDDEN]"

        print(
            f"{type_str:<7} {size_str:<10} "
            f"{item['modified']:<18} {name}"
        )


def move_up(current_path: str) -> str:
    """Переход в родительский каталог Windows."""
    if not utils.is_windows_os():
        return current_path

    parent = utils.get_parent_path(current_path)

    is_valid, error_msg = utils.validate_windows_path(parent)

    if is_valid and os.path.isdir(parent):
        return parent

    if not is_valid:
        print(f"Ошибка перехода: {error_msg}")

    return current_path


def move_down(current_path: str, target_dir: str) -> Tuple[bool, str]:
    """Переход в указанный подкаталог Windows."""
    if not utils.is_windows_os():
        return False, current_path

    if not target_dir or target_dir in (".", ".."):
        return False, current_path

    if "\\" in target_dir or "/" in target_dir:
        return False, current_path

    error = utils.validate_segment(target_dir)

    if error:
        return False, current_path

    new_path = os.path.join(current_path, target_dir)

    is_valid, error_msg = utils.validate_windows_path(new_path)

    if not is_valid:
        print(f"Ошибка пути: {error_msg}")
        return False, current_path

    if not os.path.isdir(new_path):
        return False, current_path

    return True, new_path


def get_windows_special_folders() -> Dict[str, str]:
    """Получение путей к специальным папкам Windows."""
    if not utils.is_windows_os():
        return {}

    user_profile = os.environ.get("USERPROFILE")

    if not user_profile:
        return {}

    folders = {
        "Desktop": os.path.join(user_profile, "Desktop"),
        "Documents": os.path.join(user_profile, "Documents"),
        "Downloads": os.path.join(user_profile, "Downloads")
    }

    return folders


def _is_system_folder(path: str) -> bool:
    """Проверка принадлежности к системному каталогу."""
    system_folders = [
        os.environ.get("SystemRoot", r"C:\Windows"),
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramData", r"C:\ProgramData"),
    ]

    path = os.path.realpath(path)
    path = os.path.normcase(path)

    for folder in system_folders:
        folder = os.path.realpath(folder)
        folder = os.path.normcase(folder)

        try:
            if os.path.commonpath([path, folder]) == folder:
                return True
        except ValueError:
            continue

    return False


def _is_link_or_junction(entry: os.DirEntry) -> bool:
    """Проверка ссылки или точки повторной обработки Windows."""
    if entry.is_symlink():
        return True

    attributes = entry.stat(
        follow_symlinks=False
    ).st_file_attributes

    if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return True

    return False


def build_windows_tree_recursive(
    path: PathString,
    depth: int = 0,
    max_depth: int = 5
) -> Dict[str, Any]:
    """Рекурсивное построение дерева каталогов Windows."""
    path = str(path)
    name = os.path.basename(os.path.normpath(path))

    if not name:
        name = path

    tree = {
        "name": name,
        "type": "directory",
        "children": []
    }

    if not utils.is_windows_os():
        tree["error"] = "Windows required"
        return tree

    if not os.path.isdir(path):
        tree["error"] = "Invalid directory"
        return tree

    if _is_system_folder(path):
        tree["skipped"] = True
        return tree

    max_depth = min(max_depth, utils.MAX_RECURSION_DEPTH)

    if depth >= max_depth:
        return tree

    try:
        with os.scandir(path) as entries:
            for entry in entries:
                try:
                    if _is_link_or_junction(entry):
                        continue

                    if entry.is_dir(follow_symlinks=False):
                        if _is_system_folder(entry.path):
                            continue

                        child_tree = build_windows_tree_recursive(
                            entry.path,
                            depth + 1,
                            max_depth
                        )

                        tree["children"].append(child_tree)

                    elif entry.is_file(follow_symlinks=False):
                        tree["children"].append({
                            "name": entry.name,
                            "type": "file"
                        })

                except OSError:
                    continue

    except OSError:
        tree["error"] = "Cannot read directory"

    return tree


def format_tree_output(
    tree: Dict[str, Any],
    level: int = 0
) -> None:
    """Рекурсивный вывод дерева каталогов."""
    indent = "    " * level

    if tree["type"] == "directory":
        print(indent + "[DIR] " + tree["name"])
    else:
        print(indent + "[FILE] " + tree["name"])

    if "error" in tree:
        print(indent + "    " + tree["error"])

    if tree.get("skipped"):
        print(indent + "    System directory skipped")

    for child in tree.get("children", []):
        format_tree_output(child, level + 1)


def recursive_path_explorer(
    start_path: str,
    history: Optional[List[str]] = None,
    max_depth: int = 5
) -> Generator[Tuple[str, List[str]], None, None]:
    """Рекурсивный обход папок с историей посещений."""
    if not utils.is_windows_os():
        return

    if not os.path.isdir(start_path):
        return

    if _is_system_folder(start_path):
        return

    if history is None:
        history = []

    visited = set()
    max_depth = min(max_depth, utils.MAX_RECURSION_DEPTH)

    def explore(
        path: str,
        depth: int
    ) -> Generator[Tuple[str, List[str]], None, None]:
        real_path = os.path.realpath(path)
        real_path = os.path.normcase(real_path)

        if real_path in visited:
            return

        visited.add(real_path)
        history.append(path)

        yield path, history.copy()

        if depth >= max_depth:
            return

        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    try:
                        if _is_link_or_junction(entry):
                            continue

                        if not entry.is_dir(follow_symlinks=False):
                            continue

                        if _is_system_folder(entry.path):
                            continue

                        for result in explore(entry.path, depth + 1):
                            yield result

                    except OSError:
                        continue

        except OSError:
            return

    for result in explore(start_path, 0):
        yield result


def move_in_history(
    history: List[str],
    position: int,
    step: int
) -> Tuple[int, str]:
    """Переход назад или вперёд по истории посещений."""
    if not history:
        return position, ""

    if position < 0 or position >= len(history):
        return position, ""

    new_position = position + step

    if 0 <= new_position < len(history):
        position = new_position

    return position, history[position]


def analyze_windows_structure_recursive(
    path: str,
    pattern: str = "*",
    level: int = 0,
    max_depth: int = 5
) -> List[Tuple[int, str, str]]:
    """Рекурсивный анализ структуры с фильтрацией файлов."""
    result = []

    if not utils.is_windows_os():
        return result

    if not os.path.isdir(path):
        return result

    max_depth = min(max_depth, utils.MAX_RECURSION_DEPTH)

    def get_type(item_path: str, is_dir: bool) -> str:
        if is_dir:
            item_type = "DIR"
        else:
            item_type = "FILE"

        attributes = utils.get_windows_attributes(item_path)

        if attributes == utils.INVALID_FILE_ATTRIBUTES:
            return item_type

        if attributes & utils.FILE_ATTRIBUTE_SYSTEM:
            return "SYSTEM_" + item_type

        if attributes & utils.FILE_ATTRIBUTE_HIDDEN:
            return "HIDDEN_" + item_type

        return item_type

    def analyze(current_path: str, current_level: int) -> None:
        result.append((
            current_level,
            get_type(current_path, True),
            current_path
        ))

        if current_level - level >= max_depth:
            return

        try:
            with os.scandir(current_path) as entries:
                for entry in entries:
                    try:
                        if _is_link_or_junction(entry):
                            continue

                        if entry.is_dir(follow_symlinks=False):
                            analyze(
                                entry.path,
                                current_level + 1
                            )

                        elif entry.is_file(follow_symlinks=False):
                            if fnmatch.fnmatch(entry.name, pattern):
                                result.append((
                                    current_level + 1,
                                    get_type(entry.path, False),
                                    entry.path
                                ))

                    except OSError:
                        continue

        except OSError:
            return

    analyze(path, level)

    return result


