#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 17.12.2026
Last_edit: 17.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import ast
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
SOURS_DIR = ROOT_DIR / "sours"

# Стандартные переопределяемые методы Qt, которые вызываются движком C++ неявно
QT_VIRTUAL_METHODS = {
    "eventFilter", "paintEvent", "resizeEvent", "closeEvent", "showEvent",
    "hideEvent", "keyPressEvent", "mousePressEvent", "mouseDoubleClickEvent",
    "contextMenuEvent", "dragEnterEvent", "dragMoveEvent", "dropEvent",
    "tabSizeHint", "minimumTabSizeHint", "sizeHint", "minimumSizeHint",
    "data", "setData", "rowCount", "columnCount", "headerData", "flags",
}


def collect_project_files() -> list[Path]:
    """Собирает все рабочие Python-файлы проекта (исключая скомпилированные *_ui.py и тесты)."""
    files = [ROOT_DIR / "main.py"] if (ROOT_DIR / "main.py").exists() else []
    for p in sorted(SOURS_DIR.rglob("*.py")):
        if not p.name.endswith("_ui.py"):
            files.append(p)
    return files


class LocalScopeVisitor(ast.NodeVisitor):
    """Анализатор неиспользуемых локальных переменных внутри функций и методов."""

    def __init__(self, rel_path: Path):
        self.rel_path = rel_path
        self.issues: list[str] = []

    def _check_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        assigned: dict[str, int] = {}
        loaded: set[str] = set()

        for child in ast.walk(node):
            if child is node:
                continue
            if isinstance(child, ast.Name):
                if isinstance(child.ctx, ast.Store):
                    if not child.id.startswith("_"):
                        assigned.setdefault(child.id, child.lineno)
                elif isinstance(child.ctx, (ast.Load, ast.Del)):
                    loaded.add(child.id)

        for var_name, line_no in assigned.items():
            if var_name not in loaded:
                self.issues.append(f"[LOCAL VAR] {self.rel_path}:{line_no} — переменная «{var_name}» в {node.name}() не используется")

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._check_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._check_function(node)
        self.generic_visit(node)


def run_dead_code_audit() -> None:
    """Выполняет поиск неиспользуемых модулей, импортов, методов и локальных переменных."""
    files = collect_project_files()

    # Реестр всех модулей проекта в формате 'sours.sub.module'
    all_modules: dict[str, Path] = {}
    for p in SOURS_DIR.rglob("*.py"):
        if p.name in ("__init__.py",) or p.name.endswith("_ui.py"):
            continue
        mod_path = ".".join(p.relative_to(ROOT_DIR).with_suffix("").parts)
        all_modules[mod_path] = p.relative_to(ROOT_DIR)

    imported_modules: set[str] = set()
    all_used_names: set[str] = set()
    defined_callables: list[tuple[str, Path, int]] = []
    unused_imports: list[str] = []
    unused_locals: list[str] = []

    for py_file in files:
        rel = py_file.relative_to(ROOT_DIR)
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(rel))

        # Сбор всех идентификаторов, используемых в файле в контексте чтения (Load)
        file_loaded_names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                file_loaded_names.add(node.id)
                all_used_names.add(node.id)
            elif isinstance(node, ast.Attribute):
                file_loaded_names.add(node.attr)
                all_used_names.add(node.attr)

        # Проверка импортов и сбор объявленных функций/методов
        is_model_or_ui_form = py_file.parent.name == "models"
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.add(alias.name)
                    local_n = alias.asname or alias.name.split(".")[0]
                    if local_n not in file_loaded_names:
                        unused_imports.append(f"[IMPORT] {rel}:{node.lineno} — неиспользуемый импорт «{alias.name}»")

            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module)
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    imported_modules.add(f"{node.module}.{alias.name}")
                    local_n = alias.asname or alias.name
                    if local_n not in file_loaded_names:
                        unused_imports.append(f"[IMPORT] {rel}:{node.lineno} — «{alias.name}» из «{node.module}» не используется")

            elif isinstance(node, ast.FunctionDef):
                if (
                    not is_model_or_ui_form
                    and not node.name.startswith("__")
                    and node.name not in QT_VIRTUAL_METHODS
                ):
                    defined_callables.append((node.name, rel, node.lineno))

        # Проверка локальных переменных внутри функций
        l_vis = LocalScopeVisitor(rel)
        l_vis.visit(tree)
        unused_locals.extend(l_vis.issues)

    # Поиск модулей, которые ни разу не импортировались
    unused_modules = [
        f"[MODULE] {rel_p} ({mod_name})"
        for mod_name, rel_p in sorted(all_modules.items())
        if mod_name not in imported_modules
    ]

    # Поиск функций и методов, имена которых ни разу не упоминаются в других местах
    unused_methods = [
        f"[METHOD] {rel_p}:{line_no} — «{fn_name}()» нигде не вызывается"
        for fn_name, rel_p, line_no in defined_callables
        if fn_name not in all_used_names
    ]

    print("=" * 76)
    print(f"1. НЕИСПОЛЬЗУЕМЫЕ МОДУЛИ ({len(unused_modules)}):")
    for item in unused_modules:
        print(" ", item)

    print(f"\n2. НЕИСПОЛЬЗУЕМЫЕ МЕТОДЫ И ФУНКЦИИ ({len(unused_methods)}):")
    for item in unused_methods:
        print(" ", item)

    print(f"\n3. НЕИСПОЛЬЗУЕМЫЕ ИМПОРТЫ ({len(unused_imports)}):")
    for item in unused_imports:
        print(" ", item)

    print(f"\n4. НЕИСПОЛЬЗУЕМЫЕ ЛОКАЛЬНЫЕ ПЕРЕМЕННЫЕ ({len(unused_locals)}):")
    for item in unused_locals:
        print(" ", item)
    print("=" * 76)


if __name__ == "__main__":
    run_dead_code_audit()
