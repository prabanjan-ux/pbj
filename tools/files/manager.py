"""
PBJ - File and Folder Management
Windows-focused filesystem tools for PBJ's existing Tool Registry / Agent Loop.

Safety defaults:
- Operations are restricted to ALLOWED_ROOTS.
- Existing destinations are never silently overwritten.
- Delete uses the Windows Recycle Bin (send2trash).
- Destructive and bulk operations require confirmed=True.
- Search and organization have configurable depth / file-count limits.

Configure ALLOWED_ROOTS below to include the folders PBJ is allowed to manage.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

try:
    from send2trash import send2trash
except ImportError:
    send2trash = None


# Add other trusted locations here, e.g. Path("D:/Projects").
# By default PBJ can manage files inside the current Windows user's home folder.
ALLOWED_ROOTS = [Path.home().resolve()]

DEFAULT_MAX_RESULTS = 500
DEFAULT_MAX_DEPTH = 12
CHUNK_SIZE = 1024 * 1024


def _result(success: bool, message: str, **data) -> dict:
    return {"success": success, "message": message, **data}


def _allowed_roots() -> list[Path]:
    roots = []
    for root in ALLOWED_ROOTS:
        try:
            roots.append(Path(root).expanduser().resolve())
        except (OSError, RuntimeError):
            continue
    return roots


def _resolve_path(path: str | Path, must_exist: bool = False) -> Path:
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError("A valid file or folder path is required.")

    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        # Relative paths are interpreted from the user's home directory.
        candidate = Path.home() / candidate

    resolved = candidate.resolve(strict=must_exist)

    roots = _allowed_roots()
    if not any(resolved == root or root in resolved.parents for root in roots):
        raise PermissionError(
            f"Access denied: '{resolved}' is outside PBJ's permitted directories."
        )
    return resolved


def _check_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A non-empty name is required.")
    if name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError("Use a single file or folder name, not a path.")
    return name


def _check_not_same_or_inside(source: Path, destination: Path) -> None:
    if source == destination:
        raise ValueError("Source and destination are the same.")
    if source.is_dir() and source in destination.parents:
        raise ValueError("A folder cannot be moved or copied into itself.")


def _iter_files(root: Path, recursive: bool, max_depth: int, max_results: int):
    root_depth = len(root.parts)
    count = 0
    if recursive:
        for current, dirs, files in os.walk(root):
            current_path = Path(current)
            depth = len(current_path.parts) - root_depth
            if depth >= max_depth:
                dirs[:] = []
            for filename in files:
                yield current_path / filename
                count += 1
                if count >= max_results:
                    return
    else:
        try:
            for item in root.iterdir():
                if item.is_file():
                    yield item
                    count += 1
                    if count >= max_results:
                        return
        except PermissionError:
            return


def list_directory(path: str = "~", include_hidden: bool = False) -> dict:
    """List immediate files and folders in a directory."""
    try:
        folder = _resolve_path(path, must_exist=True)
        if not folder.is_dir():
            return _result(False, "The supplied path is not a folder.")

        items = []
        for item in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if not include_hidden and item.name.startswith("."):
                continue
            try:
                stat = item.stat()
                items.append({
                    "name": item.name,
                    "path": str(item),
                    "type": "folder" if item.is_dir() else "file",
                    "size_bytes": None if item.is_dir() else stat.st_size,
                    "modified_time": stat.st_mtime,
                })
            except (OSError, PermissionError):
                items.append({"name": item.name, "path": str(item), "type": "unknown"})
        return _result(True, f"Found {len(items)} items.", path=str(folder), items=items)
    except Exception as exc:
        return _result(False, str(exc))


def get_current_directory() -> dict:
    return _result(True, "User home directory.", path=str(Path.home()))


def read_file(path: str, max_bytes: int = 16384) -> dict:
    try:
        target = _resolve_path(path, must_exist=True)
        if not target.is_file():
            return _result(False, "The supplied path is not a file.")
        if not 1 <= max_bytes <= 65536:
            return _result(False, "max_bytes must be between 1 and 65536.")

        with target.open("rb") as file:
            content = file.read(max_bytes + 1)
        if b"\x00" in content[:4096]:
            return _result(False, "The supplied file is not a text file.")

        truncated = len(content) > max_bytes
        if truncated:
            content = content[:max_bytes]
        text = content.decode("utf-8-sig", errors="replace")
        return _result(
            True,
            "File content read.",
            path=str(target),
            content=text,
            truncated=truncated,
            bytes_read=len(content),
        )
    except (OSError, ValueError, PermissionError) as exc:
        return _result(False, str(exc))


def search_files(
    query: str = "",
    directory: str = "~",
    extension: Optional[str] = None,
    recursive: bool = True,
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_results: int = DEFAULT_MAX_RESULTS,
    min_size_bytes: Optional[int] = None,
    max_size_bytes: Optional[int] = None,
    modified_after: Optional[float] = None,
    modified_before: Optional[float] = None,
    include_folders: bool = False,
) -> dict:
    """Search within one permitted directory by name, extension, size and mtime."""
    try:
        root = _resolve_path(directory, must_exist=True)
        if not root.is_dir():
            return _result(False, "Search location is not a folder.")
        if max_results < 1 or max_depth < 0:
            return _result(False, "max_results must be positive and max_depth cannot be negative.")

        ext = extension.lower() if extension else None
        if ext and not ext.startswith("."):
            ext = "." + ext

        matches = []
        scanned = 0

        def candidate_items():
            if recursive:
                for current, dirs, files in os.walk(root):
                    current_path = Path(current)
                    depth = len(current_path.parts) - len(root.parts)
                    if depth >= max_depth:
                        dirs[:] = []
                    for directory_name in dirs:
                        yield current_path / directory_name
                    for filename in files:
                        yield current_path / filename
            else:
                yield from root.iterdir()

        for item in candidate_items():
            try:
                relative_depth = len(item.relative_to(root).parts)
                if relative_depth > max_depth + (0 if item.is_file() else 0):
                    continue
                if item.is_dir() and not include_folders:
                    continue
                if item.is_file() is False and not (include_folders and item.is_dir()):
                    continue

                scanned += 1
                if query and query.casefold() not in item.name.casefold():
                    continue
                if ext and item.is_file() and item.suffix.lower() != ext:
                    continue
                stat = item.stat()
                if item.is_file():
                    if min_size_bytes is not None and stat.st_size < min_size_bytes:
                        continue
                    if max_size_bytes is not None and stat.st_size > max_size_bytes:
                        continue
                if modified_after is not None and stat.st_mtime < modified_after:
                    continue
                if modified_before is not None and stat.st_mtime > modified_before:
                    continue

                matches.append({
                    "name": item.name,
                    "path": str(item),
                    "type": "folder" if item.is_dir() else "file",
                    "size_bytes": stat.st_size if item.is_file() else None,
                    "modified_time": stat.st_mtime,
                })
                if len(matches) >= max_results:
                    break
            except (OSError, PermissionError, ValueError):
                continue

        return _result(
            True, f"Found {len(matches)} matching item(s).",
            directory=str(root), scanned_count=scanned, matches=matches,
            result_limit_reached=len(matches) >= max_results,
        )
    except Exception as exc:
        return _result(False, str(exc))


def locate_item(
    name: str,
    search_directories: Optional[list[str]] = None,
    extension: Optional[str] = None,
    max_results: int = 30,
) -> dict:
    """Locate files/folders by name in configured directories (or home by default)."""
    try:
        if not name.strip():
            return _result(False, "Provide a file or folder name to search for.")
        roots = search_directories or [str(root) for root in _allowed_roots()]
        all_matches = []
        errors = []
        for root in roots:
            result = search_files(
                query=name, directory=root, extension=extension,
                recursive=True, max_depth=DEFAULT_MAX_DEPTH,
                max_results=max_results,
                include_folders=True,
            )
            if result["success"]:
                all_matches.extend(result["matches"])
            else:
                errors.append({"directory": root, "error": result["message"]})
            if len(all_matches) >= max_results:
                break

        # Exact name matches first, then partial matches.
        all_matches.sort(key=lambda x: (x["name"].casefold() != name.casefold(), x["name"].casefold()))
        return _result(
            True, f"Located {len(all_matches[:max_results])} matching item(s).",
            matches=all_matches[:max_results], searched_directories=roots, errors=errors,
        )
    except Exception as exc:
        return _result(False, str(exc))


def open_file(path: str) -> dict:
    """Open a file with its Windows default application."""
    try:
        target = _resolve_path(path, must_exist=True)
        if not target.is_file():
            return _result(False, "The path is not a file.")
        if os.name != "nt":
            return _result(False, "open_file currently supports Windows only.")
        os.startfile(str(target))
        return _result(True, "File opened with its default application.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def open_file_with(path: str, application: str) -> dict:
    """Open a file with a specified installed application; shell=False."""
    try:
        target = _resolve_path(path, must_exist=True)
        if not target.is_file():
            return _result(False, "The path is not a file.")
        if not application or not application.strip():
            return _result(False, "Specify an application.")
        app_path = shutil.which(application)
        if app_path is None and Path(application).is_file():
            app_path = str(Path(application).resolve())
        if app_path is None:
            return _result(False, f"Application not found: {application}")
        subprocess.Popen([app_path, str(target)], shell=False)
        return _result(True, "File opened with the specified application.",
                       path=str(target), application=app_path)
    except Exception as exc:
        return _result(False, str(exc))


def open_folder(path: str) -> dict:
    try:
        target = _resolve_path(path, must_exist=True)
        if not target.is_dir():
            return _result(False, "The path is not a folder.")
        if os.name != "nt":
            return _result(False, "open_folder currently supports Windows only.")
        os.startfile(str(target))
        return _result(True, "Folder opened in File Explorer.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def reveal_item(path: str) -> dict:
    """Open File Explorer and select a file, or open a folder itself."""
    try:
        target = _resolve_path(path, must_exist=True)
        if os.name != "nt":
            return _result(False, "reveal_item currently supports Windows only.")
        if target.is_dir():
            os.startfile(str(target))
        else:
            subprocess.Popen(["explorer.exe", "/select,", str(target)], shell=False)
        return _result(True, "Opened the item's location in File Explorer.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def create_file(path: str, content: str = "", overwrite: bool = False, confirmed: bool = False) -> dict:
    try:
        target = _resolve_path(path)
        if target.exists():
            if not overwrite:
                return _result(False, "A file or folder already exists at this path.")
            if not confirmed:
                return _result(False, "Confirmation required before overwriting.", requires_confirmation=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return _result(True, "File created successfully.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def create_folder(path: str, exist_ok: bool = False) -> dict:
    try:
        target = _resolve_path(path)
        target.mkdir(parents=True, exist_ok=exist_ok)
        return _result(True, "Folder created successfully.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def create_nested_folders(path: str) -> dict:
    return create_folder(path, exist_ok=True)


def rename_item(path: str, new_name: str, confirmed: bool = False) -> dict:
    try:
        source = _resolve_path(path, must_exist=True)
        safe_name = _check_name(new_name)
        destination = source.with_name(safe_name)
        _resolve_path(destination)
        if destination.exists():
            return _result(False, "An item with the new name already exists.")
        if not confirmed:
            return _result(False, "Confirmation required before renaming.", requires_confirmation=True)
        source.rename(destination)
        return _result(True, "Item renamed successfully.", old_path=str(source), new_path=str(destination))
    except Exception as exc:
        return _result(False, str(exc))


def move_item(source: str, destination: str, confirmed: bool = False) -> dict:
    try:
        src = _resolve_path(source, must_exist=True)
        dest = _resolve_path(destination)
        if dest.exists() and dest.is_dir():
            dest = dest / src.name
            _resolve_path(dest)
        _check_not_same_or_inside(src, dest)
        if dest.exists():
            return _result(False, "Destination already exists; nothing was overwritten.")
        if not confirmed:
            return _result(False, "Confirmation required before moving.", requires_confirmation=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        return _result(True, "Item moved successfully.", source=str(src), destination=str(dest))
    except Exception as exc:
        return _result(False, str(exc))


def copy_item(source: str, destination: str, confirmed: bool = False) -> dict:
    try:
        src = _resolve_path(source, must_exist=True)
        dest = _resolve_path(destination)
        if dest.exists() and dest.is_dir():
            dest = dest / src.name
            _resolve_path(dest)
        _check_not_same_or_inside(src, dest)
        if dest.exists():
            return _result(False, "Destination already exists; nothing was overwritten.")
        if not confirmed:
            return _result(False, "Confirmation required before copying.", requires_confirmation=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dest)
        else:
            shutil.copy2(src, dest)
        return _result(True, "Item copied successfully.", source=str(src), destination=str(dest))
    except Exception as exc:
        return _result(False, str(exc))


def delete_item(path: str, confirmed: bool = False) -> dict:
    """Send a file/folder to the Recycle Bin; never permanently deletes."""
    try:
        target = _resolve_path(path, must_exist=True)
        if not confirmed:
            return _result(False, "Confirmation required before deleting.", requires_confirmation=True)
        if send2trash is None:
            return _result(False, "Install send2trash first: pip install send2trash")
        send2trash(str(target))
        return _result(True, "Item moved to the Recycle Bin.", path=str(target))
    except Exception as exc:
        return _result(False, str(exc))


def get_file_info(path: str) -> dict:
    try:
        target = _resolve_path(path, must_exist=True)
        stat = target.stat()
        return _result(True, "File information retrieved.",
            name=target.name, path=str(target),
            type="folder" if target.is_dir() else "file",
            extension=target.suffix.lower() if target.is_file() else None,
            size_bytes=stat.st_size if target.is_file() else None,
            created_time=stat.st_ctime, modified_time=stat.st_mtime,
            accessed_time=stat.st_atime, is_hidden=target.name.startswith("."))
    except Exception as exc:
        return _result(False, str(exc))


def get_folder_size(path: str, max_files: int = 100000) -> dict:
    try:
        folder = _resolve_path(path, must_exist=True)
        if not folder.is_dir():
            return _result(False, "The path is not a folder.")
        total = 0
        files_count = 0
        for current, _, files in os.walk(folder):
            for filename in files:
                try:
                    total += (Path(current) / filename).stat().st_size
                    files_count += 1
                    if files_count >= max_files:
                        return _result(True, "Folder size calculated up to the configured file limit.",
                                        path=str(folder), size_bytes=total,
                                        files_count=files_count, limit_reached=True)
                except OSError:
                    continue
        return _result(True, "Folder size calculated.", path=str(folder),
                       size_bytes=total, files_count=files_count, limit_reached=False)
    except Exception as exc:
        return _result(False, str(exc))


def find_empty_folders(path: str, max_depth: int = DEFAULT_MAX_DEPTH) -> dict:
    try:
        root = _resolve_path(path, must_exist=True)
        if not root.is_dir():
            return _result(False, "The path is not a folder.")
        empty = []
        for current, dirs, files in os.walk(root):
            current_path = Path(current)
            if len(current_path.parts) - len(root.parts) >= max_depth:
                dirs[:] = []
            if not dirs and not files:
                empty.append(str(current_path))
        return _result(True, f"Found {len(empty)} empty folder(s).", folders=empty)
    except Exception as exc:
        return _result(False, str(exc))


def find_large_files(path: str, min_size_mb: float = 500, max_results: int = 50) -> dict:
    if min_size_mb < 0:
        return _result(False, "min_size_mb cannot be negative.")
    result = search_files(directory=path, recursive=True, max_results=100000)
    if not result["success"]:
        return result
    threshold = int(min_size_mb * 1024 * 1024)
    large = [item for item in result["matches"]
             if item["type"] == "file" and item["size_bytes"] >= threshold]
    large.sort(key=lambda x: x["size_bytes"], reverse=True)
    return _result(True, f"Found {len(large[:max_results])} large file(s).",
                   min_size_mb=min_size_mb, files=large[:max_results])


def find_old_files(path: str, days: int = 180, max_results: int = 100) -> dict:
    if days < 0:
        return _result(False, "days cannot be negative.")
    cutoff = time.time() - days * 86400
    result = search_files(directory=path, recursive=True, max_results=100000,
                          modified_before=cutoff)
    if not result["success"]:
        return result
    return _result(True, f"Found {len(result['matches'][:max_results])} file(s) not modified in {days} days.",
                   days=days, files=result["matches"][:max_results])


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(path: str, max_files: int = 20000) -> dict:
    """Find duplicates by file size first, then SHA-256 hash."""
    try:
        root = _resolve_path(path, must_exist=True)
        if not root.is_dir():
            return _result(False, "The path is not a folder.")
        by_size = {}
        scanned = 0
        for file_path in _iter_files(root, True, DEFAULT_MAX_DEPTH, max_files):
            try:
                size = file_path.stat().st_size
                by_size.setdefault(size, []).append(file_path)
                scanned += 1
            except OSError:
                continue

        groups = []
        for size, paths in by_size.items():
            if len(paths) < 2:
                continue
            by_hash = {}
            for file_path in paths:
                try:
                    by_hash.setdefault(_file_hash(file_path), []).append(str(file_path))
                except OSError:
                    continue
            for digest, duplicates in by_hash.items():
                if len(duplicates) > 1:
                    groups.append({"sha256": digest, "size_bytes": size, "paths": duplicates})
        return _result(True, f"Found {len(groups)} duplicate group(s).",
                       duplicate_groups=groups, files_scanned=scanned)
    except Exception as exc:
        return _result(False, str(exc))


def organize_directory(
    path: str,
    mode: str = "extension",
    confirmed: bool = False,
    preview_only: bool = True,
    max_files: int = 500,
) -> dict:
    """
    Organize immediate files into subfolders.
    mode='extension' -> PDF, PNG, PY, etc.
    mode='category'  -> Documents, Images, Videos, Audio, Archives, Other.
    Preview by default. Execution requires confirmed=True and preview_only=False.
    """
    try:
        root = _resolve_path(path, must_exist=True)
        if not root.is_dir():
            return _result(False, "The path is not a folder.")
        if mode not in {"extension", "category"}:
            return _result(False, "mode must be 'extension' or 'category'.")

        categories = {
            "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".ppt", ".pptx", ".csv"},
            "Images": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".heic"},
            "Videos": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm"},
            "Audio": {".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg"},
            "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
        }

        plan = []
        for item in root.iterdir():
            if not item.is_file():
                continue
            suffix = item.suffix.lower()
            if mode == "extension":
                folder_name = suffix[1:].upper() if suffix else "NO_EXTENSION"
            else:
                folder_name = next((category for category, exts in categories.items()
                                    if suffix in exts), "Other")
            destination = root / folder_name / item.name
            if destination.exists():
                plan.append({"source": str(item), "destination": str(destination),
                             "status": "skipped_destination_exists"})
            else:
                plan.append({"source": str(item), "destination": str(destination), "status": "planned"})
            if len(plan) >= max_files:
                break

        if preview_only:
            return _result(True, "Organization preview created; no files were moved.",
                           preview=True, plan=plan, planned_count=sum(x["status"] == "planned" for x in plan))

        if not confirmed:
            return _result(False, "Confirmation required before organizing files.",
                           requires_confirmation=True, preview=True, plan=plan)

        moved = []
        failed = []
        for operation in plan:
            if operation["status"] != "planned":
                continue
            try:
                destination = Path(operation["destination"])
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(operation["source"], str(destination))
                moved.append(operation)
            except Exception as exc:
                failed.append({"operation": operation, "error": str(exc)})

        return _result(len(failed) == 0, "Organization completed." if not failed else "Organization completed with errors.",
                       preview=False, moved=moved, failed=failed, plan=plan)
    except Exception as exc:
        return _result(False, str(exc))


def create_backup(source: str, destination: str, confirmed: bool = False) -> dict:
    """Copy a file or folder to a new destination; refuses overwrite."""
    return copy_item(source, destination, confirmed=confirmed)
