#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 12.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import base64
import os
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

class CryptoHelper:
    """Единый криптографический модуль AES-256 (Fernet + PBKDF2-SHA256) для архивов и пакетов обмена."""

    ITERATIONS = 200_000

    @classmethod
    def _derive_cipher(cls, password: str, salt: bytes) -> Fernet:
        """Вырабатывает ключ AES-256 из пароля и 16-байтной соли."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=cls.ITERATIONS,
        )
        return Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8"))))

    @classmethod
    def encrypt_bytes(cls, raw_data: bytes, password: str, magic_header: bytes) -> bytes:
        """Шифрует байтовый массив с добавлением сигнатуры формата и случайной 16-байтной соли."""
        salt = os.urandom(16)
        cipher = cls._derive_cipher(password, salt)
        return magic_header + salt + cipher.encrypt(raw_data)

    @classmethod
    def decrypt_bytes(cls, blob: bytes, password: str, magic_header: bytes, error_msg: str) -> bytes:
        """Проверяет заголовок и расшифровывает защищённый контейнер."""
        min_len = len(magic_header) + 17
        if not blob.startswith(magic_header) or not (len(blob) >= min_len):
            raise ValueError("Некорректный формат или заголовок защищённого файла.")
        salt_start = len(magic_header)
        salt = blob[salt_start : salt_start + 16]
        cipher = cls._derive_cipher(password, salt)
        try:
            return cipher.decrypt(blob[salt_start + 16 :])
        except Exception as exc:
            raise ValueError(error_msg) from exc
