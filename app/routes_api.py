from decimal import Decimal
from flask import Blueprint, request, abort, jsonify
from flask_login import current_user
from .services import policz_wskazniki, dostepne_regiony, raporty_roku
from .validators import parametr_int

api_bp = Blueprint("api", __name__)


def _normalizuj_json(wartosc):
    if isinstance(wartosc, Decimal):
        return float(wartosc)
    if isinstance(wartosc, dict):
        return {k: _normalizuj_json(v) for k, v in wartosc.items()}
    if isinstance(wartosc, list):
        return [_normalizuj_json(x) for x in wartosc]
    return wartosc


@api_bp.get("/kpi")
def kpi():
    region = request.args.get("region")

    if region not in dostepne_regiony():
        abort(404, description=f"Nieznany region: {region}")

    dane = policz_wskazniki(region)
    return jsonify(_normalizuj_json(dane))


@api_bp.get("/raporty")
def raporty():
    rok = parametr_int("rok", 2020, 2030)
    return jsonify(rok=rok, raporty=_normalizuj_json(raporty_roku(rok)))

@api_bp.before_request
def wymagaj_logowania_api():
    if not current_user.is_authenticated:
        return jsonify(blad="Wymagane logowanie", kod=401), 401