"""Archivos JSON y el registro."""
import json
import os
import sys
import tempfile
import time

from . import APP


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else ({} if default is None else default)
    except (FileNotFoundError, ValueError, RecursionError):
        # sin el archivo, o ilegible (JSON roto, no UTF-8, anidado sin fin)
        return {} if default is None else default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        remove_file(tmp)
        raise


def remove_file(path):
    """Borra el archivo, si existe."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {APP}: {msg}", file=sys.stderr, flush=True)
