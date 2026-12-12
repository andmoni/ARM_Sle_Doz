#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import json
from typing import List, Tuple
from sqlalchemy.orm import Session

from sours.core.app_config import AppConfig
from sours.models.case_inventory import CaseInventory

TITLES_PATH = AppConfig.DATA_DIR / "document_titles.json"

DEFAULT_DOCUMENT_TITLES = [
    "Постановление о возбуждении уголовного дела и принятии его к производству",
    "Рапорт об обнаружении признаков преступления",
    "Заявление о преступлении",
    "Протокол принятия устного заявления о преступлении",
    "Протокол осмотра места происшествия",
    "Протокол осмотра предметов (документов)",
    "Протокол выемки",
    "Протокол обыска",
    "Постановление о признании потерпевшим",
    "Протокол допроса потерпевшего",
    "Протокол допроса свидетеля",
    "Протокол допроса подозреваемого",
    "Постановление о привлечении в качестве обвиняемого",
    "Протокол допроса обвиняемого",
    "Протокол очной ставки",
    "Протокол предъявления лица для опознания",
    "Протокол проверки показаний на месте",
    "Постановление о признании и приобщении вещественных доказательств",
    "Постановление о назначении судебной экспертизы",
    "Протокол ознакомления с постановлением о назначении судебной экспертизы (ст. 198 УПК РФ)",
    "Заключение эксперта",
    "Протокол ознакомления с заключением эксперта (ст. 206 УПК РФ)",
    "Постановление об избрании меры пресечения в виде подписки о невыезде и надлежащем поведении",
    "Ходатайство о возбуждении перед судом ходатайства об избрании меры пресечения в виде заключения под стражу",
    "Постановление суда об избрании меры пресечения в виде заключения под стражу",
    "Требование о наличии судимости (ИЦ УМВД)",
    "Справка о личности (Роспаспорт / ИБД-Ф)",
    "Характеристика с места жительства (УУП)",
    "Характеристика с места работы (учёбы)",
    "Справка из наркологического диспансера",
    "Справка из психоневрологического диспансера",
    "Протокол уведомления об окончании следственных действий (ст. 215 УПК РФ)",
    "Протокол ознакомления потерпевшего с материалами уголовного дела (ст. 216 УПК РФ)",
    "Протокол ознакомления обвиняемого и защитника с материалами уголовного дела (ст. 217 УПК РФ)",
    "Обвинительное заключение",
    "Обвинительный акт",
]

class InventoryService:
    """Сервис ведения внутренней описи томов уголовного дела (по 250 листов) и справочника наименований."""

    MAX_PAGES_PER_VOLUME = 250

    @classmethod
    def get_document_titles(cls) -> List[str]:
        """Возвращает справочник типовых наименований процессуальных документов из JSON."""
        if TITLES_PATH.exists():
            try:
                loaded = json.loads(TITLES_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded, list) and loaded:
                    return loaded
            except Exception:
                pass
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        TITLES_PATH.write_text(json.dumps(DEFAULT_DOCUMENT_TITLES, ensure_ascii=False, indent=2), encoding="utf-8")
        return list(DEFAULT_DOCUMENT_TITLES)

    @classmethod
    def save_document_titles(cls, titles: List[str]) -> None:
        """Сохраняет обновлённый справочник наименований документов описи."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        cleaned = [t.strip() for t in titles if t and t.strip()]
        TITLES_PATH.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def get_next_position(cls, session: Session, case_id: str, pages_count: int = 1) -> Tuple[int, int, int]:
        """Вычисляет номер тома, порядковый номер и начальный лист для нового документа в описи."""
        items = session.query(CaseInventory).filter(
            CaseInventory.case_id == case_id,
            CaseInventory.is_deleted.is_(False),
        ).order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc()).all()

        if not items:
            return 1, 1, 1

        last = items[-1]
        if last.page_end + max(1, pages_count) > cls.MAX_PAGES_PER_VOLUME:
            return last.volume_number + 1, 1, 1
        return last.volume_number, last.order_number + 1, last.page_end + 1

    @classmethod
    def recalculate_all_volumes(cls, session: Session, case_id: str) -> None:
        """Пересчитывает нумерацию томов (не более 250 листов на том), порядковые номера и границы листов."""
        items = session.query(CaseInventory).filter(
            CaseInventory.case_id == case_id,
            CaseInventory.is_deleted.is_(False),
        ).order_by(CaseInventory.volume_number.asc(), CaseInventory.order_number.asc(), CaseInventory.created_at.asc()).all()

        curr_vol = 1
        curr_order = 1
        curr_page = 1

        for it in items:
            p_cnt = max(1, int(it.pages_count or 1))
            if curr_page > 1 and (curr_page + p_cnt - 1) > cls.MAX_PAGES_PER_VOLUME:
                curr_vol += 1
                curr_order = 1
                curr_page = 1

            it.volume_number = curr_vol
            it.order_number = curr_order
            it.page_start = curr_page
            it.page_end = curr_page + p_cnt - 1

            curr_order += 1
            curr_page = it.page_end + 1

        session.flush()

    @classmethod
    def apply_visual_order(cls, session: Session, case_id: str, ordered_ids: List[str]) -> None:
        """Применяет новый визуальный порядок строк описи после перестановки и пересчитывает тома и листы."""
        by_id = {
            it.id: it for it in session.query(CaseInventory).filter(
                CaseInventory.case_id == case_id,
                CaseInventory.is_deleted.is_(False),
            ).all()
        }
        for idx, item_id in enumerate(ordered_ids, 1):
            if item_id in by_id:
                by_id[item_id].volume_number = 1
                by_id[item_id].order_number = idx
        session.flush()
        cls.recalculate_all_volumes(session, case_id)
