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
    assert {"plan.json", "plan.html", "wyniki.md", "wyniki.json", "postep.csv", "koszt.svg"} <= {p.name for p in katalog.iterdir()}
    md = (katalog / "wyniki.md").read_text(encoding="utf-8")
    assert "| 5. kolizje studentów | 0 |" in md
    assert "| **razem** | **0** |" in md
    assert "okienka studentów" in md
    podsumowanie = json.loads((katalog / "wyniki.json").read_text(encoding="utf-8"))
    assert set(podsumowanie["naruszenia"].values()) == {0}
    assert podsumowanie["miary"]["wykorzystanie_sal_proc"] > 0


def test_eksperymenty_daja_tabele_porownawcza(tmp_path):
    pytest.importorskip("ortools")
    from solver.eksperymenty import main as eksperymenty

    sciezka_danych = tmp_path / "dane.json"
    sciezka_danych.write_text(json.dumps(mini_slownik()), encoding="utf-8")
    katalog = tmp_path / "eksp"

    eksperymenty(
        ["--dane", str(sciezka_danych), "--limit", "5", "--powtorzenia", "2", "--katalog", str(katalog),
         "--ustawienia", "1-watek"]
    )

    tabela = (katalog / "podsumowanie.md").read_text(encoding="utf-8")
    wiersz = next(w for w in tabela.splitlines() if w.startswith("| 1-watek"))
    assert wiersz.split("|")[2:4] == [" 2 ", " 0 "]  # dwa powtórzenia, zero naruszeń
    assert "8-watkow |" not in tabela  # nieuruchomione ustawienia nie trafiają do tabeli
    przebieg = katalog / "1-watek" / "ziarno-0"
    assert (przebieg / "wyniki.json").exists() and not (przebieg / "plan.json").exists()  # plany bez --zachowaj-plany


def test_kotwice_html_nie_zaleza_od_nazw(dane):
    html = html_planu(dane, [przydzial("Z1", dzien=1, slot=1)])
    assert 'href="#prowadzacy-0"' in html and 'id="prowadzacy-0"' in html


@pytest.mark.parametrize("waga", ["okienka_studentow=--5", "okienka_studentow=-1", "okienka_studentow=x", "nieznana=1"])
def test_zla_waga_to_blad_argumentow(tmp_path, waga):
    from solver.generuj_plan import main

    with pytest.raises(SystemExit) as e:
        main(["--dane", "x.json", "--wynik", str(tmp_path / "plan.json"), "--waga", waga])
    assert e.value.code == 2


def test_limit_za_maly_na_solver_to_blad_bez_przekroczenia(tmp_path, monkeypatch):
    pytest.importorskip("ortools")
    from solver import generuj_plan

    sciezka_danych = tmp_path / "dane.json"
    sciezka_danych.write_text(json.dumps(mini_slownik()), encoding="utf-8")
    monkeypatch.setattr(generuj_plan, "zapas_s", lambda limit: limit)  # cały limit idzie na zapas
    plan_json = tmp_path / "plan.json"

    assert generuj_plan.main(["--dane", str(sciezka_danych), "--wynik", str(plan_json), "--limit", "3"]) == 1
    assert not plan_json.exists()


def test_polecenie_da_sie_skopiowac():
    from solver.generuj_plan import _polecenie

    polecenie = _polecenie(["--dane", "moje dane.json"])
    assert polecenie.startswith("python generuj.py --dane ")
    assert "moje dane.json" in polecenie and polecenie != "python generuj.py --dane moje dane.json"


def test_zapis_planu_jest_atomowy(tmp_path):
    from solver.validator import zapisz_plan

    sciezka = tmp_path / "plan.json"
    sciezka.write_text("stary", encoding="utf-8")
    zapisz_plan([przydzial("Z1")], sciezka)
    assert [p.zajecia_id for p in wczytaj_plan(sciezka)] == ["Z1"]
    assert not (tmp_path / "plan.json.tmp").exists()


def test_podsumowanie_pomija_stare_i_nieuruchomione_przebiegi(tmp_path):
    from solver.eksperymenty import katalog_przebiegu, podsumowanie

    def zapisz(nazwa: str, ziarno: int, kara: int) -> None:
        cel = katalog_przebiegu(tmp_path, nazwa, ziarno)
        cel.mkdir(parents=True)
        miary = dict.fromkeys(
            ["okienka_studentow", "okienka_prowadzacych", "zajecia_po_17", "zajecia_przed_9", "przeciazone_dni",
             "niespelnione_preferencje", "wykorzystanie_sal_proc"], 0,
        )
        (cel / "wyniki.json").write_text(
            json.dumps({"naruszenia": {"1": 0}, "kara": kara, "czas_s": 1.0, "miary": miary}), encoding="utf-8"
        )

    zapisz("1-watek", 0, 100)
    zapisz("1-watek", 2, 999)  # z poprzedniego uruchomienia z --powtorzenia 3
    zapisz("8-watkow", 0, 50)  # ustawienie nieuruchomione teraz
    tabela = podsumowanie(tmp_path, 5, ["1-watek"], 2)

    wiersz = next(w for w in tabela.splitlines() if w.startswith("| 1-watek"))
    assert wiersz.split("|")[2:5] == [" 1 z 2 ", " 0 ", " 100 "]  # ziarno 1 nieudane, ziarno 2 pominięte
    assert "8-watkow" not in tabela
