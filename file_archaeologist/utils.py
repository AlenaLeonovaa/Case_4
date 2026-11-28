from __future__ import annotations

import os
import platform
import stat
from pathlib import Path
from typing import List, Tuple, Union

try:
    import ctypes
    HAS_CTYPES = True
except ImportError:  # pragma: no cover - ctypes is stdlib, but be safe
    HAS_CTYPES = False

PathString = Union[str, Path]

# Windows-specific constants.
FORBIDDEN_CHARS = set('/:*?"<>|')
MAX_PATH_LENGTH = 260

# Windows file attribute flags.
FILE_ATTRIBUTE_READONLY = 0x1
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_DIRECTORY = 0x10
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF


def is_windows_os():
    return platform.system() == "Windows"


def get_windows_attributes(path):
    try:
        return os.stat(path).st_file_attributes
    except (OSError, AttributeError):
        pass

    if HAS_CTYPES and is_windows_os():
        try:
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs == INVALID_FILE_ATTRIBUTES:
                return INVALID_FILE_ATTRIBUTES
            return attrs
        except (OSError, AttributeError):
            pass

    return INVALID_FILE_ATTRIBUTES


def validate_segment(segment):
    for ch in segment:
        if ch in FORBIDDEN_CHARS:
            return f"forbidden character {ch!r} in segment {segment!r}"
    if segment.endswith(" ") or segment.endswith("."):
        return f"segment {segment!r} ends with a space or dot"
    return None


def validate_windows_path(path):
    if not isinstance(path, (str, Path)):
        return False, f"path must be str or Path, got {type(path).__name__}"

    raw = str(path)
    if not raw.strip():
        return False, "path is empty"

    if len(raw) > MAX_PATH_LENGTH:
        return False, (
            f"path length {len(raw)} exceeds the {MAX_PATH_LENGTH}-character "
            "limit (long paths are not supported at stage I)"
        )

    normalized = raw.replace("/", "\\")
    drive, remainder = os.path.splitdrive(normalized)

    if drive and not (len(drive) == 2 and drive[1] == ":"):
        return False, f"invalid drive prefix {drive!r}"

    if drive and not drive[0].isalpha():
        return False, f"invalid drive letter in {drive!r}"

    body = remainder if drive else normalized
    for segment in body.split("\\"):
        if segment == "":
            continue
        err = validate_segment(segment)
        if err:
            return False, err

    return True, ""


def format_size(size_bytes):
    if size_bytes < 0:
        return "0 B"
    if size_bytes < 1024:
        return f"{size_bytes} B"

    value = float(size_bytes)
    for unit in ("KB", "MB", "GB", "TB", "PB"):
        value /= 1024.0
        if value < 1024.0:
            return f"{value:.1f} {unit}"
    return f"{value:.1f} EB"


def get_parent_path(path):
    raw = str(path)
    if not raw:
        return "."

    normalized = os.path.normpath(raw)
    parent = os.path.dirname(normalized)

    if parent == "":
        return "."
    return parent


def safe_windows_listdir(path):
    try:
        return os.listdir(path)
    except (PermissionError, FileNotFoundError, OSError):
        return []


def is_hidden_windows_file(path):
    attrs = get_windows_attributes(path)
    if attrs == INVALID_FILE_ATTRIBUTES:
        return False
    return bool(attrs & FILE_ATTRIBUTE_HIDDEN)


MAX_RECURSION_DEPTH = 50


def _validate_root(root):
    """Check a drive root such as 'C:\\' or a bare drive 'C:'."""
    drive, _ = os.path.splitdrive(root)
    if not drive:
        return True, ""
    if len(drive) != 2 or drive[1] != ":":
        return False, f"invalid drive prefix {drive!r}"
    if not drive[0].isalpha():
        return False, f"invalid drive letter in {drive!r}"
    return True, ""


def validate_windows_path_recursive(path, depth=0, _problems=None):
    """Recursively validate a path and all its parent directories."""
    if _problems is None:
        _problems = []

    if depth > MAX_RECURSION_DEPTH:
        _problems.append("max recursion depth exceeded")
        return False, _problems

    raw = str(path)
    if not raw:
        _problems.append("empty path")
        return False, _problems

    parent = get_parent_path(raw)
    if parent == raw:
        # Reached the drive root (e.g. "C:\\").
        ok, reason = _validate_root(raw)
        if not ok:
            _problems.append(f"{raw}: {reason}")
        return (len(_problems) == 0), _problems

    segment = os.path.basename(raw.rstrip("\\"))
    if segment:
        err = validate_segment(segment)
        if err:
            _problems.append(f"{raw}: {err}")

    return validate_windows_path_recursive(parent, depth + 1, _problems)

def collect_windows_metadata_recursive(path, max_depth=10, _depth=0, _visited=None):
    """Recursively collect metadata for a directory tree."""
    if _visited is None:
        _visited = set()

    real = os.path.realpath(str(path))
    if real in _visited:
        return {
            "name": os.path.basename(str(path)),
            "path": str(path),
            "type": "cycle",
        }
    _visited.add(real)

    node = {
        "name": os.path.basename(str(path)) or str(path),
        "path": str(path),
        "type": "directory",
        "files": 0,
        "dirs": 0,
        "size": 0,
        "attributes": {"hidden": 0, "system": 0, "readonly": 0},
        "extensions": {},
        "children": [],
    }

    if _depth >= max_depth:
        return node

    for name in safe_windows_listdir(path):
        child = os.path.join(str(path), name)
        try:
            st = os.stat(child)
        except (OSError, PermissionError):
            continue

        if os.path.isdir(child) and not os.path.islink(child):
            subtree = collect_windows_metadata_recursive(
                child, max_depth, _depth + 1, _visited
            )
            node["dirs"] += 1 + subtree.get("dirs", 0)
            node["files"] += subtree.get("files", 0)
            node["size"] += subtree.get("size", 0)

            for ext, cnt in subtree.get("extensions", {}).items():
                node["extensions"][ext] = node["extensions"].get(ext, 0) + cnt

            for key in node["attributes"]:
                node["attributes"][key] += subtree.get("attributes", {}).get(key, 0)

            node["children"].append(subtree)
        else:
            node["files"] += 1
            node["size"] += st.st_size

            ext = os.path.splitext(name)[1].lower() or "<none>"
            node["extensions"][ext] = node["extensions"].get(ext, 0) + 1

            attrs = get_windows_attributes(child)
            if attrs != INVALID_FILE_ATTRIBUTES:
                if attrs & FILE_ATTRIBUTE_HIDDEN:
                    node["attributes"]["hidden"] += 1
                if attrs & FILE_ATTRIBUTE_SYSTEM:
                    node["attributes"]["system"] += 1
                if attrs & FILE_ATTRIBUTE_READONLY:
                    node["attributes"]["readonly"] += 1

    return node

LONG_PATH_PREFIX = "\\\\?\\"
LONG_PATH_UNC_PREFIX = "\\\\?\\UNC\\"


def resolve_long_paths_recursive(path, prefix=LONG_PATH_PREFIX, _depth=0):
    """Recursively convert long Windows paths to the \\\\?\\ extended form."""
    if _depth > MAX_RECURSION_DEPTH:
        return str(path)

    raw = str(path)
    if not raw:
        return raw

    # Already extended -- nothing to do.
    if raw.startswith(LONG_PATH_PREFIX):
        return raw

    if len(raw) <= MAX_PATH_LENGTH:
        return raw

    # UNC path: \\server\share\... -> \\?\UNC\server\share\...
    if raw.startswith("\\\\"):
        return LONG_PATH_UNC_PREFIX + raw.lstrip("\\")

    # Local absolute path: C:\... -> \\?\C:\...
    if len(raw) >= 2 and raw[1] == ":":
        return prefix + raw

    # Relative long path -- resolve the parent first, then append the name.
    parent = get_parent_path(raw)
    resolved_parent = resolve_long_paths_recursive(parent, prefix, _depth + 1)
    name = os.path.basename(raw.rstrip("\\"))
    if resolved_parent.endswith("\\"):
        return resolved_parent + name
    return resolved_parent + "\\" + name
