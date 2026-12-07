import os
import hashlib
from datetime import datetime, timedelta
from typing import Tuple, Dict, List, Set, Callable, Any

import navigation
import utils


def count_files(path: str) -> Tuple[bool, int]:
    """Recursively count files in a Windows directory."""

    visited = set()

    def count_recursive(current_path):
        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return True, 0

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return False, 0

        count = 0

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "file":
                count += 1

            elif item["type"] == "dir":
                sub_success, sub_count = count_recursive(full_path)

                if not sub_success:
                    return False, 0

                count += sub_count

        return True, count

    return count_recursive(path)


def count_bytes(path: str) -> Tuple[bool, int]:
    """Recursively calculate the total file size in a Windows directory."""

    visited = set()

    def count_recursive(current_path):
        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return True, 0

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return False, 0

        total_size = 0

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "file":
                total_size += item["size"]

            elif item["type"] == "dir":
                sub_success, sub_size = count_recursive(full_path)

                if not sub_success:
                    return False, 0

                total_size += sub_size

        return True, total_size

    return count_recursive(path)


def analyze_windows_file_types(path: str) -> Tuple[bool, Dict[str, Dict[str, int]]]:
    """Recursively analyze files by their extensions."""

    visited = set()

    def analyze_recursive(current_path):
        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return True, {}

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return False, {}

        stats = {}

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "file":
                extension = os.path.splitext(item["name"])[1].lower()

                if not extension:
                    extension = "[no extension]"

                if extension not in stats:
                    stats[extension] = {
                        "count": 0,
                        "size": 0
                    }

                stats[extension]["count"] += 1
                stats[extension]["size"] += item["size"]

            elif item["type"] == "dir":
                sub_success, sub_stats = analyze_recursive(full_path)

                if not sub_success:
                    return False, {}

                for extension, data in sub_stats.items():
                    if extension not in stats:
                        stats[extension] = {
                            "count": 0,
                            "size": 0
                        }

                    stats[extension]["count"] += data["count"]
                    stats[extension]["size"] += data["size"]

        return True, stats

    return analyze_recursive(path)


def get_windows_file_attributes_stats(path: str) -> Tuple[bool, Dict[str, int]]:
    """Recursively count files with Windows attributes."""

    visited = set()

    def empty_stats():
        return {
            "hidden": 0,
            "system": 0,
            "readonly": 0
        }

    def analyze_recursive(current_path):
        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return True, empty_stats()

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return False, {}

        stats = empty_stats()

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if item["type"] == "file":
                if attrs & utils.FILE_ATTRIBUTE_HIDDEN:
                    stats["hidden"] += 1

                if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                    stats["system"] += 1

                if attrs & utils.FILE_ATTRIBUTE_READONLY:
                    stats["readonly"] += 1

            elif item["type"] == "dir":
                sub_success, sub_stats = analyze_recursive(full_path)

                if not sub_success:
                    return False, {}

                for attribute in stats:
                    stats[attribute] += sub_stats[attribute]

        return True, stats

    return analyze_recursive(path)


def show_windows_directory_stats(path: str) -> None:
    """Display general Windows directory statistics."""

    files_success, files_count = count_files(path)

    bytes_success, total_bytes = count_bytes(path)

    types_success, file_types = analyze_windows_file_types(path)

    attrs_success, attributes = get_windows_file_attributes_stats(path)

    if not all([
        files_success,
        bytes_success,
        types_success,
        attrs_success
    ]):
        print("Error: failed to get directory statistics.")
        return

    print("\nDIRECTORY STATISTICS")
    print(f"Path: {path}")

    print(f"\nNumber of files: {files_count}")
    print(f"Total size: {utils.format_size(total_bytes)}")

    print("\nFile types:")

    if not file_types:
        print("No files found.")
    else:
        for extension, data in sorted(file_types.items()):
            print(
                f"{extension}: "
                f"{data['count']} files, "
                f"{utils.format_size(data['size'])}"
            )

    print("\nFile attributes:")
    print(f"Hidden: {attributes['hidden']}")
    print(f"System: {attributes['system']}")
    print(f"Read-only: {attributes['readonly']}")


def find_duplicate_files_recursive(
    path: str,
    checksum_func: Callable = None,
    visited: Set[str] = None
) -> Dict[str, List[str]]:
    """Recursively find duplicate files by their content."""

    if visited is None:
        visited = set()

    def calculate_checksum(file_path):
        hasher = hashlib.sha256()

        with open(file_path, "rb") as file:
            while True:
                block = file.read(65536)

                if not block:
                    break

                hasher.update(block)

        return hasher.hexdigest()

    if checksum_func is None:
        checksum_func = calculate_checksum

    hashes = {}

    def search_recursive(current_path):
        real_path = os.path.normcase(
            os.path.realpath(current_path)
        )

        if real_path in visited:
            return

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return

        for item in items:
            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "file":
                file_real_path = os.path.normcase(
                    os.path.realpath(full_path)
                )

                if file_real_path in visited:
                    continue

                try:
                    file_hash = checksum_func(full_path)
                except OSError:
                    continue

                visited.add(file_real_path)

                if file_hash not in hashes:
                    hashes[file_hash] = []

                hashes[file_hash].append(full_path)

            elif item["type"] == "dir":
                search_recursive(full_path)

    search_recursive(path)

    duplicates = {}

    for file_hash, paths in hashes.items():
        if len(paths) > 1:
            duplicates[file_hash] = paths

    return duplicates


def analyze_file_dependencies_recursive(
    root_path: str,
    target_extensions: List[str] = None,
    dependency_tree: Dict[str, List[str]] = None
) -> Dict[str, Any]:
    """Recursively analyze dependencies between files."""

    if target_extensions is None:
        target_extensions = [".cpp", ".h", ".hpp", ".c"]

    if dependency_tree is None:
        dependency_tree = {}

    root_path = os.path.normcase(os.path.realpath(root_path))

    visited = set()
    files = set()

    def collect_files(current_path):

        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return

        for item in items:

            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "dir":
                collect_files(full_path)

            elif item["type"] == "file":

                extension = os.path.splitext(item["name"])[1].lower()

                if extension in target_extensions:
                    files.add(os.path.normcase(os.path.realpath(full_path)))

    collect_files(root_path)

    # Analyze the contents of the collected files

    for file_path in sorted(files):

        dependency_tree[file_path] = []

        try:
            with open(file_path, "r", encoding="utf-8-sig",
                      errors="replace") as file:

                for line in file:

                    line = line.strip()

                    if not line.startswith("#"):
                        continue

                    line = line[1:].strip()

                    if not line.startswith("include"):
                        continue

                    line = line[7:].strip()

                    if line.startswith('"'):
                        end = line.find('"', 1)

                    elif line.startswith("<"):
                        end = line.find(">", 1)

                    else:
                        continue

                    if end == -1:
                        continue

                    name = line[1:end]

                    folder = os.path.dirname(file_path)

                    dependency = os.path.normcase(
                        os.path.realpath(os.path.join(folder, name))
                    )

                    if dependency not in files:
                        dependency = os.path.normcase(
                            os.path.realpath(os.path.join(root_path, name))
                        )

                    if dependency in files and dependency not in dependency_tree[file_path]:
                        dependency_tree[file_path].append(dependency)

        except OSError:
            continue

    # Detect cycles and build the dependency tree

    cycles = []
    lines = []
    active = []
    processed = set()

    def show_branch(file_path, level):

        name = os.path.relpath(file_path, root_path)
        indent = "    " * level

        if file_path in active:

            start = active.index(file_path)
            cycles.append(active[start:] + [file_path])

            lines.append(indent + name + " [cycle]")
            return

        if file_path in processed:
            lines.append(indent + name + " [already shown]")
            return

        lines.append(indent + name)

        active.append(file_path)

        for dependency in dependency_tree.get(file_path, []):
            show_branch(dependency, level + 1)

        active.pop()
        processed.add(file_path)

    referenced = set()

    for dependencies in dependency_tree.values():
        for dependency in dependencies:
            referenced.add(dependency)

    for file_path in dependency_tree:
        if file_path not in referenced:
            show_branch(file_path, 0)

    for file_path in dependency_tree:
        if file_path not in processed:
            show_branch(file_path, 0)

    return {
        "dependency_tree": dependency_tree,
        "cycles": cycles,
        "visualization": "\n".join(lines)
    }


def predict_storage_growth_recursive(
    path: str,
    days_back: int = 30,
    growth_data: Dict[str, List] = None
) -> Dict[str, float]:
    """Recursively predict storage growth."""

    if days_back < 1:
        raise ValueError("The number of days must be positive")

    if growth_data is None:
        growth_data = {}

    today = datetime.now().date()
    start_date = today - timedelta(days=days_back - 1)

    visited = set()
    rates = {}

    # Linear regression function

    def linear_regression(sizes):

        n = len(sizes)

        mean_x = (n - 1) / 2
        mean_y = sum(sizes) / n

        numerator = 0
        denominator = 0

        for i in range(n):
            numerator += (i - mean_x) * (sizes[i] - mean_y)
            denominator += (i - mean_x) ** 2

        if denominator == 0:
            return 0.0

        return numerator / denominator

    # Smooth weekly fluctuations

    def smooth_weekly(sizes):

        smoothed = []

        for i in range(6, len(sizes)):
            week = sizes[i - 6:i + 1]
            smoothed.append(sum(week) / 7)

        return smoothed

    # Recursive data collection

    def collect_growth(current_path):

        real_path = os.path.normcase(os.path.realpath(current_path))

        if real_path in visited:
            return None

        visited.add(real_path)

        success, items = navigation.list_directory(current_path)

        if not success:
            return None

        daily_sizes = [0] * (days_back + 1)

        for item in items:

            full_path = os.path.join(current_path, item["name"])

            if os.path.islink(full_path):
                continue

            if hasattr(os.path, "isjunction") and os.path.isjunction(full_path):
                continue

            attrs = utils.get_windows_attributes(full_path)

            if attrs == utils.INVALID_FILE_ATTRIBUTES:
                continue

            if attrs & utils.FILE_ATTRIBUTE_SYSTEM:
                continue

            if item["type"] == "file":

                modified = datetime.strptime(
                    item["modified"], "%Y-%m-%d %H:%M"
                ).date()

                if modified < start_date:
                    daily_sizes[0] += item["size"]

                elif modified <= today:
                    day = (modified - start_date).days + 1
                    daily_sizes[day] += item["size"]

            elif item["type"] == "dir":

                sub_sizes = collect_growth(full_path)

                if sub_sizes is not None:

                    for i in range(days_back + 1):
                        daily_sizes[i] += sub_sizes[i]

        # Calculate the cumulative file size

        sizes = []
        total = 0

        for size in daily_sizes:
            total += size
            sizes.append(total / (1024 ** 2))

        growth_data[real_path] = sizes

        # Smooth weekly fluctuations

        if days_back >= 14:
            trend_sizes = smooth_weekly(sizes)
        else:
            trend_sizes = sizes

        # Calculate the growth rate

        rates[real_path] = linear_regression(trend_sizes)

        return daily_sizes

    collect_growth(path)

    # Sort directories by growth rate

    ranked = []

    for folder, rate in rates.items():
        ranked.append((rate, folder))

    ranked.sort(reverse=True)

    result = {}

    for rate, folder in ranked:
        result[folder] = rate

    return result
