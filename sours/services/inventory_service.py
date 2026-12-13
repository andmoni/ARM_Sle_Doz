#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session

from sours.core.app_config import AppConfig
from sours.models.case_inventory import CaseInventory

MAX_PAGES_PER_VOLUME = 250

class InventoryService:
    """Сервис ведения внутренней описи томов УД и материалов КУСП с авторасчётом листов (по 250 л.)."""

    TITLES_FILE = AppConfig.DATA_DIR / "document_titles.json"

    @classmethod
    def get_document_titles(cls) -> List[str]:
        """Загружает справочник типовых наименований процессуальных документов из JSON-файла."""
        if cls.TITLES_FILE.exists():
            try:
                data = json.loads(cls.TITLES_FILE.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    return [str(x) for x in data]
            except Exception:
                pass
        return [
            "Постановление о возбуждении уголовного дела и принятии его к производству",
            "Рапорт об обнаружении признаков преступления",
            "Заявление о преступлении",
            "Протокол принятия устного заявления о преступлении",
            "Протокол осмотра места происшествия",
            "Протокол допроса потерпевшего",
            "Протокол допроса свидетеля",
            "Протокол допроса подозреваемого",
            "Протокол допроса обвиняемого",
            "Постановление о привлечении в качестве обвиняемого",
            "Постановление о назначении судебной экспертизы",
            "Заключение эксперта",
            "Постановление о признании и приобщении к уголовному делу вещественных доказательств",
        ]

    @classmethod
    def save_document_titles(cls, titles: List[str]) -> None:
        """Сохраняет обновлённый справочник наименований документов в data/document_titles.json."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cls.TITLES_FILE.write_text(json.dumps(titles, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _query_items(session: Session, case_id: Optional[str] = None, material_id: Optional[str] = None) -> List[CaseInventory]:
        """Возвращает отсортированный список активных записей описи по УД или материалу КУСП."""
        q = session.query(CaseInventory).filter(CaseInventory.is_deleted.is_(False))
        if case_id:
            q = q.filter(CaseInventory.case_id == case_id)
        elif material_id:
            q = q.filter(CaseInventory.material_id == material_id)
        else:
            return []
        return q.order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc()).all()

    @classmethod
    def recalculate_all_volumes(
        cls,
        session: Session,
        case_id: Optional[str] = None,
        material_id: Optional[str] = None,
    ) -> None:
        """Пересчитывает номера томов, порядковые номера и границы листов (не более 250 л. в томе)."""
        items = cls._query_items(session, case_id=case_id, material_id=material_id)
        cur_vol = 1
        cur_order = 1
        cur_page = 1

        for it in items:
            pages = max(1, int(it.pages_count or 1))
            if cur_page > 1 and (cur_page + pages - 1) > MAX_PAGES_PER_VOLUME:
                cur_vol += 1
                cur_order = 1
                cur_page = 1

            it.volume_number = cur_vol
            it.order_number = cur_order
            it.page_start = cur_page
            it.page_end = cur_page + pages - 1

            cur_order += 1
            cur_page += pages

    @classmethod
    def get_next_position(
        cls,
        session: Session,
        case_id: Optional[str],
        pages_count: int,
        material_id: Optional[str] = None,
    ) -> Tuple[int, int, int]:
        """Вычисляет (номер тома, порядковый номер, начальный лист) для новой позиции описи."""
        cls.recalculate_all_volumes(session, case_id=case_id, material_id=material_id)
        items = cls._query_items(session, case_id=case_id, material_id=material_id)
        if not items:
            return 1, 1, 1

        last = items[-1]
        next_page = last.page_end + 1
        if (next_page + pages_count - 1) > MAX_PAGES_PER_VOLUME:
            return last.volume_number + 1, 1, 1
        return last.volume_number, last.order_number + 1, next_page

    @classmethod
    def apply_visual_order(
        cls,
        session: Session,
        case_id: Optional[str],
        ordered_ids: List[str],
        material_id: Optional[str] = None,
    ) -> None:
        """Применяет новый визуальный порядок строк после перетаскивания (Drag & Drop) и пересчитывает листы."""
        items_by_id = {it.id: it for it in cls._query_items(session, case_id=case_id, material_id=material_id)}
        for idx, item_id in enumerate(ordered_ids, start=1):
            it = items_by_id.get(item_id)
            if it:
                it.volume_number = 1
                it.order_number = idx
        cls.recalculate_all_volumes(session, case_id=case_id, material_id=material_id)
