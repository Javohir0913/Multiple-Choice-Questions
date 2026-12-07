from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status

from app.models.subcategory import SubCategory

TZ = ZoneInfo("Asia/Tashkent")


def has_ended(sub: SubCategory) -> bool:
    return bool(sub.available_until and datetime.now(timezone.utc) > sub.available_until)


def ensure_within_window(sub: SubCategory) -> None:
    """Rejects starting/re-entering a test outside its scheduled window."""
    now = datetime.now(timezone.utc)
    if sub.available_from and now < sub.available_from:
        starts = sub.available_from.astimezone(TZ).strftime("%d.%m.%Y %H:%M")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Test hali boshlanmagan. Boshlanish vaqti: {starts}",
        )
    if sub.available_until and now > sub.available_until:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Test vaqti tugagan")
