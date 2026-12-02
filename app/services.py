import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import io

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from .extensions import db
from .models import Raport, Zamowienie

WYMAGANE_KOLUMNY = {"data", "region", "przychod", "koszt"}


def _zaokrąglij_marze(przychod, koszt):
    if przychod == 0:
        return Decimal("0")
    return ((przychod - koszt) / przychod).quantize(Decimal("0.0001"))


def _raport_na_slownik(raport):
    return {
        "id": raport.id,
        "rok": raport.rok,
        "region": raport.region,
        "uwagi": raport.uwagi or "",
        "szczegoly": bool(raport.szczegoly),
        "autor_id": raport.autor_id,
        "utworzono": raport.utworzono.isoformat() if raport.utworzono else None,
    }

def wczytaj_zamowienia(sciezka):
    zamowienia = []
    with open(sciezka, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_clean = {k.strip(): v.strip() for k, v in row.items()}
            zamowienia.append({
                "data": row_clean["data"],
                "region": row_clean["region"],
                "przychod": float(row_clean["przychod"]),
                "koszt": float(row_clean["koszt"]),
            })
    return zamowienia


def dostepne_regiony():
    wiersze = (
        db.session.query(Zamowienie.region)
        .distinct()
        .order_by(Zamowienie.region.asc())
        .all()
    )
    return [r[0] for r in wiersze]


def policz_wskazniki(region=None, rok=None):
    zapytanie = db.session.query(
        func.count(Zamowienie.id).label("liczba"),
        func.coalesce(func.sum(Zamowienie.przychod), Decimal("0")).label("przychod"),
        func.coalesce(func.sum(Zamowienie.koszt), Decimal("0")).label("koszt"),
    )

    if region:
        zapytanie = zapytanie.filter(Zamowienie.region == region)

    if rok is not None:
        rok_int = int(rok)
        data_od = date(rok_int, 1, 1)
        data_do = date(rok_int + 1, 1, 1)
        zapytanie = zapytanie.filter(
            Zamowienie.data >= data_od,
            Zamowienie.data < data_do,
        )

    liczba, przychod, koszt = zapytanie.one()
    przychod_dec = Decimal(str(przychod))
    koszt_dec = Decimal(str(koszt))
    marza = _zaokrąglij_marze(przychod_dec, koszt_dec)

    return {
        "region": region,
        "liczba_zamowien": int(liczba),
        "przychod": przychod_dec,
        "koszt": koszt_dec,
        "marza": marza,
    }


def zestawienie_regionow():
    wiersze = (
        db.session.query(
            Zamowienie.region.label("region"),
            func.count(Zamowienie.id).label("liczba"),
            func.coalesce(func.sum(Zamowienie.przychod), Decimal("0")).label("przychod"),
            func.coalesce(func.sum(Zamowienie.koszt), Decimal("0")).label("koszt"),
        )
        .group_by(Zamowienie.region)
        .order_by(Zamowienie.region.asc())
        .all()
    )

    wynik = []
    for region, liczba, przychod, koszt in wiersze:
        przychod_dec = Decimal(str(przychod))
        koszt_dec = Decimal(str(koszt))
        wynik.append({
            "region": region,
            "liczba_zamowien": int(liczba),
            "przychod": przychod_dec,
            "koszt": koszt_dec,
            "marza": _zaokrąglij_marze(przychod_dec, koszt_dec),
        })
    return wynik


def zapisz_raport(rok, region, uwagi="", szczegoly=False, autor_id=None):
    rekord = Raport(
        rok=int(rok),
        region=str(region),
        uwagi=str(uwagi or ""),
        szczegoly=bool(szczegoly),
        autor_id=autor_id,
    )
    db.session.add(rekord)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None
    return rekord


def wykaz_raportow():
    raporty = (
        Raport.query.order_by(Raport.rok.desc(), Raport.region.asc(), Raport.id.desc())
        .all()
    )
    return [_raport_na_slownik(r) for r in raporty]


def raporty_roku(rok):
    raporty = (
        Raport.query.filter_by(rok=int(rok))
        .order_by(Raport.region.asc(), Raport.id.desc())
        .all()
    )
    return [_raport_na_slownik(r) for r in raporty]


def wczytaj_zbior(strumien):
    zawartosc = strumien.read().decode("utf-8")
    czytnik = csv.DictReader(io.StringIO(zawartosc))

    brak = WYMAGANE_KOLUMNY - set(czytnik.fieldnames or [])
    if brak:
        raise ValueError("brak kolumn: " + ", ".join(sorted(brak)))

    zapisane = 0
    numer = 1
    try:
        for numer, w in enumerate(czytnik, start=2):
            w_clean = {
                (k.strip() if k else k): (v.strip() if isinstance(v, str) else v)
                for k, v in w.items()
            }
            data_zamowienia = date.fromisoformat(w_clean["data"])
            region = w_clean["region"]
            if not region:
                raise ValueError("brak regionu")
            przychod = Decimal(w_clean["przychod"])
            koszt = Decimal(w_clean["koszt"])
            if przychod.is_nan() or przychod.is_infinite() or koszt.is_nan() or koszt.is_infinite():
                raise InvalidOperation("niepoprawna liczba")

            zamowienie = Zamowienie(
                data=data_zamowienia,
                region=region,
                przychod=przychod,
                koszt=koszt,
            )
            db.session.add(zamowienie)
            zapisane += 1

        db.session.commit()
    except (ValueError, InvalidOperation, TypeError) as blad:
        db.session.rollback()
        raise ValueError(f"wiersz {numer}: niepoprawna data lub liczba") from blad

    return zapisane