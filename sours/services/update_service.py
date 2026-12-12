#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import hashlib
import json
import platform
import shutil
import urllib.request
from pathlib import Path
from typing import Dict, Any, Tuple

from sours.core.app_config import AppConfig
from sours.core.settings_service import SettingsService

class UpdateService:
    """Сервис проверки и загрузки обновлений программы по HTTP или из общей сетевой папки."""

    @staticmethod
    def _parse_ver(v_str: str) -> Tuple[int, ...]:
        """Преобразует строковый номер версии ('1.0.1') в кортеж целых чисел."""
        parts = []
        for p in (v_str or "0.0.0").strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in p if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts)

    @classmethod
    def check_for_updates(cls) -> Tuple[bool, str, Dict[str, Any]]:
        """Проверяет наличие новой версии ПО в ведомственном источнике обновлений."""
        cfg = SettingsService.load()
        src_type = cfg.get("update_source_type", "http")
        src_path = (cfg.get("update_source_path") or "").strip()
        if not src_path:
            return False, "Адрес источника обновлений не задан в настройках.", {}

        try:
            if src_type == "http":
                url = src_path.rstrip("/") + "/manifest.json"
                with urllib.request.urlopen(url, timeout=4) as resp:
                    manifest = json.loads(resp.read().decode("utf-8"))
            else:
                m_file = Path(src_path) / "manifest.json"
                if not m_file.exists():
                    return False, f"Файл manifest.json не найден в {src_path}.", {}
                manifest = json.loads(m_file.read_text(encoding="utf-8"))

            latest = manifest.get("latest_version", AppConfig.APP_VERSION)
            if cls._parse_ver(latest) > cls._parse_ver(AppConfig.APP_VERSION):
                return True, f"Доступна новая версия программы: {latest} (текущая: {AppConfig.APP_VERSION}).", manifest
            return False, f"Установлена актуальная версия программы ({AppConfig.APP_VERSION}).", manifest
        except Exception as exc:
            return False, f"Не удалось проверить обновления: {exc}", {}

    @classmethod
    def download_update_package(cls, manifest: Dict[str, Any]) -> Path:
        """Скачивает установочный пакет обновления и проверяет его контрольную сумму SHA-256."""
        cfg = SettingsService.load()
        src_type = cfg.get("update_source_type", "http")
        src_path = (cfg.get("update_source_path") or "").strip()

        is_win = platform.system().lower().startswith("win")
        fname = manifest.get("win_file" if is_win else "linux_file")
        expected_hash = (manifest.get("win_sha256" if is_win else "linux_sha256") or "").lower()
        if not fname:
            raise ValueError("В манифесте не указан установочный файл для текущей ОС.")

        upd_dir = AppConfig.DATA_DIR / "updates"
        upd_dir.mkdir(parents=True, exist_ok=True)
        dest_file = upd_dir / fname

        if src_type == "http":
            url = src_path.rstrip("/") + "/" + fname
            urllib.request.urlretrieve(url, str(dest_file))
        else:
            shutil.copy2(str(Path(src_path) / fname), str(dest_file))

        if expected_hash and not expected_hash.startswith("замените"):
            actual = hashlib.sha256(dest_file.read_bytes()).hexdigest().lower()
            if actual != expected_hash:
                dest_file.unlink(missing_ok=True)
                raise ValueError("Контрольная сумма SHA-256 загруженного пакета не совпадает.")

        return dest_file
