"""ORM models — Assessment and Control tables."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Float, Integer, String, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class Assessment(Base):
    """Stores a historical risk assessment snapshot."""

    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    lef: Mapped[float] = mapped_column(Float, nullable=False)
    lm_mean: Mapped[float] = mapped_column(Float, nullable=False)
    lm_std: Mapped[float] = mapped_column(Float, nullable=False)
    eal: Mapped[float] = mapped_column(Float, nullable=False)
    var_95: Mapped[float] = mapped_column(Float, nullable=False)
    cvar_95: Mapped[float] = mapped_column(Float, nullable=False)


class Control(Base):
    """A security control that can be selected by the optimizer."""

    __tablename__ = "controls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    effectiveness: Mapped[float] = mapped_column(Float, nullable=False)

