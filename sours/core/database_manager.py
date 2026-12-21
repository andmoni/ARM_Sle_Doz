#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from typing import Optional, Tuple, List, Type
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker, Session

from sours.core.app_config import AppConfig
from sours.core.settings_service import SettingsService
from sours.models.base import Base
from sours.models.department import Department
from sours.models.employee import Employee
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.crime_episode import CrimeEpisode
from sours.models.case_decision import CaseDecision
from sours.models.case_group import CaseGroup
from sours.models.participant import Participant
from sours.models.inspection import Inspection
from sours.models.examination import Examination
from sours.models.evidence import Evidence
from sours.models.case_inventory import CaseInventory
from sours.models.work_plan import WorkPlan
from sours.models.supervisor_instruction import SupervisorInstruction
from sours.models.inspection_material import InspectionMaterial
from sours.models.material_decision import MaterialDecision
from sours.models.audit_log import AuditLog

SYNC_MODELS: List[Type] = [
    Department,
    Employee,
    User,
    CriminalCase,
    CrimeEpisode,
    CaseDecision,
    CaseGroup,
    Participant,
    Inspection,
    Examination,
    Evidence,
    CaseInventory,
    WorkPlan,
    SupervisorInstruction,
    InspectionMaterial,
    MaterialDecision,
    AuditLog,
]

AUTO_MIGRATIONS = [
    ("employees", "prosecutor_department_id", "VARCHAR(36)"),
    ("employees", "prosecutor_fio", "VARCHAR(150)"),
    ("employees", "court_department_id", "VARCHAR(36)"),
    ("employees", "court_head_fio", "VARCHAR(150)"),
    ("criminal_cases", "damage_amount", "FLOAT DEFAULT 0.0"),
    ("criminal_cases", "suspended_operations_amount", "FLOAT DEFAULT 0.0"),
    ("criminal_cases", "seized_property_amount", "FLOAT DEFAULT 0.0"),
    ("criminal_cases", "compensated_damage_amount", "FLOAT DEFAULT 0.0"),
    ("examinations", "expected_date", "DATE"),
    ("examinations", "request_type", "VARCHAR(30) DEFAULT 'examination'"),
    ("work_plans", "duration_minutes", "INTEGER DEFAULT 60"),
    ("work_plans", "participant_id", "VARCHAR(36)"),
    ("work_plans", "room_number", "VARCHAR(40)"),
    ("departments", "is_root_system", "BOOLEAN DEFAULT 0"),
    ("departments", "website", "VARCHAR(200)"),
    ("departments", "email", "VARCHAR(150)"),
    ("departments", "phone", "VARCHAR(150)"),
    ("departments", "extra_info", "TEXT"),
    ("departments", "chief_employee_id", "VARCHAR(36)"),
    ("departments", "prosecutor_dept_id", "VARCHAR(36)"),
    ("departments", "court_dept_id", "VARCHAR(36)"),
    ("departments", "has_corner_stamp", "BOOLEAN DEFAULT 0"),
    ("departments", "heraldic_image_path", "VARCHAR(350)"),
    ("departments", "stamp_show_short_name", "BOOLEAN DEFAULT 1"),
    ("departments", "stamp_show_subdivision", "BOOLEAN DEFAULT 0"),
    ("departments", "stamp_show_website", "BOOLEAN DEFAULT 1"),
    ("departments", "stamp_show_email", "BOOLEAN DEFAULT 1"),
    ("departments", "stamp_show_phone", "BOOLEAN DEFAULT 1"),
    ("inspection_materials", "crime_end_datetime", "DATETIME"),
    ("inspection_materials", "service_unit", "VARCHAR(200)"),
    ("inspection_materials", "checker_employee_info", "VARCHAR(300)"),
    ("criminal_cases", "initiated_in_division", "VARCHAR(400)"),
    ("criminal_cases", "suspected_person_text", "VARCHAR(300)"),
    ("criminal_cases", "source_material_id", "VARCHAR(36)"),

]

class DatabaseManager:
    """Менеджер подключений SQLite (Offline-First) и PostgreSQL с автомиграцией и синхронизацией."""

    _instance: Optional["DatabaseManager"] = None

    def __init__(self, pg_url: Optional[str] = None):
        self.pg_url = pg_url or SettingsService.get_postgres_url()
        self.local_engine = create_engine(AppConfig.LOCAL_DB_URL, future=True)
        self.LocalSession = sessionmaker(bind=self.local_engine, expire_on_commit=False)
        self.pg_engine = None
        self.PgSession = None
        self._init_pg_engine(self.pg_url)

    @classmethod
    def instance(cls) -> "DatabaseManager":
        """Возвращает синглтон-экземпляр менеджера баз данных."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _init_pg_engine(self, url: str) -> None:
        """Инициализирует пул подключений к серверу PostgreSQL."""
        try:
            self.pg_url = url
            self.pg_engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3}, future=True)
            self.PgSession = sessionmaker(bind=self.pg_engine, expire_on_commit=False)
        except Exception:
            self.pg_engine = None
            self.PgSession = None
    def reconfigure_server(self, pg_url: str) -> None:
        """Перенастраивает подключение к серверу PostgreSQL после изменения настроек."""
        self._init_pg_engine(pg_url)

    def _run_auto_migrations(self, engine) -> None:
        """Выполняет безопасное добавление недостающих столбцов в существующую базу данных."""
        insp = inspect(engine)
        existing_tables = set(insp.get_table_names())
        with engine.begin() as conn:
            for table_name, col_name, col_ddl in AUTO_MIGRATIONS:
                if table_name not in existing_tables:
                    continue
                cols = {c["name"] for c in insp.get_columns(table_name)}
                if col_name not in cols:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))

    def init_local_db(self) -> None:
        """Создаёт таблицы локальной БД SQLite и применяет автоматические миграции."""
        AppConfig.DATA_DIR.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(self.local_engine)
        self._run_auto_migrations(self.local_engine)

    def init_db(self) -> None:
        """Создаёт таблицы в подключённой целевой БД PostgreSQL."""
        if self.pg_engine is not None:
            Base.metadata.create_all(self.pg_engine)
            self._run_auto_migrations(self.pg_engine)

    def get_session(self) -> Session:
        """Возвращает сессию для работы с локальной базой данных SQLite."""
        return self.LocalSession()

    def check_connection(self) -> bool:
        """Проверяет сетевую доступность сервера PostgreSQL."""
        if self.pg_engine is None:
            return False
        try:
            with self.pg_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def sync_databases(self) -> Tuple[bool, str]:
        """Выполняет двустороннюю синхронизацию локальной БД SQLite и сервера PostgreSQL."""
        if not self.check_connection() or self.PgSession is None:
            return False, "Сервер PostgreSQL недоступен. Работа продолжена в автономном режиме (SQLite)."

        try:
            Base.metadata.create_all(self.pg_engine)
            self._run_auto_migrations(self.pg_engine)
            local_s = self.LocalSession()
            remote_s = self.PgSession()

            synced_records = 0
            for model in SYNC_MODELS:
                local_rows = {r.id: r for r in local_s.query(model).all()}
                remote_rows = {r.id: r for r in remote_s.query(model).all()}
                mapper = inspect(model)
                cols = [c.key for c in mapper.column_attrs]

                for rec_id, l_obj in local_rows.items():
                    r_obj = remote_rows.get(rec_id)
                    if r_obj is None:
                        data = {c: getattr(l_obj, c) for c in cols}
                        remote_s.add(model(**data))
                        synced_records += 1
                    elif l_obj.updated_at and r_obj.updated_at and l_obj.updated_at > r_obj.updated_at:
                        for c in cols:
                            if c != "id":
                                setattr(r_obj, c, getattr(l_obj, c))
                        synced_records += 1

                for rec_id, r_obj in remote_rows.items():
                    l_obj = local_rows.get(rec_id)
                    if l_obj is None:
                        data = {c: getattr(r_obj, c) for c in cols}
                        local_s.add(model(**data))
                        synced_records += 1
                    elif r_obj.updated_at and l_obj.updated_at and r_obj.updated_at > l_obj.updated_at:
                        for c in cols:
                            if c != "id":
                                setattr(l_obj, c, getattr(r_obj, c))
                        synced_records += 1

            remote_s.commit()
            local_s.commit()
            remote_s.close()
            local_s.close()
            return True, f"Синхронизация с сервером PostgreSQL выполнена (обновлено записей: {synced_records})."
        except Exception as exc:
            return False, f"Ошибка синхронизации с PostgreSQL: {exc}"
