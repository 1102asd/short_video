from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AppSetting, utcnow


def get_setting(session: Session, key: str, default: str = "") -> str:
    setting = session.get(AppSetting, key)
    return setting.value if setting else default


def set_setting(session: Session, key: str, value: str) -> None:
    setting = session.get(AppSetting, key)
    if setting is None:
        setting = AppSetting(key=key, value=value)
        session.add(setting)
    else:
        setting.value = value
        setting.updated_at = utcnow()
    session.commit()
