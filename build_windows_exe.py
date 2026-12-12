#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PyQt5.QtWidgets import QApplication
from sours.core.app_config import AppConfig
from sours.ui.app_icon_builder import AppIconBuilder

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
BUILD_DIR = BASE_DIR / "build"
APP_SLUG = f"ARM_Sledovatel_v{AppConfig.APP_VERSION}"

DOCS_TO_INCLUDE = [
    "README.md",
    "USER_MANUAL.md",
    "TECHNICAL_SPECIFICATION.md",
    "PROJECT_STRUCTURE.md",
    "manifest.json",
]

def create_windows_icon() -> Path:
    """Генерирует векторную иконку приложения и сохраняет её в assets/app_icon.ico."""
    app = QApplication.instance() or QApplication(sys.argv)
    icon = AppIconBuilder.get_app_icon()
    pm = icon.pixmap(256, 256)
    ico_path = AppConfig.ASSETS_DIR / "app_icon.ico"
    pm.save(str(ico_path), "ICO")
    return ico_path

def compile_exe(ico_path: Path) -> Path:
    """Запускает PyInstaller для сборки исполняемого файла ARM_Sledovatel_v1.0.1.exe."""
    for folder in (BUILD_DIR, DIST_DIR / APP_SLUG):
        if folder.exists():
            shutil.rmtree(folder)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        f"--name={APP_SLUG}",
        f"--icon={ico_path}",
        f"--add-data={AppConfig.ASSETS_DIR};assets",
        "--collect-data=pymorphy3_dicts_ru",
        "--collect-data=docx",
        "--hidden-import=pymorphy3",
        "--hidden-import=pymorphy3_dicts_ru",
        "--hidden-import=psycopg2",
        "--hidden-import=docxtpl",
        "--hidden-import=cryptography",
        "main.py",
    ]
    subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    return DIST_DIR / APP_SLUG

def copy_clean_distribution_files(target_dir: Path) -> None:
    """Копирует чистые шаблоны, библиотеку и документацию без тестовой БД и журналов ошибок."""
    (target_dir / "data").mkdir(parents=True, exist_ok=True)

    for folder_name in ("templates", "legal_library", "assets"):
        src = BASE_DIR / folder_name
        if src.exists():
            shutil.copytree(str(src), str(target_dir / folder_name), dirs_exist_ok=True)

    for doc_name in DOCS_TO_INCLUDE:
        src_doc = BASE_DIR / doc_name
        if src_doc.exists():
            shutil.copy2(str(src_doc), str(target_dir / doc_name))

def build_windows_zip(bundle_dir: Path) -> tuple[Path, str]:
    """Упаковывает папку с .exe и ресурсами в ZIP-архив и вычисляет SHA-256."""
    zip_path = DIST_DIR / f"{APP_SLUG}_Windows_x64.zip"
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(bundle_dir.rglob("*")):
            if file_path.is_file():
                arc_name = file_path.relative_to(DIST_DIR).as_posix()
                zf.write(file_path, arcname=arc_name)

    sha256_hex = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return zip_path, sha256_hex

def main() -> int:
    """Выполняет полный цикл сборки Windows .exe и архива поставки."""
    print(f"=== Сборка исполняемого файла Windows: {APP_SLUG}.exe ===")
    ico_path = create_windows_icon()
    bundle_dir = compile_exe(ico_path)
    copy_clean_distribution_files(bundle_dir)
    zip_path, sha256_hex = build_windows_zip(bundle_dir)

    print("\nСборка для Windows успешно завершена!")
    print(f"Исполняемый файл:     {bundle_dir / (APP_SLUG + '.exe')}")
    print(f"Архив для раздачи:    {zip_path}")
    print(f"SHA-256 для manifest: {sha256_hex}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
