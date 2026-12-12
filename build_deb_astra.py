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
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from sours.core.app_config import AppConfig

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
BUILD_DIR = BASE_DIR / "build"
APP_SLUG = f"ARM_Sledovatel_v{AppConfig.APP_VERSION}"
PKG_NAME = "arm-sledovatel"

def ensure_linux_bundle() -> Path:
    """Проверяет наличие собранного каталога дистрибутива или запускает build_release.py."""
    bundle_dir = DIST_DIR / APP_SLUG
    if not bundle_dir.exists():
        subprocess.run([sys.executable, str(BASE_DIR / "build_release.py")], check=True)
    return bundle_dir

def build_deb_package(bundle_dir: Path) -> tuple[Path, str]:
    """Формирует системный пакет .deb для Astra Linux Special Edition с ярлыком .desktop."""
    pkg_root = BUILD_DIR / "deb_pkg"
    if pkg_root.exists():
        shutil.rmtree(pkg_root)

    debian_dir = pkg_root / "DEBIAN"
    opt_dir = pkg_root / "opt" / "arm_sledovatel"
    bin_dir = pkg_root / "usr" / "local" / "bin"
    apps_dir = pkg_root / "usr" / "share" / "applications"
    pix_dir = pkg_root / "usr" / "share" / "pixmaps"

    for d in (debian_dir, opt_dir, bin_dir, apps_dir, pix_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Копирование файлов программы в /opt/arm_sledovatel
    shutil.copytree(str(bundle_dir), str(opt_dir), dirs_exist_ok=True)

    # Копирование иконки
    icon_src = bundle_dir / "assets" / "app_icon.png"
    if icon_src.exists():
        shutil.copy2(str(icon_src), str(pix_dir / "arm_sledovatel.png"))

    # Исполняемый скрипт-обёртка в /usr/local/bin/arm-sledovatel
    launcher = bin_dir / PKG_NAME
    launcher.write_text(
        "#!/bin/sh\n"
        f"cd /opt/arm_sledovatel && exec /opt/arm_sledovatel/{APP_SLUG} \"$@\"\n",
        encoding="utf-8",
    )
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # Файл ярлыка меню и рабочего стола (.desktop)
    desktop_file = apps_dir / f"{PKG_NAME}.desktop"
    desktop_file.write_text(
        "[Desktop Entry]\n"
        "Version=1.0\n"
        "Type=Application\n"
        "Name=АРМ Следователя (Дознавателя)\n"
        "Comment=Процессуальный контроль и документооборот по УПК РФ\n"
        f"Exec=/usr/local/bin/{PKG_NAME}\n"
        "Icon=arm_sledovatel\n"
        "Terminal=false\n"
        "Categories=Office;Database;\n",
        encoding="utf-8",
    )

    # Файл метаданных DEBIAN/control
    control_file = debian_dir / "control"
    control_file.write_text(
        f"Package: {PKG_NAME}\n"
        f"Version: {AppConfig.APP_VERSION}\n"
        "Section: utils\n"
        "Priority: optional\n"
        "Architecture: amd64\n"
        "Maintainer: andrej <andmoni@yandex.ru>\n"
        "Description: Автоматизированное рабочее место следователя (дознавателя) по УПК РФ\n",
        encoding="utf-8",
    )

    # Скрипт postinst: права на каталог и копирование ярлыка на рабочий стол Astra Linux
    postinst = debian_dir / "postinst"
    postinst.write_text(
        "#!/bin/sh\n"
        "set -e\n"
        "chmod -R 775 /opt/arm_sledovatel/data /opt/arm_sledovatel/templates /opt/arm_sledovatel/legal_library || true\n"
        "for udir in /home/*; do\n"
        "  if [ -d \"$udir/Desktop\" ]; then\n"
        f"    cp -f /usr/share/applications/{PKG_NAME}.desktop \"$udir/Desktop/\" || true\n"
        f"    chmod +x \"$udir/Desktop/{PKG_NAME}.desktop\" || true\n"
        "  fi\n"
        "done\n"
        "exit 0\n",
        encoding="utf-8",
    )
    postinst.chmod(postinst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    deb_out = DIST_DIR / f"{PKG_NAME}_{AppConfig.APP_VERSION}_amd64.deb"
    subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(pkg_root), str(deb_out)], check=True)
    sha256_hex = hashlib.sha256(deb_out.read_bytes()).hexdigest()
    return deb_out, sha256_hex

def main() -> int:
    """Выполняет сборку .deb-пакета для Astra Linux."""
    bundle_dir = ensure_linux_bundle()
    deb_path, sha256_hex = build_deb_package(bundle_dir)
    print("\nПакет для Astra Linux успешно собран!")
    print(f"Файл пакета:          {deb_path}")
    print(f"SHA-256 для manifest: {sha256_hex}")
    print(f"Команда установки:    sudo dpkg -i {deb_path.name}")
    return 0

if __name__ == "__main__":
    sys.exit(main())


#
# Установка на рабочих местах Astra Linux Special Edition
#
# На целевом компьютере с Astra Linux достаточно выполнить в терминале одну команду:
#
# sudo dpkg -i arm-sledovatel_1.0.1_amd64.deb