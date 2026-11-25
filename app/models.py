from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .extensions import db


class Raport(db.Model):
    __tablename__ = "raport"
    __table_args__ = (
        UniqueConstraint("rok", "region", name="uq_raport_rok_region"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    rok: Mapped[int] = mapped_column(index=True, nullable=False)
    region: Mapped[str] = mapped_column(String(2), nullable=False)
    utworzono: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )
    uwagi: Mapped[str | None] = mapped_column(String)
    szczegoly: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )

    zamowienia: Mapped[list["Zamowienie"]] = relationship(
        back_populates="raport"
    )

    def __repr__(self) -> str:
        return f"<Raport {self.rok} {self.region}>"


class Zamowienie(db.Model):
    __tablename__ = "zamowienie"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    region: Mapped[str] = mapped_column(String(2), index=True, nullable=False)
    przychod: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    koszt: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    raport_id: Mapped[int | None] = mapped_column(ForeignKey("raport.id"))

    raport: Mapped["Raport | None"] = relationship(
        back_populates="zamowienia"
    )