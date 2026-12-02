from flask import render_template, jsonify, request
from werkzeug.exceptions import HTTPException


def zarejestruj_obsluge_bledow(app):
    @app.errorhandler(401)
    def nieautoryzowany(blad):
        if request.path.startswith("/api"):
            return jsonify(blad="Wymagane logowanie", kod=401), 401
        return render_template("errors/error.html", kod=401, opis="Wymagane logowanie"), 401

    @app.errorhandler(HTTPException)
    def obsluz_blad(blad):
        if request.path.startswith("/api"):
            return jsonify(blad=blad.description, kod=blad.code), blad.code

        if blad.code == 403:
            opis = blad.description or "Brak uprawnień do wyświetlenia tej strony."
            return render_template("errors/403.html", kod=403, opis=opis), 403

        return render_template("errors/error.html", kod=blad.code, opis=blad.description), blad.code