#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 13.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import unittest
from datetime import datetime, date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sours.models
import sours.core.database_manager
from sours.models.base import Base
from sours.models.department import Department
from sours.models.employee import Employee
from sours.models.user import User
from sours.models.case_inventory import CaseInventory
from sours.models.work_plan import WorkPlan
from sours.services.auth_service import AuthService
from sours.services.case_service import CaseService
from sours.services.material_service import MaterialService
from sours.services.inventory_service import InventoryService
from sours.services.uk_jurisdiction_service import UkJurisdictionService
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.testimony_converter import TestimonyConverter

class ArmFullSuiteTest(unittest.TestCase):
    """Комплексный модульный тест основных подсистем АРМ Следователя (Дознавателя)."""

    def setUp(self):
        """Создаёт изолированную тестовую БД SQLite в памяти и учётную запись следователя."""
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        SessionLocal = sessionmaker(bind=self.engine)
        self.session = SessionLocal()

        dept = Department(name="СО по Первореченскому району", short_name="СО", agency_type="ovd_investigation")
        self.session.add(dept)
        self.session.flush()

        emp = Employee(
            last_name="Иванов",
            first_name="Иван",
            middle_name="Иванович",
            rank="майор юстиции",
            position="старший следователь",
            department_id=dept.id,
        )
        self.session.add(emp)
        self.session.flush()

        self.user = User(
            login="test_inv",
            password_hash=AuthService.hash_password("12345"),
            role="investigator",
            employee_id=emp.id,
            is_active=True,
        )
        self.session.add(self.user)
        self.session.commit()

    def tearDown(self):
        """Закрывает тестовую сессию базы данных."""
        self.session.close()
        self.engine.dispose()

    def test_01_uk_code_and_deadlines(self):
        """Проверяет 7-значное кодирование статей УК РФ и расчёт календарных сроков по ст. 128 УПК РФ."""
        code = UkJurisdictionService.encode_uk_code("228.1", "4")
        self.assertEqual(code, 2280140)
        art, part = UkJurisdictionService.decode_uk_code(code)
        self.assertEqual((art, part), ("228.1", "4"))

        dl = DeadlineCalculator.add_months(date(2026, 12, 31), 2)
        self.assertEqual(dl, date(2027, 2, 28))

    def test_02_material_plan_inventory_and_case_conversion(self):
        """Проверяет создание КУСП с планом проверки и описью, продления и возбуждение УД."""
        mat = MaterialService.save_material(
            self.session,
            None,
            {
                "kusp_number": "1045",
                "kusp_datetime": datetime(2026, 12, 10, 11, 0),
                "applicant": "Петров П.П.",
                "uk_code": 1580002,
                "summary": "Тайное хищение имущества",
            },
            self.user.employee_id,
        )
        # Проверяем, что базовый план проверки из 5 пунктов создался автоматически
        plans = self.session.query(WorkPlan).filter(WorkPlan.material_id == mat.id).all()
        self.assertEqual(len(plans), 5)

        # Добавляем позицию в опись материала КУСП
        inv = CaseInventory(material_id=mat.id, document_title="Рапорт об обнаружении признаков преступления", pages_count=2)
        self.session.add(inv)
        self.session.flush()
        InventoryService.recalculate_all_volumes(self.session, material_id=mat.id)
        self.assertEqual((inv.volume_number, inv.page_start, inv.page_end), (1, 1, 2))

        # Продлеваем срок проверки до 10 суток и проверяем запрет повторного продления до 10 суток
        MaterialService.add_decision(self.session, mat, {"decision_type": "extend_10"}, self.user.employee_id)
        with self.assertRaises(ValueError):
            MaterialService.add_decision(self.session, mat, {"decision_type": "extend_10"}, self.user.employee_id)

        # Возбуждаем уголовное дело из материала КУСП и проверяем перенос плана и описи
        case = MaterialService.convert_material_to_case(
            self.session, mat, "12601050001000099", datetime(2026, 12, 13, 15, 0),
            "г. Владивосток", "preliminary_investigation", False, self.user
        )
        self.assertEqual(mat.status, "case_initiated")
        self.assertEqual(inv.case_id, case.id)

    def test_03_inventory_250_pages_split_and_converter(self):
        """Проверяет автоматическую разбивку описи по 250 листов и конвертер 1-го лица в 3-е."""
        case = CaseService.create_new_case(
            self.session,
            {
                "case_number": "12601050001000100",
                "initiation_datetime": datetime(2026, 12, 13, 10, 0),
                "initiation_place": "г. Владивосток",
                "short_summary": "Тестовое дело",
                "investigation_form": "preliminary_investigation",
            },
            {"kusp_number": "2001", "uk_code": 1580001},
            self.user,
        )
        self.session.add(CaseInventory(case_id=case.id, document_title="Том 1 материал", pages_count=245))
        it2 = CaseInventory(case_id=case.id, document_title="Том 2 постановление", pages_count=12)
        self.session.add(it2)
        self.session.flush()
        InventoryService.recalculate_all_volumes(self.session, case_id=case.id)
        self.assertEqual((it2.volume_number, it2.page_start, it2.page_end), (2, 1, 12))

        res = TestimonyConverter.convert_to_third_person("Я пришёл домой и увидел открытую дверь.", "M")
        self.assertIn("Он пришёл", res)

if __name__ == "__main__":
    unittest.main()
