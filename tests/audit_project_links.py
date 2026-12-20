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
import importlib
import inspect
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

SOURS_DIR = ROOT_DIR / "sours"


def collect_py_files() -> list[Path]:
    """Собирает все Python-файлы проекта в main.py и каталоге sours/."""
    files = [ROOT_DIR / "main.py"] if (ROOT_DIR / "main.py").exists() else []
    files.extend(sorted(SOURS_DIR.rglob("*.py")))
    return files


def audit_project() -> int:
    """Выполняет статический AST-аудит импортов, UI-виджетов, полей моделей и методов сервисов."""
    errors: list[str] = []
    all_files = collect_py_files()

    # 1. Проверка всех внутренних импортов проекта
    for py_file in all_files:
        rel = py_file.relative_to(ROOT_DIR)
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(rel))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("sours"):
                try:
                    mod = importlib.import_module(node.module)
                    for alias in node.names:
                        if alias.name != "*" and not hasattr(mod, alias.name):
                            errors.append(f"[IMPORT] {rel}:{node.lineno} — в «{node.module}» нет «{alias.name}»")
                except Exception as exc:
                    errors.append(f"[IMPORT] {rel}:{node.lineno} — ошибка загрузки «{node.module}»: {exc}")

    # 2. Собираем реальные атрибуты моделей SQLAlchemy и сервисов
    known_classes: dict[str, set[str]] = {}
    for sub in ("models", "services", "core"):
        sub_dir = SOURS_DIR / sub
        if not sub_dir.exists():
            continue
        for f in sub_dir.glob("*.py"):
            mod_name = f"sours.{sub}.{f.stem}"
            try:
                mod = importlib.import_module(mod_name)
                for cls_name, cls_obj in inspect.getmembers(mod, inspect.isclass):
                    if cls_obj.__module__ == mod_name:
                        attrs = set(dir(cls_obj))
                        if hasattr(cls_obj, "__table__"):
                            attrs.update(c.key for c in cls_obj.__table__.columns)
                        known_classes[cls_name] = attrs
            except Exception:
                pass

    # 3. Проверка вызовов ClassName.attr и self.ui.<widget> во всех файлах
    for py_file in all_files:
        rel = py_file.relative_to(ROOT_DIR)
        if py_file.name.endswith("_ui.py"):
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(rel))

        # Определяем связанный *_ui.py для проверки self.ui.*
        ui_attrs: set[str] | None = None
        if py_file.parent.name == "ui":
            ui_candidate = py_file.with_name(f"{py_file.stem}_ui.py")
            if ui_candidate.exists():
                ui_text = ui_candidate.read_text(encoding="utf-8")
                ui_tree = ast.parse(ui_text)
                ui_attrs = {
                    n.attr for n in ast.walk(ui_tree)
                    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self"
                }

        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                # Проверка ClassName.method_or_column
                if isinstance(node.value, ast.Name) and node.value.id in known_classes:
                    cls_n = node.value.id
                    if node.attr not in known_classes[cls_n]:
                        errors.append(f"[CLASS ATTR] {rel}:{node.lineno} — у «{cls_n}» нет атрибута «{node.attr}»")

                # Проверка self.ui.<widget>
                if (
                    ui_attrs is not None
                    and isinstance(node.value, ast.Attribute)
                    and isinstance(node.value.value, ast.Name)
                    and node.value.value.id == "self"
                    and node.value.attr == "ui"
                    and node.attr != "setupUi"
                ):
                    if node.attr not in ui_attrs:
                        errors.append(f"[UI WIDGET] {rel}:{node.lineno} — в {py_file.stem}_ui.py нет виджета «{node.attr}»")

    print("=" * 72)
    if not errors:
        print("ПРОВЕРКА ЗАВЕРШЕНА: несоответствий в импортах, UI-виджетах и методах не найдено (0 ошибок).")
    else:
        print(f"НАЙДЕНО НЕСООТВЕТСТВИЙ: {len(errors)}")
        for err in sorted(set(errors)):
            print(" ", err)
    print("=" * 72)
    return len(errors)


if __name__ == "__main__":
    sys.exit(audit_project())

