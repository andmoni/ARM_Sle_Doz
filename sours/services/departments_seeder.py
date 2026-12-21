#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import csv
import json
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session

from sours.models.department import Department


RUSSIAN_REGIONS = [
    ("01", "Республика Адыгея"),
    ("02", "Республика Башкортостан"),
    ("03", "Республика Бурятия"),
    ("04", "Республика Алтай"),
    ("05", "Республика Дагестан"),
    ("06", "Республика Ингушетия"),
    ("07", "Кабардино-Балкарская Республика"),
    ("08", "Республика Калмыкия"),
    ("09", "Карачаево-Черкесская Республика"),
    ("10", "Республика Карелия"),
    ("11", "Республика Коми"),
    ("12", "Республика Марий Эл"),
    ("13", "Республика Мордовия"),
    ("14", "Республика Саха (Якутия)"),
    ("15", "Республика Северная Осетия — Алания"),
    ("16", "Республика Татарстан"),
    ("17", "Республика Тыва"),
    ("18", "Удмуртская Республика"),
    ("19", "Республика Хакасия"),
    ("20", "Чеченская Республика"),
    ("21", "Чувашская Республика"),
    ("22", "Алтайский край"),
    ("23", "Краснодарский край"),
    ("24", "Красноярский край"),
    ("25", "Приморский край"),
    ("26", "Ставропольский край"),
    ("27", "Хабаровский край"),
    ("28", "Амурская область"),
    ("29", "Архангельская область"),
    ("30", "Астраханская область"),
    ("31", "Белгородская область"),
    ("32", "Брянская область"),
    ("33", "Владимирская область"),
    ("34", "Волгоградская область"),
    ("35", "Вологодская область"),
    ("36", "Воронежская область"),
    ("37", "Ивановская область"),
    ("38", "Иркутская область"),
    ("39", "Калининградская область"),
    ("40", "Калужская область"),
    ("41", "Камчатский край"),
    ("42", "Кемеровская область — Кузбасс"),
    ("43", "Кировская область"),
    ("44", "Костромская область"),
    ("45", "Курганская область"),
    ("46", "Курская область"),
    ("47", "Ленинградская область"),
    ("48", "Липецкая область"),
    ("49", "Магаданская область"),
    ("50", "Московская область"),
    ("51", "Мурманская область"),
    ("52", "Нижегородская область"),
    ("53", "Новгородская область"),
    ("54", "Новосибирская область"),
    ("55", "Омская область"),
    ("56", "Оренбургская область"),
    ("57", "Орловская область"),
    ("58", "Пензенская область"),
    ("59", "Пермский край"),
    ("60", "Псковская область"),
    ("61", "Ростовская область"),
    ("62", "Рязанская область"),
    ("63", "Самарская область"),
    ("64", "Саратовская область"),
    ("65", "Сахалинская область"),
    ("66", "Свердловская область"),
    ("67", "Смоленская область"),
    ("68", "Тамбовская область"),
    ("69", "Тверская область"),
    ("70", "Томская область"),
    ("71", "Тульская область"),
    ("72", "Тюменская область"),
    ("73", "Ульяновская область"),
    ("74", "Челябинская область"),
    ("75", "Забайкальский край"),
    ("76", "Ярославская область"),
    ("77", "г. Москва"),
    ("78", "г. Санкт-Петербург"),
    ("79", "Еврейская автономная область"),
    ("80", "Донецкая Народная Республика"),
    ("81", "Луганская Народная Республика"),
    ("83", "Ненецкий автономный округ"),
    ("84", "Запорожская область"),
    ("85", "Херсонская область"),
    ("86", "Ханты-Мансийский автономный округ — Югра"),
    ("87", "Чукотский автономный округ"),
    ("89", "Ямало-Ненецкий автономный округ"),
    ("91", "Республика Крым"),
    ("92", "г. Севастополь"),
]

# 8 основных корневых веток органов РФ (верхний уровень дерева, защищённый от изменения и удаления)
ROOT_AGENCIES: List[Tuple[str, str, str]] = [
    ("Верховный Суд Российской Федерации", "ВС РФ", "court"),
    ("Генеральная прокуратура Российской Федерации", "ГП РФ", "prosecutor"),
    ("Следственный комитет Российской Федерации", "СК России", "sk_rf"),
    ("Министерство внутренних дел Российской Федерации", "МВД России", "ovd_investigation"),
    ("Федеральная служба безопасности Российской Федерации", "ФСБ России", "fsb_investigation"),
    ("Федеральная служба судебных приставов", "ФССП России", "fssp_inquiry"),
    (
        "Министерство Российской Федерации по делам гражданской обороны, чрезвычайным ситуациям и ликвидации последствий стихийных бедствий",
        "МЧС России",
        "mchs_inquiry",
    ),
    ("Иные органы и организации", "Иные органы", "other"),
]


class DepartmentsSeeder:
    """Сервис инициализации 8 основных веток органов РФ, поиска владельца штампа и импорта/экспорта."""

    @classmethod
    def seed_defaults(cls, session: Session) -> None:
        """Создаёт 8 основных корневых узлов органов РФ, если они ещё отсутствуют в базе данных."""
        existing = {
            d.name: d
            for d in session.query(Department)
            .filter(Department.parent_id.is_(None), Department.is_deleted.is_(False))
            .all()
        }
        changed = False
        for full_name, short_name, ag_type in ROOT_AGENCIES:
            if full_name not in existing:
                session.add(
                    Department(
                        name=full_name,
                        short_name=short_name,
                        agency_type=ag_type,
                        is_root_system=True,
                        parent_id=None,
                    )
                )
                changed = True
            elif not existing[full_name].is_root_system:
                existing[full_name].is_root_system = True
                if not existing[full_name].short_name:
                    existing[full_name].short_name = short_name
                changed = True

        if changed:
            session.commit()

    @staticmethod
    def get_ancestor_chain_ids(session: Session, dept_id: str | None) -> List[str]:
        """Возвращает список ID от корневого органа до выбранного подразделения включительно."""
        if not dept_id:
            return []
        all_depts = {
            d.id: d
            for d in session.query(Department).filter(Department.is_deleted.is_(False)).all()
        }
        chain: List[str] = []
        cur = all_depts.get(dept_id)
        visited = set()
        while cur and cur.id not in visited:
            visited.add(cur.id)
            chain.append(cur.id)
            cur = all_depts.get(cur.parent_id) if cur.parent_id else None
        chain.reverse()
        return chain

    @staticmethod
    def resolve_stamp_owner(session: Session, dept: Optional[Department]) -> Optional[Department]:
        """Находит орган-владелец углового штампа вверх по дереву подчинения от отдела сотрудника."""
        if not dept:
            return None
        all_depts = {
            d.id: d
            for d in session.query(Department).filter(Department.is_deleted.is_(False)).all()
        }
        cur: Optional[Department] = all_depts.get(dept.id, dept)
        visited = set()
        while cur and cur.id not in visited:
            visited.add(cur.id)
            if getattr(cur, "has_corner_stamp", False) and not cur.is_root_system:
                return cur
            cur = all_depts.get(cur.parent_id) if cur.parent_id else None
        return dept

    @staticmethod
    def export_departments(session: Session, file_path: Path) -> int:
        """Выгружает дерево подразделений и настройки углового штампа в .json или .csv (UTF-8 с ;)."""
        depts = (
            session.query(Department)
            .filter(Department.is_deleted.is_(False))
            .order_by(Department.is_root_system.desc(), Department.name.asc())
            .all()
        )
        by_id = {d.id: d for d in depts}
        rows: List[Dict[str, Any]] = []
        for d in depts:
            parent_obj = by_id.get(d.parent_id) if d.parent_id else None
            pros_obj = by_id.get(d.prosecutor_dept_id) if d.prosecutor_dept_id else None
            court_obj = by_id.get(d.court_dept_id) if d.court_dept_id else None
            rows.append({
                "name": d.name,
                "short_name": d.short_name or "",
                "agency_type": d.agency_type or "ovd_investigation",
                "region_name": d.region_name or "",
                "is_root_system": bool(d.is_root_system),
                "parent_name": parent_obj.name if parent_obj else "",
                "postal_address": d.postal_address or "",
                "website": d.website or "",
                "email": d.email or "",
                "phone": d.phone or "",
                "extra_info": d.extra_info or "",
                "has_corner_stamp": int(bool(getattr(d, "has_corner_stamp", False))),
                "stamp_show_short_name": int(bool(getattr(d, "stamp_show_short_name", True))),
                "stamp_show_subdivision": int(bool(getattr(d, "stamp_show_subdivision", False))),
                "stamp_show_website": int(bool(getattr(d, "stamp_show_website", True))),
                "stamp_show_email": int(bool(getattr(d, "stamp_show_email", True))),
                "stamp_show_phone": int(bool(getattr(d, "stamp_show_phone", True))),
                "prosecutor_name": pros_obj.name if pros_obj else "",
                "court_name": court_obj.name if court_obj else "",
            })

        if file_path.suffix.lower() == ".csv":
            fieldnames = [
                "name", "short_name", "agency_type", "region_name", "parent_name",
                "postal_address", "website", "email", "phone", "extra_info",
                "has_corner_stamp", "stamp_show_short_name", "stamp_show_subdivision",
                "stamp_show_website", "stamp_show_email", "stamp_show_phone",
                "prosecutor_name", "court_name",
            ]
            with file_path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
                writer.writeheader()
                for r in rows:
                    if not r["is_root_system"]:
                        writer.writerow({k: r.get(k, "") for k in fieldnames})
        else:
            file_path.write_text(
                json.dumps([r for r in rows if not r["is_root_system"]], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        return sum(1 for r in rows if not r["is_root_system"])

    @classmethod
    def import_departments(cls, session: Session, file_path: Path) -> int:
        """Импортирует подразделения и параметры углового штампа из .json или .csv с восстановлением иерархии."""
        cls.seed_defaults(session)
        if file_path.suffix.lower() == ".csv":
            with file_path.open("r", encoding="utf-8-sig", newline="") as f:
                records = list(csv.DictReader(f, delimiter=";"))
        else:
            raw = json.loads(file_path.read_text(encoding="utf-8"))
            records = raw if isinstance(raw, list) else []

        existing = {
            d.name.strip(): d
            for d in session.query(Department).filter(Department.is_deleted.is_(False)).all()
        }

        def _as_bool(val, default: bool) -> bool:
            if val is None or val == "":
                return default
            if isinstance(val, bool):
                return val
            return str(val).strip().lower() in ("1", "true", "yes", "да")

        created_or_updated = 0
        for rec in records:
            name = (rec.get("name") or "").strip()
            if not name:
                continue
            dept = existing.get(name)
            if dept is None:
                dept = Department(name=name, is_root_system=False)
                session.add(dept)
                session.flush()
                existing[name] = dept
            if not dept.is_root_system:
                dept.short_name = (rec.get("short_name") or "").strip() or dept.short_name
                dept.agency_type = (rec.get("agency_type") or "").strip() or dept.agency_type or "ovd_investigation"
                dept.region_name = (rec.get("region_name") or "").strip() or dept.region_name
                dept.postal_address = (rec.get("postal_address") or "").strip() or dept.postal_address
                dept.website = (rec.get("website") or "").strip() or dept.website
                dept.email = (rec.get("email") or "").strip() or dept.email
                dept.phone = (rec.get("phone") or "").strip() or dept.phone
                dept.extra_info = (rec.get("extra_info") or "").strip() or dept.extra_info
                dept.has_corner_stamp = _as_bool(rec.get("has_corner_stamp"), bool(dept.has_corner_stamp))
                dept.stamp_show_short_name = _as_bool(rec.get("stamp_show_short_name"), True)
                dept.stamp_show_subdivision = _as_bool(rec.get("stamp_show_subdivision"), False)
                dept.stamp_show_website = _as_bool(rec.get("stamp_show_website"), True)
                dept.stamp_show_email = _as_bool(rec.get("stamp_show_email"), True)
                dept.stamp_show_phone = _as_bool(rec.get("stamp_show_phone"), True)
                created_or_updated += 1

        for rec in records:
            name = (rec.get("name") or "").strip()
            dept = existing.get(name)
            if not dept or dept.is_root_system:
                continue
            p_name = (rec.get("parent_name") or "").strip()
            if p_name and p_name in existing and existing[p_name].id != dept.id:
                dept.parent_id = existing[p_name].id
            pr_name = (rec.get("prosecutor_name") or "").strip()
            if pr_name and pr_name in existing:
                dept.prosecutor_dept_id = existing[pr_name].id
            ct_name = (rec.get("court_name") or "").strip()
            if ct_name and ct_name in existing:
                dept.court_dept_id = existing[ct_name].id

        session.commit()
        return created_or_updated

