"""Grievance storage. SQLite by default (data/grievances.db); set DATABASE_URL for Postgres."""
import secrets
from datetime import datetime

from sqlalchemy import DateTime, LargeBinary, String, Text, create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .. import config


class Base(DeclarativeBase):
    pass


class Grievance(Base):
    __tablename__ = "grievances"
    id: Mapped[int] = mapped_column(primary_key=True)
    grievance_id: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(16))
    village: Mapped[str | None] = mapped_column(String(120), nullable=True)
    scheme: Mapped[str | None] = mapped_column(String(60), nullable=True)
    transcript: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(24))
    priority: Mapped[str] = mapped_column(String(12))
    summary_mr: Mapped[str] = mapped_column(Text)
    summary_en: Mapped[str] = mapped_column(Text)
    transcript_english: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(200))
    duration: Mapped[str] = mapped_column(String(100))
    requested_action: Mapped[str] = mapped_column(Text)
    analysis_mode: Mapped[str] = mapped_column(String(20))
    audio_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)  # kept only for grievances, with consent
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


_sessions = None


def session():
    """Opens the database on first use, so the rest of the app needs no database."""
    global _sessions
    if _sessions is None:
        url = config.env("DATABASE_URL", f"sqlite:///{config.ROOT / 'data' / 'grievances.db'}")
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url[len(prefix):]
        args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        engine = create_engine(url, connect_args=args, pool_pre_ping=True)
        Base.metadata.create_all(engine)
        _sessions = sessionmaker(bind=engine, expire_on_commit=False)
    return _sessions()


def create(fields: dict, created_at: datetime) -> Grievance:
    for _ in range(6):
        with session() as s:
            # Always above the highest number used this year, so a new number can never already be taken.
            prefix = f"GRV-{created_at:%Y}-"
            top = s.scalar(select(func.max(Grievance.grievance_id)).where(Grievance.grievance_id.like(prefix + "%")))
            last = int(top.rsplit("-", 1)[1]) if top else 0
            g = Grievance(grievance_id=f"{prefix}{last + 1 + secrets.randbelow(3):05d}", created_at=created_at, **fields)
            s.add(g)
            try:
                s.commit()
                return g
            except IntegrityError:
                s.rollback()
    raise RuntimeError("could not allocate a grievance ID")
