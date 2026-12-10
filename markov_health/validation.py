"""Validation et normalisation des données saisies (avant tout accès à la base).

La base possède ses propres contraintes (CHECK, UNIQUE, FK, triggers) : c'est
la dernière ligne de défense. La validation applicative ci-dessous permet de
renvoyer des messages précis et regroupés à l'utilisateur.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from .core.states import N_STATES
from .exceptions import ValidationError

_PHONE_RE = re.compile(r"^\+?[0-9 ()./-]{6,20}$")
_NAME_RE = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ' -]+$")


def _parse_date(value: Any, field: str, errors: list[str]) -> str | None:
    if value is None or value == "":
        errors.append(f"{field} : valeur obligatoire.")
        return None
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        errors.append(f"{field} : date invalide (format attendu AAAA-MM-JJ).")
        return None


def _optional_number(value: Any, field: str, lo: float, hi: float, errors: list[str],
                     integer: bool = False) -> float | int | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        errors.append(f"{field} : nombre attendu.")
        return None
    if not lo <= num <= hi:
        errors.append(f"{field} : doit être compris entre {lo:g} et {hi:g}.")
        return None
    return int(round(num)) if integer else round(num, 1)


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def validate_patient(data: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    out: dict[str, Any] = {}
    for field, label in (("last_name", "Nom"), ("first_name", "Prénom")):
        v = _clean_text(data.get(field))
        if not v:
            errors.append(f"{label} : valeur obligatoire.")
        elif len(v) > 80 or not _NAME_RE.match(v):
            errors.append(f"{label} : caractères non autorisés ou longueur > 80.")
        out[field] = " ".join(v.split()) if v else v
    if out.get("last_name"):
        out["last_name"] = out["last_name"].upper()
    if out.get("first_name"):
        out["first_name"] = out["first_name"].title()

    birth = _parse_date(data.get("birth_date"), "Date de naissance", errors)
    if birth:
        b = date.fromisoformat(birth)
        if b > date.today():
            errors.append("Date de naissance : ne peut pas être dans le futur.")
        elif b.year < 1900:
            errors.append("Date de naissance : antérieure à 1900.")
    out["birth_date"] = birth

    sex = data.get("sex")
    if sex not in ("M", "F"):
        errors.append("Sexe : valeur attendue M ou F.")
    out["sex"] = sex

    phone = _clean_text(data.get("phone"))
    if phone and not _PHONE_RE.match(phone):
        errors.append("Téléphone : format invalide.")
    out["phone"] = phone
    notes = _clean_text(data.get("notes"))
    if notes and len(notes) > 1000:
        errors.append("Notes : 1000 caractères maximum.")
    out["notes"] = notes

    if errors:
        raise ValidationError(errors)
    return out


def validate_observation(data: dict[str, Any], birth_date: str | None = None) -> dict[str, Any]:
    errors: list[str] = []
    out: dict[str, Any] = {}
    try:
        state = int(data.get("state_id"))
        if not 0 <= state < N_STATES:
            raise ValueError
        out["state_id"] = state
    except (TypeError, ValueError):
        errors.append("État de santé : valeur invalide.")
        out["state_id"] = None

    obs = _parse_date(data.get("observed_on"), "Date d'observation", errors)
    if obs:
        d = date.fromisoformat(obs)
        if d > date.today():
            errors.append("Date d'observation : ne peut pas être dans le futur.")
        if birth_date and obs < birth_date:
            errors.append("Date d'observation : antérieure à la date de naissance.")
    out["observed_on"] = obs

    out["temperature"] = _optional_number(data.get("temperature"), "Température (°C)", 30, 45, errors)
    out["heart_rate"] = _optional_number(data.get("heart_rate"), "Fréquence cardiaque", 20, 250, errors, True)
    out["spo2"] = _optional_number(data.get("spo2"), "SpO2 (%)", 50, 100, errors, True)
    out["systolic_bp"] = _optional_number(data.get("systolic_bp"), "Pression systolique", 50, 260, errors, True)
    notes = _clean_text(data.get("notes"))
    if notes and len(notes) > 1000:
        errors.append("Notes : 1000 caractères maximum.")
    out["notes"] = notes

    if errors:
        raise ValidationError(errors)
    return out


def validate_model_name(name: Any) -> str:
    name = _clean_text(name)
    if not name:
        raise ValidationError("Nom du modèle : valeur obligatoire.")
    if len(name) > 100:
        raise ValidationError("Nom du modèle : 100 caractères maximum.")
    return name
