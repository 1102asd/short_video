from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


@lru_cache(maxsize=16)
def _cipher(key_path: str) -> Fernet:
    path = Path(key_path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(Fernet.generate_key())
    return Fernet(path.read_bytes().strip())


def encrypt_secret(value: str, settings) -> str:
    cipher = _cipher(str(settings.storage_dir / ".provider_key"))
    return cipher.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str | None, settings) -> str:
    if not value:
        return ""
    cipher = _cipher(str(settings.storage_dir / ".provider_key"))
    try:
        return cipher.decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("模型密钥无法解密，请重新填写") from exc
