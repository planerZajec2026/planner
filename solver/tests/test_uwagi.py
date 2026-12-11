"""Uwagi prowadzących (`inne_uwagi`): rozpoznawanie tekstu, kara w walidatorze i w modelu."""

from __future__ import annotations

import copy

import pytest

from solver.uwagi import rozpoznaj, spelnienie
from solver.validator import waliduj

from .conftest import mini_slownik, przydzial, zajecia, zbuduj


@pytest.mark.parametrize(
    ("tekst", "rodzaj", "parametr"),
    [
        ("Proszę o zajęcia w budynku A, jeśli to możliwe.", "budynek", "A"),
        ("Proszę o jeden dzień w tygodniu bez zajęć.", "wolny_dzien", None),
        ("Wolę zajęcia w godzinach popołudniowych.", "popoludnie", None),
        ("Proszę o przerwę między zajęciami nie dłuższą niż 2 godziny.", "max_przerwa", 2),
        ("Wolę zajęcia w godzinach porannych.", "rano", None),
        ("Proszę nie planować zajęć po 17:00.", "bez_po", 10),
        ("Proszę nie planować zajęć po 15.00.", "bez_po", 8),
        ("Lubię kawę.", None, None),
    ],
)
def test_rozpoznaje_uwagi_z_danych(tekst, rodzaj, parametr):
    (u,) = rozpoznaj("P01", tekst)
    assert (u.rodzaj, u.parametr) == (rodzaj, parametr)


def test_kilka_uwag_w_jednym_tekscie():
    uwagi = rozpoznaj("P01", "Wolę zajęcia w godzinach porannych. Proszę o jeden dzień w tygodniu bez zajęć.")
    assert [u.rodzaj for u in uwagi] == ["rano", "wolny_dzien"]


def _sale_w_budynkach() -> list[dict]:
    sale = copy.deepcopy(mini_slownik()["sale"])
    for s in sale:
        s["budynek"] = "A" if s["id"] == "S4" else "B"
    return sale


def _z_uwaga(tekst: str, zajecia_lista: list[dict], prowadzacy: str = "P01"):
    return zbuduj(
        zajecia_lista=zajecia_lista,
        sale=_sale_w_budynkach(),
        dezyderaty_ogolne=[{"prowadzacy": prowadzacy, "preferencja_dni": "brak", "inne_uwagi": tekst}],
        dezyderaty_terminy=[],
    )


def test_walidator_budynek_i_pora_dnia():
    d = _z_uwaga(
        "Proszę o zajęcia w budynku A. Wolę zajęcia w godzinach porannych.",
        [zajecia("Z1"), zajecia("Z2", grupy=["R2-ALL"])],
    )
    # Z1: sala S1 (budynek B), sloty 5-6; Z2: sala S4 (A), sloty 1-2. Po 14 spotkań.
    plan = [przydzial("Z1", dzien=1, slot=5, sala="S1"), przydzial("Z2", dzien=2, slot=1, sala="S4")]
    r = waliduj(d, plan)
    # budynek: 14 spotkań Z1 poza A; rano: slot 6 Z1 w 14 spotkaniach.
    assert r.uwagi == {"uwagi_prowadzacych": 14 + 14, "uwagi_po_godzinie": 0}
    assert r.wynik_uwag == 28
    assert "uwagi_prowadzacych" not in r.miekkie  # kara walidatora, którą odtwarza web, się nie zmienia
    assert [k for _, k in spelnienie(d, [(p, d.zajecia[p.zajecia_id]) for p in plan])] == [1, 1]


def test_walidator_przerwa_wolny_dzien_i_godzina():
    lista = [zajecia(f"Z{i}", grupy=["R2-ALL"], sloty_na_spotkanie=1) for i in range(1, 7)]
    d = _z_uwaga(
        "Proszę o przerwę między zajęciami nie dłuższą niż 2 godziny. Proszę o jeden dzień w tygodniu bez zajęć. "
        "Proszę nie planować zajęć po 17:00.",
        lista,
    )
    # Dzień 1: sloty 1 i 5 -> przerwa 3 puste sloty, dozwolony 1 -> 2 ponad limit. Dni 2-5: po jednych zajęciach,
    # dzień 5 w slocie 10 (po 17:00). Zajęcia we wszystkie 5 dni.
    plan = [
        przydzial("Z1", dzien=1, slot=1),
        przydzial("Z2", dzien=1, slot=5),
        przydzial("Z3", dzien=2, slot=2),
        przydzial("Z4", dzien=3, slot=2),
        przydzial("Z5", dzien=4, slot=2),
        przydzial("Z6", dzien=5, slot=10),
    ]
    r = waliduj(d, plan)
    assert r.uwagi == {"uwagi_prowadzacych": 2 * 14 + 14, "uwagi_po_godzinie": 14}
    kary = {u.rodzaj: k for u, k in spelnienie(d, [(p, d.zajecia[p.zajecia_id]) for p in plan])}
    assert kary == {"max_przerwa": 2, "wolny_dzien": 1, "bez_po": 1}


def test_solver_spelnia_uwagi_gdy_moze():
    pytest.importorskip("ortools")
    from solver.model import generuj

    lista = [zajecia(f"Z{i}", grupy=["R2-ALL"]) for i in range(1, 6)]
    d = _z_uwaga(
        "Proszę o zajęcia w budynku A, jeśli to możliwe. Proszę o jeden dzień w tygodniu bez zajęć. "
        "Wolę zajęcia w godzinach popołudniowych. Proszę o przerwę między zajęciami nie dłuższą niż 2 godziny.",
        lista,
    )
    wynik = generuj(d, limit_czasu=20, workers=1, wagi={"uwagi_prowadzacych": 100})
    raport = waliduj(d, wynik.plan)
    assert raport.naruszenia == []
    assert raport.wynik_uwag == 0, raport.uwagi
    assert {p.sala for p in wynik.plan} == {"S4"}


def test_wyniki_md_opisuje_kazdy_rodzaj_uwagi():
    from solver.miary import policz
    from solver.wyniki import Przebieg, markdown

    tekst = (
        "Proszę o zajęcia w budynku A. Proszę o jeden dzień w tygodniu bez zajęć. Wolę zajęcia w godzinach porannych. "
        "Wolę zajęcia w godzinach popołudniowych. Proszę o przerwę między zajęciami nie dłuższą niż 2 godziny. "
        "Proszę nie planować zajęć po 17:00. Lubię kawę."
    )
    d = _z_uwaga(tekst, [zajecia("Z1")])
    plan = [przydzial("Z1", dzien=1, slot=2, sala="S4")]
    przebieg = Przebieg("generuj.py", "d.json", 60, 1.0, "OPTIMAL", 1, 0, {"uwagi_prowadzacych": 1, "uwagi_po_godzinie": 3})
    md = markdown(waliduj(d, plan), policz(d, plan), przebieg, spelnienie(d, [(p, d.zajecia[p.zajecia_id]) for p in plan]))
    assert "najwyżej 1 pusty slot" in md
    assert "bez zajęć od slotu 10" in md
    assert "spełnionych jest 5 z 6 rozpoznanych uwag (1 nierozpoznanych)" in md
