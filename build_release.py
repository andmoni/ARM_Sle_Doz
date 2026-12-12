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
import platform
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

def build_icons() -> Path:
    """Генерирует PNG и ICO иконки приложения в каталоге assets/."""
    app = QApplication.instance() or QApplication(sys.argv)
    icon = AppIconBuilder.get_app_icon()
    pm = icon.pixmap(256, 256)
    ico_path = AppConfig.ASSETS_DIR / "app_icon.ico"
    pm.save(str(ico_path), "ICO")
    return ico_path

def run_pyinstaller(ico_path: Path) -> Path:
    """Запускает сборку автономного каталога программы через PyInstaller."""
    is_win = platform.system().lower().startswith("win")
    sep = ";" if is_win else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        f"--name={APP_SLUG}",
        f"--icon={ico_path}",
        f"--add-data={AppConfig.ASSETS_DIR}{sep}assets",
        "--hidden-import=pymorphy3",
        "--hidden-import=psycopg2",
        "--hidden-import=docxtpl",
        "--hidden-import=cryptography",
        "main.py",
    ]
    subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    return DIST_DIR / APP_SLUG

def copy_clean_resources(target_dir: Path) -> None:
    """Копирует чистые шаблоны, библиотеку и документацию без тестовых БД и логов."""
    (target_dir / "data").mkdir(parents=True, exist_ok=True)

    for folder_name in ("templates", "legal_library", "assets"):
        src = BASE_DIR / folder_name
        if src.exists():
            shutil.copytree(str(src), str(target_dir / folder_name), dirs_exist_ok=True)

    for doc_name in DOCS_TO_INCLUDE:
        src_doc = BASE_DIR / doc_name
        if src_doc.exists():
            shutil.copy2(str(src_doc), str(target_dir / doc_name))

def pack_release_zip(bundle_dir: Path) -> tuple[Path, str]:
    """Упаковывает готовый дистрибутив в ZIP-архив и возвращает путь и хэш SHA-256."""
    os_tag = "Windows_x64" if platform.system().lower().startswith("win") else "Linux_x64"
    zip_path = DIST_DIR / f"{APP_SLUG}_{os_tag}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(bundle_dir.rglob("*")):
            if file_path.is_file():
                arc = file_path.relative_to(DIST_DIR).as_posix()
                zf.write(file_path, arcname=arc)

    sha256_hex = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return zip_path, sha256_hex

def main() -> int:
    """Выполняет полный цикл сборки дистрибутива и расчёта контрольной суммы."""
    print(f"=== Сборка релиза {AppConfig.APP_TITLE} v{AppConfig.APP_VERSION} ===")
    ico_path = build_icons()
    bundle_dir = run_pyinstaller(ico_path)
    copy_clean_resources(bundle_dir)
    zip_path, sha256_hex = pack_release_zip(bundle_dir)

    print("\nСборка успешно завершена!")
    print(f"Каталог дистрибутива: {bundle_dir}")
    print(f"Архив поставки:       {zip_path}")
    print(f"SHA-256 для manifest: {sha256_hex}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
