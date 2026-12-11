"""Wspólne miary jakości z zasad oddania projektu, liczone tak samo w każdym zespole.

Miary dotyczą "typowego tygodnia" (tydzień 7, środek semestru): bierzemy tylko spotkania, które odbywają się
w tym tygodniu. Wyjątek to wykorzystanie sal: tu liczymy średnią po wszystkich zajęciach planu, bo każde zajęcia
mają przez cały semestr jedną salę. Te miary nie zależą od wag solvera; wagi i karę liczy `validator.ocen_miekkie`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .data import Dane, Zajecia
from .validator import Przydzial

TYPOWY_TYDZIEN = 7
SLOT_PRZED_9 = 1
SLOTY_PO_17 = (10, 11, 12)
LIMIT_SLOTOW_DNIA = 8
# "Nieskumulowane" to zajęcia rozłożone na kilka dni: tyle dni (albo tyle, ile jest spotkań, gdy jest ich mniej).
DNI_NIESKUMULOWANE = 3


@dataclass(frozen=True)
class Miary:
    okienka_studentow: int
    okienka_prowadzacych: int
    zajecia_po_17: int
    zajecia_przed_9: int
    przeciazone_dni: int
    niespelnione_preferencje: int
    prowadzacy_z_preferencja: int
    wykorzystanie_sal_proc: float


def _okienka(sloty: set[int]) -> int:
    return (max(sloty) - min(sloty) + 1) - len(sloty) if sloty else 0


def zestawy_grup_studentow(dane: Dane) -> list[frozenset[str]]:
    """Unikalne zestawy grup studentów (z `studenci_grupy`), uzupełnione o grupy nadrzędne."""
    grupy_studenta: dict[str, set[str]] = defaultdict(set)
    for g, studenci in dane.studenci_grup.items():
        for s in studenci:
            grupy_studenta[s].update(dane.przodkowie(g))
    return sorted({frozenset(g) for g in grupy_studenta.values()}, key=sorted)


def policz(dane: Dane, plan: list[Przydzial], tydzien: int = TYPOWY_TYDZIEN) -> Miary:
    przydzialy = [(p, dane.zajecia[p.zajecia_id]) for p in plan if p.zajecia_id in dane.zajecia]
    w_tygodniu = [(p, z) for p, z in przydzialy if tydzien in p.tygodnie]

    # Sloty zajęte w danym dniu przez grupę (dokładnie ta grupa na liście `grupy` zajęć) i przez prowadzącego.
    grupa_dzien: dict[tuple[str, int], set[int]] = defaultdict(set)
    prow_dzien: dict[tuple[str, int], set[int]] = defaultdict(set)
    po_17 = przed_9 = 0
    for p, z in w_tygodniu:
        sloty = set(range(p.slot, p.slot + z.sloty))
        po_17 += bool(sloty & set(SLOTY_PO_17))
        przed_9 += SLOT_PRZED_9 in sloty
        for g in z.grupy:
            grupa_dzien[(g, p.dzien)] |= sloty
        for prow in z.prowadzacy:
            prow_dzien[(prow, p.dzien)] |= sloty

    # Dzień studenta to zajęcia wszystkich jego grup i ich grup nadrzędnych (np. wykład dla rocznika, laboratorium
    # podgrupy, przedmiot wybieralny). Studenci z tym samym zestawem grup mają ten sam plan, więc liczymy każdy
    # unikalny zestaw raz. Dzięki temu grupa pośrednia (np. specjalność z podgrupami) nie daje okienek, których
    # żaden student nie ma, a zajęcia wybieralne trafiają do dnia studentów, którzy na nie chodzą.
    dni = {d for _, d in grupa_dzien}
    dzien_studenta: dict[tuple[frozenset[str], int], set[int]] = {}
    for zestaw in zestawy_grup_studentow(dane):
        for d in dni:
            sloty: set[int] = set()
            for g in zestaw:
                sloty |= grupa_dzien.get((g, d), set())
            if sloty:
                dzien_studenta[(zestaw, d)] = sloty

    niespelnione, z_preferencja = _preferencje(dane, w_tygodniu, prow_dzien)

    wypelnienie = [
        100 * z.potrzebne_miejsca / dane.sale[p.sala].pojemnosc
        for p, z in przydzialy
        if p.sala in dane.sale and dane.sale[p.sala].pojemnosc
    ]
    return Miary(
        okienka_studentow=sum(_okienka(s) for s in dzien_studenta.values()),
        okienka_prowadzacych=sum(_okienka(s) for s in prow_dzien.values()),
        zajecia_po_17=po_17,
        zajecia_przed_9=przed_9,
        przeciazone_dni=sum(1 for s in dzien_studenta.values() if len(s) > LIMIT_SLOTOW_DNIA),
        niespelnione_preferencje=niespelnione,
        prowadzacy_z_preferencja=z_preferencja,
        wykorzystanie_sal_proc=round(sum(wypelnienie) / len(wypelnienie), 1) if wypelnienie else 0.0,
    )


def _preferencje(
    dane: Dane, w_tygodniu: list[tuple[Przydzial, Zajecia]], prow_dzien: dict[tuple[str, int], set[int]]
) -> tuple[int, int]:
    """Ilu prowadzących z preferencją ma w typowym tygodniu plan niezgodny z nią, i ilu w ogóle ją ma.

    - skumulowane: zajęcia w najmniejszej możliwej liczbie dni, czyli ceil(sloty w tygodniu / 8),
    - nieskumulowane: zajęcia w co najmniej min(3, liczba spotkań w tygodniu) różnych dniach.
    Prowadzący bez zajęć w typowym tygodniu nie są liczeni.
    """
    spotkania: dict[str, int] = defaultdict(int)
    for _, z in w_tygodniu:
        for prow in z.prowadzacy:
            spotkania[prow] += 1
    niespelnione = z_preferencja = 0
    for prow, tryb in sorted(dane.preferencje.items()):
        if tryb not in ("skumulowane", "nieskumulowane") or not spotkania.get(prow):
            continue
        z_preferencja += 1
        dni = [d for (p, d) in prow_dzien if p == prow]
        if tryb == "skumulowane":
            sloty = sum(len(s) for (p, _), s in prow_dzien.items() if p == prow)
            niespelnione += len(dni) > math.ceil(sloty / LIMIT_SLOTOW_DNIA)
        else:
            niespelnione += len(dni) < min(DNI_NIESKUMULOWANE, spotkania[prow])
    return niespelnione, z_preferencja
