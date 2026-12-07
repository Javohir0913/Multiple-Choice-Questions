from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from pydantic import BaseModel
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.answer import Answer
from app.models.faculty import Faculty
from app.models.group import Group
from app.models.subcategory import SubCategory
from app.models.test_answer import TestAnswer
from app.models.test_session import TestSession, TestSessionStatus
from app.models.user import User
from app.services.app_settings import is_registration_open, set_registration_open

router = APIRouter(tags=["settings"])

TZ = ZoneInfo("Asia/Tashkent")
STATUS_LABELS = {
    TestSessionStatus.completed: "Yakunlangan",
    TestSessionStatus.timed_out: "Vaqt tugagan",
    TestSessionStatus.in_progress: "Jarayonda",
    TestSessionStatus.cancelled: "Bekor qilingan",
}


class RegistrationStatus(BaseModel):
    registration_open: bool


@router.get("/api/settings/public", response_model=RegistrationStatus)
def public_settings(db: Session = Depends(get_db)):
    return RegistrationStatus(registration_open=is_registration_open(db))


@router.get("/api/admin/settings/registration", response_model=RegistrationStatus)
def get_registration(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    return RegistrationStatus(registration_open=is_registration_open(db))


@router.put("/api/admin/settings/registration", response_model=RegistrationStatus)
def update_registration(
    payload: RegistrationStatus, db: Session = Depends(get_db), _: User = Depends(get_current_admin)
):
    set_registration_open(db, payload.registration_open)
    return RegistrationStatus(registration_open=is_registration_open(db))


def _fmt(dt: datetime | None) -> str:
    return dt.astimezone(TZ).strftime("%Y-%m-%d %H:%M") if dt else ""


def _duration(s: TestSession) -> str:
    if not s.finished_at or not s.started_at:
        return ""
    sec = int((s.finished_at - s.started_at).total_seconds())
    return f"{sec // 60}:{sec % 60:02d}"


@router.get("/api/admin/export/results.xlsx")
def export_results(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    users = (
        db.query(User, Faculty.name, Group.name)
        .outerjoin(Faculty, Faculty.id == User.faculty_id)
        .outerjoin(Group, Group.id == User.group_id)
        .filter(User.is_admin.is_(False))
        .order_by(User.id)
        .all()
    )
    correct_by_session = dict(
        db.query(TestAnswer.session_id, func.sum(case((Answer.is_correct.is_(True), 1), else_=0)))
        .outerjoin(Answer, Answer.id == TestAnswer.selected_answer_id)
        .group_by(TestAnswer.session_id)
        .all()
    )
    sessions = (
        db.query(TestSession, SubCategory.name)
        .join(SubCategory, SubCategory.id == TestSession.subcategory_id)
        .order_by(TestSession.id)
        .all()
    )

    by_user: dict[int, list] = {}
    for s, test_name in sessions:
        correct = int(correct_by_session.get(s.id) or 0)
        pct = round(correct / s.total_questions * 100, 1) if s.total_questions else 0.0
        by_user.setdefault(s.user_id, []).append((s, test_name, correct, pct))

    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="305496")
    side = Side(style="thin", color="BFBFBF")
    border = Border(left=side, right=side, top=side, bottom=side)

    def fill_sheet(ws, header, rows, widths):
        ws.append(header)
        for c in ws[1]:
            c.font, c.fill, c.border = head_font, head_fill, border
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for r in rows:
            ws.append(r)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.border = border
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 32

    summary = []
    for u, faculty, group in users:
        attempts = by_user.get(u.id, [])
        best = None
        if attempts:
            best = max(
                attempts,
                key=lambda a: (a[2], -((a[0].finished_at or a[0].started_at) - a[0].started_at).total_seconds()),
            )
        summary.append([
            u.last_name, u.first_name, u.phone, faculty or "", group or "", _fmt(u.created_at),
            "Faol" if u.is_active else "Nofaol", len(attempts),
            best[1] if best else "Test topshirmagan",
            best[2] if best else None, best[0].total_questions if best else None,
            best[3] if best else None, _duration(best[0]) if best else "", _fmt(best[0].finished_at) if best else "",
        ])
    summary.sort(key=lambda r: (-(r[11] if r[11] is not None else -1), r[0]))
    ws = wb.active
    ws.title = "Natijalar"
    fill_sheet(
        ws,
        ["№", "Familiya", "Ism", "Telefon", "Fakultet", "Guruh", "Ro'yxatdan o'tgan", "Holat",
         "Urinishlar soni", "Test", "To'g'ri javoblar", "Jami savollar", "Foiz (%)", "Sarflangan vaqt",
         "Yakunlangan vaqti"],
        [[i] + r for i, r in enumerate(summary, 1)],
        [5, 16, 14, 15, 22, 14, 17, 9, 10, 30, 10, 10, 9, 11, 17],
    )

    user_map = {u.id: (u, f, g) for u, f, g in users}
    detail = []
    for s, test_name in sessions:
        if s.user_id not in user_map:
            continue
        u, faculty, group = user_map[s.user_id]
        correct = int(correct_by_session.get(s.id) or 0)
        pct = round(correct / s.total_questions * 100, 1) if s.total_questions else 0.0
        detail.append([
            len(detail) + 1, u.last_name, u.first_name, u.phone, faculty or "", group or "", test_name,
            STATUS_LABELS.get(s.status, str(s.status)), correct, s.total_questions, pct,
            _fmt(s.started_at), _fmt(s.finished_at), _duration(s),
        ])
    fill_sheet(
        wb.create_sheet("Barcha urinishlar"),
        ["№", "Familiya", "Ism", "Telefon", "Fakultet", "Guruh", "Test", "Holat", "To'g'ri", "Jami",
         "Foiz (%)", "Boshlangan", "Yakunlangan", "Vaqt"],
        detail,
        [5, 16, 14, 15, 22, 14, 30, 14, 8, 8, 9, 17, 17, 9],
    )

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"natijalar_{datetime.now(TZ).strftime('%Y-%m-%d_%H-%M')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
