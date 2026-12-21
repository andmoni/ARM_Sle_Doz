#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 14.12.2026
Last_edit: 14.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
import tempfile
import unittest
from datetime import datetime, date
from pathlib import Path
from docx import Document
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sours.core.database_manager  # noqa: F401
from sours.models.base import Base
from sours.models.department import Department
from sours.models.employee import Employee
from sours.models.user import User
from sours.models.participant import Participant
from sours.models.case_inventory import CaseInventory
from sours.core.settings_service import SettingsService
from sours.services.auth_service import AuthService
from sours.services.case_service import CaseService
from sours.services.material_service import MaterialService
from sours.services.template_initializer import TemplateInitializer
from sours.services.document_generator import DocumentGenerator
from sours.services.character_request_service import CharacterRequestService
from sours.services.case_special_docs import CaseSpecialDocsService
from sours.services.report_service import ReportService

class DocxGenerationTest(unittest.TestCase):
    """Проверка генерации всех типов процессуальных документов .docx после рефакторинга."""

    def setUp(self):
        """Создаёт временную папку экспорта и тестовую БД в памяти."""
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="arm_docx_test_"))
        self._orig_export_dir = SettingsService.load().get("export_dir")
        SettingsService.save({"export_dir": str(self.tmp_dir)})

        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        SessionLocal = sessionmaker(bind=self.engine)
        self.session = SessionLocal()

        dept = Department(name="СО по г. Владивостоку", short_name="СО", agency_type="ovd_investigation")
        self.session.add(dept)
        self.session.flush()

        emp = Employee(
            last_name="Смирнов",
            first_name="Алексей",
            middle_name="Петрович",
            rank="капитан юстиции",
            position="следователь",
            department_id=dept.id,
        )
        self.session.add(emp)
        self.session.flush()

        self.user = User(
            login="doc_tester",
            password_hash=AuthService.hash_password("12345"),
            role="chief",
            employee_id=emp.id,
            is_active=True,
        )
        self.session.add(self.user)
        self.session.commit()

        TemplateInitializer.ensure_default_templates()

    def tearDown(self):
        """Восстанавливает исходный каталог экспорта и удаляет временную папку тестов."""
        if self._orig_export_dir:
            SettingsService.save({"export_dir": self._orig_export_dir})
        self.session.close()
        self.engine.dispose()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _assert_valid_docx(self, path: Path):
        """Проверяет существование файла, ненулевой размер и корректное чтение через python-docx."""
        self.assertTrue(path.exists(), f"Файл не создан: {path}")
        self.assertGreater(path.stat().st_size, 2000, f"Подозрительно малый размер файла: {path}")
        doc = Document(str(path))
        self.assertTrue(len(doc.paragraphs) > 0 or len(doc.tables) > 0)

    def test_all_document_generators(self):
        """Тестирует генерацию шаблонов, повесток, запросов характеристик, описи, обложки и справок."""
        case = CaseService.create_new_case(
            self.session,
            {
                "case_number": "12601050001000777",
                "initiation_datetime": datetime(2026, 12, 14, 10, 0),
                "initiation_place": "г. Владивосток",
                "short_summary": "Кража телефона",
                "investigation_form": "preliminary_investigation",
            },
            {"kusp_number": "5501", "uk_code": 1580002},
            self.user,
        )
        part = Participant(
            case_id=case.id,
            role_type="witness",
            full_name="Кузнецов Сергей Николаевич",
            birth_date=date(1992, 5, 14),
            registration_address="г. Владивосток, ул. Светланская, д. 10",
        )
        self.session.add(part)
        self.session.add(CaseInventory(case_id=case.id, document_title="Постановление о ВУД", pages_count=2))
        self.session.commit()

        # 1. Повестка на допрос
        p_summons = DocumentGenerator.generate_summons_docx(
            case, part, datetime(2026, 12, 16, 14, 30), self.user, "каб. 204"
        )
        self._assert_valid_docx(p_summons)

        # 2. Запросы характеризующего материала
        req_files = CharacterRequestService.generate_requests_for_participant(
            self.session, case, part, ["ic_conviction", "uup_residence"], self.user
        )
        self.assertEqual(len(req_files), 2)
        for rf in req_files:
            self._assert_valid_docx(rf)

        # 3. Спецдокументы дела (обложка, опись, хронометраж, свод доказательств)
        self._assert_valid_docx(CaseSpecialDocsService.generate_cover_docx(self.session, case))
        self._assert_valid_docx(CaseSpecialDocsService.generate_inventory_docx(self.session, case))
        self._assert_valid_docx(CaseSpecialDocsService.generate_chronometry_docx(self.session, case))
        self._assert_valid_docx(ReportService.generate_court_references_docx(self.session, case))

        # 4. Материал КУСП: извещение и постановление об отмене отказа в ВУД
        mat = MaterialService.save_material(
            self.session,
            None,
            {"kusp_number": "5502", "kusp_datetime": datetime(2026, 12, 14, 9, 0), "summary": "Проверка"},
            self.user.employee_id,
        )
        dec = MaterialService.add_decision(
            self.session, mat, {"decision_type": "cancel_refusal", "notes": "Неполнота проверки"}, self.user.employee_id
        )
        self._assert_valid_docx(MaterialService.generate_cancel_refusal_docx(mat, dec, self.user, 10))
        self._assert_valid_docx(
            DocumentGenerator.generate_kusp_notice_docx(mat, part, datetime(2026, 12, 15, 11, 0), self.user, "каб. 12")
        )

if __name__ == "__main__":
    unittest.main()
