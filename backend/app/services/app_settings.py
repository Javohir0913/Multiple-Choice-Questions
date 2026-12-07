from sqlalchemy.orm import Session

from app.models.app_setting import AppSetting

REGISTRATION_OPEN_KEY = "registration_open"


def is_registration_open(db: Session) -> bool:
    row = db.get(AppSetting, REGISTRATION_OPEN_KEY)
    return row is None or row.value == "true"  # open by default


def set_registration_open(db: Session, is_open: bool) -> None:
    row = db.get(AppSetting, REGISTRATION_OPEN_KEY)
    value = "true" if is_open else "false"
    if row is None:
        db.add(AppSetting(key=REGISTRATION_OPEN_KEY, value=value))
    else:
        row.value = value
    db.commit()
