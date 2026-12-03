import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func
from sqlalchemy.orm import Session, selectinload

from .models import Enquiry, EnquiryLog
from ..schemas import EnquiryRequest


def create_enquiry(db: Session, data: EnquiryRequest) -> Enquiry:
    """Create a new enquiry and automatically attach the initial 'received' audit log."""
    new_enquiry = Enquiry(
        name=data.name,
        email=data.email,
        message=data.message,
        logs=[
            EnquiryLog(
                status="received",
                sent_confirmation_email=False,
                is_human=True,
            )
        ],
    )
    db.add(new_enquiry)
    db.commit()
    db.refresh(new_enquiry)
    return new_enquiry


def create_log(
    db: Session,
    status: str,
    enquiry_id: uuid.UUID | None = None,
    sent_confirmation_email: bool = False,
    is_human: bool = True,
    error_message: str | None = None,
) -> EnquiryLog:
    """Create and persist a new audit log entry."""
    log_entry = EnquiryLog(
        enquiry_id=enquiry_id,
        status=status,
        sent_confirmation_email=sent_confirmation_email,
        is_human=is_human,
        error_message=error_message,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def is_in_cooldown(db: Session, email: str, minutes: int = 5) -> bool:
    """Check if the given email has submitted an enquiry within the cooldown window."""
    cooldown_limit = datetime.now(UTC) - timedelta(minutes=minutes)
    normalized_email = email.strip().lower()
    return (
        db.query(Enquiry)
        .filter(
            func.lower(Enquiry.email) == normalized_email,
            Enquiry.received_at >= cooldown_limit,
        )
        .first()
        is not None
    )


def get_enquiries(db: Session, skip: int = 0, limit: int = 50):
    return (
        db.query(Enquiry)
        .options(selectinload(Enquiry.logs))
        .order_by(Enquiry.received_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

def get_admin_stats(db: Session) -> dict:
    """Get high-level counts for the dashboard cards."""
    total_enquiries = db.query(func.count(Enquiry.id)).scalar() or 0
    emails_sent, emails_failed, bots_blocked = db.query(
        func.coalesce(
            func.sum(case((EnquiryLog.sent_confirmation_email.is_(True), 1), else_=0)),
            0,
        ),
        func.coalesce(
            func.sum(case((EnquiryLog.status == "email_failed", 1), else_=0)),
            0,
        ),
        func.coalesce(
            func.sum(case((EnquiryLog.status == "bot_blocked", 1), else_=0)),
            0,
        ),
    ).one()

    return {
        "total_enquiries": int(total_enquiries),
        "emails_sent": int(emails_sent),
        "emails_failed": int(emails_failed),
        "bots_blocked": int(bots_blocked),
    }

def get_bot_logs(db: Session, skip: int = 0, limit: int = 50) -> list[EnquiryLog]:
    return(
        db.query(EnquiryLog)
        .filter(EnquiryLog.is_human == False)
        .order_by(EnquiryLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )