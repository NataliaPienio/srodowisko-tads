from datetime import date, datetime
from decimal import Decimal

from flask_login import UserMixin
from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class Uzytkownik(db.Model, UserMixin):
    __tablename__ = "uzytkownik"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    skrot_hasla: Mapped[str] = mapped_column(String(255), nullable=False)
    rola: Mapped[str] = mapped_column(String(20), default="analityk", nullable=False)
    aktywne: Mapped[bool] = mapped_column(default=True, nullable=False)

    raporty: Mapped[list["Raport"]] = relationship(back_populates="autor")

    def ustaw_haslo(self, haslo: str) -> None:
        self.skrot_hasla = generate_password_hash(haslo)

    def sprawdz_haslo(self, haslo: str) -> bool:
        return check_password_hash(self.skrot_hasla, haslo)

    @property
    def is_active(self) -> bool:
        return self.aktywne

    def ma_role(self, *role: str) -> bool:
        return self.rola in role

    def __repr__(self) -> str:
        return f"<Uzytkownik {self.login} ({self.rola})>"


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
    autor_id: Mapped[int | None] = mapped_column(
        ForeignKey("uzytkownik.id"),
        nullable=True,
        default=None,
    )

    autor: Mapped["Uzytkownik | None"] = relationship(back_populates="raporty")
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
