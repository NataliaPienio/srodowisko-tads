from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for, abort
from flask_login import login_required, login_user, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager
from app.forms import LogowanieForm
from app.models import Uzytkownik

from functools import wraps

auth_bp = Blueprint("auth", __name__)
SKROT_ATRAPY = generate_password_hash("atrapa")


def adres_powrotu() -> str:
    cel = request.args.get("next", "")
    if cel.startswith("/") and not cel.startswith("//") and "\\" not in cel:
        return cel
    return url_for("panel.index")


def zweryfikuj(uzytkownik: Uzytkownik | None, haslo: str) -> bool:
    if uzytkownik is None:
        check_password_hash(SKROT_ATRAPY, haslo)
        return False
    return uzytkownik.sprawdz_haslo(haslo)


@login_manager.user_loader
def wczytaj_uzytkownika(id_uzytkownika: str) -> Uzytkownik | None:
    return db.session.get(Uzytkownik, int(id_uzytkownika))


@auth_bp.route("/logowanie", methods=["GET", "POST"])
def logowanie():
    formularz = LogowanieForm()
    if formularz.validate_on_submit():
        uzytkownik = db.session.scalar(
            db.select(Uzytkownik).where(Uzytkownik.login == formularz.login.data)
        )
        if zweryfikuj(uzytkownik, formularz.haslo.data) and uzytkownik.is_active:
            login_user(uzytkownik, remember=formularz.zapamietaj.data)
            flash(f"Zalogowano jako {uzytkownik.login}", "success")
            return redirect(adres_powrotu(), 303)

        current_app.logger.warning(
            "Nieudane logowanie dla użytkownika: %s", formularz.login.data
        )
        flash("Nieprawidłowy login albo hasło", "danger")
        return render_template("auth/login.html", formularz=formularz), 401

    status = 422 if formularz.errors else 200
    return render_template("auth/login.html", formularz=formularz), status


@auth_bp.post("/wylogowanie")
@login_required
def wylogowanie():
    logout_user()
    flash("Wylogowano", "info")
    return redirect(url_for("panel.index"), 303)

def rola_wymagana(*role):
    def dekorator(funkcja):
        @wraps(funkcja)
        @login_required
        def opakowana(*args, **kwargs):
            if not current_user.is_authenticated or not current_user.ma_role(*role):
                abort(403)
            return funkcja(*args, **kwargs)

        return opakowana

    return dekorator