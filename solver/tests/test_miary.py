"""Wspólne miary jakości: każda miara na małym planie z ręcznie policzonym wynikiem."""

from __future__ import annotations

from solver.miary import policz

from .conftest import przydzial, zajecia, zbuduj


def test_okienka_grupy_licza_zajecia_grup_nadrzednych_bez_grup_all():
    d = zbuduj(zajecia_lista=[zajecia("Z1"), zajecia("Z2", grupy=["R1-G1"], prowadzacy=["P02"])])
    plan = [przydzial("Z1", dzien=1, slot=1), przydzial("Z2", dzien=1, slot=5, sala="S4")]
    m = policz(d, plan)
    # R1-G1: sloty 1-2 (wykład rocznika) i 5-6 -> okienko 3-4. R1-G2: tylko 1-2. R1-ALL i R2-ALL pominięte.
    assert m.okienka_studentow == 2
    assert m.okienka_prowadzacych == 0  # każdy prowadzący ma jedne zajęcia


def test_okienka_prowadzacego():
    d = zbuduj(zajecia_lista=[zajecia("Z1"), zajecia("Z2", grupy=["R2-ALL"])])
    plan = [przydzial("Z1", dzien=2, slot=2), przydzial("Z2", dzien=2, slot=7, sala="S4")]
    assert policz(d, plan).okienka_prowadzacych == 3  # sloty 4, 5, 6


def test_zajecia_przed_9_i_po_17_to_spotkania_w_tygodniu_7():
    d = zbuduj(
        zajecia_lista=[
            zajecia("Z1"),
            zajecia("Z2", grupy=["R2-ALL"], prowadzacy=["P02"]),
            zajecia("Z3", grupy=["R2-ALL"], prowadzacy=["P02"], tydzien_do=6, liczba_spotkan=6),
        ]
    )
    plan = [
        przydzial("Z1", dzien=1, slot=1),
        przydzial("Z2", dzien=1, slot=9, sala="S4"),  # sloty 9-10: po 17:00
        przydzial("Z3", dzien=3, slot=11, tygodnie=range(1, 7)),  # nie ma go w tygodniu 7
    ]
    m = policz(d, plan)
    assert (m.zajecia_przed_9, m.zajecia_po_17) == (1, 1)


def test_przeciazony_dzien_to_para_grupa_dzien_z_ponad_8_slotami():
    d = zbuduj(
        zajecia_lista=[
            zajecia("Z1", sloty_na_spotkanie=6),
            zajecia("Z2", grupy=["R1-G1"], prowadzacy=["P02"], sloty_na_spotkanie=3),
        ]
    )
    plan = [przydzial("Z1", dzien=1, slot=1), przydzial("Z2", dzien=1, slot=7, sala="S4")]
    m = policz(d, plan)
    assert m.przeciazone_dni == 1  # R1-G1 ma 9 slotów; R1-G2 tylko 6


def test_preferencje_skumulowane_i_nieskumulowane():
    d = zbuduj(
        zajecia_lista=[
            zajecia("Z1"),
            zajecia("Z2", grupy=["R2-ALL"]),
            zajecia("Z3", prowadzacy=["P02"], grupy=["R1-G1"]),
            zajecia("Z4", prowadzacy=["P02"], grupy=["R1-G2"]),
        ],
        dezyderaty_ogolne=[
            {"prowadzacy": "P01", "preferencja_dni": "skumulowane"},
            {"prowadzacy": "P02", "preferencja_dni": "nieskumulowane"},
        ],
    )
    # P01: 4 sloty w dwóch dniach (wystarczy jeden) -> niespełniona. P02: 2 spotkania w jednym dniu -> niespełniona.
    plan = [
        przydzial("Z1", dzien=1, slot=1),
        przydzial("Z2", dzien=2, slot=1),
        przydzial("Z3", dzien=3, slot=1),
        przydzial("Z4", dzien=3, slot=3, sala="S4"),
    ]
    assert policz(d, plan).niespelnione_preferencje == 2
    dobry = [przydzial("Z1", dzien=1, slot=1), przydzial("Z2", dzien=1, slot=3), *plan[2:3], przydzial("Z4", dzien=4, slot=1)]
    m = policz(d, dobry)
    assert (m.niespelnione_preferencje, m.prowadzacy_z_preferencja) == (0, 2)


def test_wykorzystanie_sal_to_srednia_procentowa():
    d = zbuduj(zajecia_lista=[zajecia("Z1"), zajecia("Z2", grupy=["R2-ALL"], prowadzacy=["P02"], liczba_studentow=15)])
    plan = [przydzial("Z1", sala="S1"), przydzial("Z2", dzien=2, sala="S4")]
    assert policz(d, plan).wykorzystanie_sal_proc == round((20 / 30 + 15 / 30) / 2 * 100, 1)
