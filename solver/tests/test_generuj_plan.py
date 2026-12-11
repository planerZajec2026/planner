"""generuj.py: plan, wyniki.md, eksport i wykres z jednego polecenia (pełny przebieg wymaga ortools)."""

from __future__ import annotations

import json

import pytest

from solver.eksport import godziny_slotu, html_planu, opis_tygodni, svg_kosztu
from solver.generuj_plan import zapas_s
from solver.validator import wczytaj_plan

from .conftest import mini_slownik, przydzial, zajecia, zbuduj


def test_godziny_slotow():
    assert godziny_slotu(1) == ("8:15", "9:00")
    assert godziny_slotu(12) == ("19:15", "20:00")


def test_opis_tygodni():
    d = zbuduj(zajecia_lista=[zajecia("Z1", czestotliwosc="co_2_tygodnie", liczba_spotkan=7)])
    z = d.zajecia["Z1"]
    assert opis_tygodni(z, (1, 3, 5, 7, 9, 11, 13)) == "tyg. nieparzyste: 1–13"
    assert opis_tygodni(z, (2, 4, 6)) == "tyg. parzyste: 2–6"
    assert opis_tygodni(d.zajecia["Z1"], ()) == "tyg. —"


def test_html_ma_widoki_rocznika_prowadzacego_i_sali(dane):
    plan = [przydzial("Z1", dzien=1, slot=1), przydzial("Z2", dzien=3, slot=1, sala="S4")]
    html = html_planu(dane, plan)
    for fragment in ("Rocznik R1", "Prowadzący P01", "Prowadzący P02", "Sala S1", "Sala S4", "Środa", "8:15–10:00"):
        assert fragment in html


def test_wykres_kosztu():
    assert "<polyline" in svg_kosztu([(1.0, 100, 10), (5.0, 50, 20)])
    assert "Brak rozwiązań" in svg_kosztu([])


def test_zapas_czasu():
    assert zapas_s(1800) == 30
    assert zapas_s(10) == 2
    assert zapas_s(200) == 10


def test_pelny_przebieg(tmp_path):
    pytest.importorskip("ortools")
    from solver.generuj_plan import main

    sciezka_danych = tmp_path / "dane.json"
    sciezka_danych.write_text(json.dumps(mini_slownik()), encoding="utf-8")
    plan_json = tmp_path / "wyniki" / "plan.json"

    kod = main(["--dane", str(sciezka_danych), "--wynik", str(plan_json), "--limit", "10", "--workers", "1"])

    assert kod == 0
    assert {p.zajecia_id for p in wczytaj_plan(plan_json)} == {"Z1", "Z2"}
    katalog = plan_json.parent
    assert {"plan.json", "plan.html", "wyniki.md", "postep.csv", "koszt.svg"} <= {p.name for p in katalog.iterdir()}
    md = (katalog / "wyniki.md").read_text(encoding="utf-8")
    assert "| 5. kolizje studentów | 0 |" in md
    assert "| **razem** | **0** |" in md
    assert "okienka studentów" in md
