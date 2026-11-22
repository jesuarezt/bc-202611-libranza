"""Lectura de consultas nombradas desde el archivo .sql entregable.

Cada consulta empieza con una línea `-- name: Q01_nombre`. Python ejecuta el
texto tal cual está en el archivo, de modo que toda cifra del deck se reproduce
corriendo la consulta entregada, sin edición.
"""

import re
from pathlib import Path

from bc_libranza.config import SQL_FILE

_NAME_LINE = re.compile(r"^--\s*name:\s*(\w+)\s*$", re.MULTILINE)


def load_queries(path: Path = SQL_FILE) -> dict[str, str]:
    """Devuelve {nombre: sql} en el orden del archivo."""
    text = path.read_text(encoding="utf-8")
    matches = list(_NAME_LINE.finditer(text))
    queries: dict[str, str] = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        name = match.group(1)
        if name in queries:
            raise ValueError(f"Consulta duplicada en {path.name}: {name}")
        queries[name] = text[match.start() : end].strip()
    return queries


_QUESTION = re.compile(r"^--\s*Responde:\s*(.+)$", re.MULTILINE)


def question(sql: str) -> str:
    """La pregunta de negocio que responde la consulta (línea '-- Responde:' de su encabezado)."""
    match = _QUESTION.search(sql)
    return match.group(1).strip() if match else ""


def strip_comments(sql: str) -> str:
    """Quita comentarios `--` (línea completa o al final) sin tocar el texto entre comillas."""
    lines = []
    for line in sql.splitlines():
        quote, cut = None, len(line)
        for i, char in enumerate(line):
            if quote:
                quote = None if char == quote else quote
            elif char in "'\"`":
                quote = char
            elif line.startswith("--", i):
                cut = i
                break
        code = line[:cut].rstrip()
        if code:
            lines.append(code)
    return "\n".join(lines)
