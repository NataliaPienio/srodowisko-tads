from datetime import date

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from .auth import rola_wymagana
from .extensions import db
from .forms import FiltrForm, RaportForm, ZbiorForm
from .models import Raport
from .services import (
    dostepne_regiony,
    policz_wskazniki,
    raporty_roku,
    wczytaj_zbior,
    wykaz_raportow,
    zapisz_raport,
    zestawienie_regionow,
)

panel_bp = Blueprint("panel", __name__)

ROK_DOMYSLNY = 2026


def _sprawdz_dostep_do_raportu(rekord):
    if rekord is None:
        abort(404)
    if not current_user.ma_role("kierownik") and rekord.autor_id != current_user.id:
        abort(404)


@panel_bp.get("/")
def index():
    return render_template(
        "index.html",
        liczba_raportow=len(wykaz_raportow()) if current_user.is_authenticated else 0,
        zestawienie=zestawienie_regionow() if current_user.is_authenticated else [],
        dzisiaj=date.today(),
    )


@panel_bp.get("/kpi")
@login_required
def kpi():
    formularz = FiltrForm(request.args)
    formularz.region.choices = [("", "wszystkie")] + [(r, r) for r in dostepne_regiony()]

    region = rok = None
    if formularz.validate():
        region = formularz.region.data or None
        rok = formularz.rok.data
    else:
        flash("Kryteria zawężenia zostały pominięte", "warning")

    dane = policz_wskazniki(region, rok)
    current_app.logger.info("Obliczono wskaźniki dla regionu %s", dane["region"])

    return render_template(
        "panel.html",
        formularz=formularz,
        wskazniki=dane,
        zestawienie=zestawienie_regionow(),
        dzisiaj=date.today(),
    )


@panel_bp.get("/regiony/<region:kod>")
@login_required
def region(kod):
    if kod not in dostepne_regiony():
        abort(404, description=f"Nieznany region: {kod}")

    dane = policz_wskazniki(kod)

    return render_template(
        "panel.html",
        wskazniki=dane,
        zestawienie=zestawienie_regionow(),
        dzisiaj=date.today(),
    )


@panel_bp.get("/raporty/", defaults={"rok": ROK_DOMYSLNY})
@panel_bp.get("/raporty/<int(min=2020, max=2030):rok>")
@login_required
def raport(rok):
    zapisane = raporty_roku(rok)
    return render_template(
        "report.html",
        rok=rok,
        zapisane=zapisane,
        liczba_raportow=len(wykaz_raportow()),
    )


@panel_bp.get("/raporty/<int:raport_id>/szczegoly")
@login_required
def szczegoly_raportu(raport_id):
    rekord = db.session.get(Raport, raport_id)
    _sprawdz_dostep_do_raportu(rekord)
    return render_template("report_detail.html", raport=rekord)


@panel_bp.route("/raporty/nowy", methods=["GET", "POST"])
@rola_wymagana("analityk", "kierownik")
def nowy_raport():
    istniejace = {(r["rok"], r["region"]) for r in wykaz_raportow()}

    formularz = RaportForm(istniejace=istniejace)
    regiony = dostepne_regiony()
    formularz.region.choices = [(r, r) for r in regiony] if regiony else [("PL", "PL"), ("DE", "DE"), ("CZ", "CZ")]

    if formularz.validate_on_submit():
        utworzony = zapisz_raport(
            formularz.rok.data,
            formularz.region.data,
            formularz.uwagi.data or "",
            szczegoly=bool(formularz.szczegoly.data),
            autor_id=current_user.id,
        )
        if utworzony is None:
            komunikat = f"Raport dla roku {formularz.rok.data} i regionu {formularz.region.data} już istnieje."
            formularz.region.errors.append(komunikat)
            flash(komunikat, "error")
            return render_template("new_report.html", formularz=formularz), 422

        flash(f"Raport za rok {formularz.rok.data} zapisany", "success")
        return redirect(url_for("panel.raport", rok=formularz.rok.data), 303)

    status = 422 if formularz.errors else 200
    return render_template("new_report.html", formularz=formularz), status


@panel_bp.get("/stary-panel")
def stary_panel():
    return redirect(url_for("panel.kpi"), code=301)


@panel_bp.route("/wczytaj", methods=["GET", "POST"])
@rola_wymagana("kierownik")
def wczytaj():
    formularz = ZbiorForm()
    if formularz.validate_on_submit():
        plik = formularz.plik.data
        nazwa = secure_filename(plik.filename)
        try:
            liczba = wczytaj_zbior(plik.stream)
        except ValueError as blad:
            formularz.plik.errors.append(f"Niepoprawna zawartość: {blad}")
        else:
            flash(f"Wczytano {liczba} zamówień z pliku {nazwa}", "success")
            return redirect(url_for("panel.wczytaj"), 303)

    status = 422 if formularz.errors else 200
    return render_template("upload.html", formularz=formularz), status