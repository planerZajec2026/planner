"""Uwagi prowadzących z `dezyderaty_ogolne.inne_uwagi` jako ograniczenia miękkie.

Uwagi to swobodny tekst, więc rozpoznajemy je wzorcami. Rozpoznane rodzaje:

- `budynek`: „zajęcia w budynku A”: kara za każde spotkanie w sali z innego budynku,
- `wolny_dzien`: „jeden dzień w tygodniu bez zajęć”: kara za każdy tydzień z zajęciami we wszystkie dni,
- `rano`: „zajęcia w godzinach porannych”: kara za każdy slot spotkania od slotu 6 (13:15),
- `popoludnie`: „zajęcia w godzinach popołudniowych”: kara za każdy slot spotkania przed slotem 6,
- `max_przerwa`: „przerwa nie dłuższa niż N godziny”: przerwa z k pustymi slotami trwa k h 15 min, więc dozwolone
  jest najwyżej N-1 pustych slotów; kara za każdy pusty slot ponad to,
- `bez_po`: „nie planować zajęć po HH:00”: kara za każdy slot spotkania, który zaczyna się po tej godzinie.

`bez_po` ma własną, wyższą wagę (`uwagi_po_godzinie`), bo to prośba o konkretną granicę; pozostałe mają wspólną
wagę `uwagi_prowadzacych`. Uwagi bez dopasowania trafiają do wyniki.md jako nierozpoznane.

Kara za uwagi jest częścią funkcji celu solvera, ale nie wchodzi do `Raport.wynik_miekkich`, który web odtwarza
w `src/lib/plan-problemy.ts`; wyniki.md pokazuje ją osobno.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .data import DNI, LICZBA_SLOTOW, Dane, Zajecia

if TYPE_CHECKING:
    from .validator import Przydzial

OSTATNI_SLOT_RANO = 5  # sloty 1-5: 8:15-13:00; popołudnie od slotu 6 (13:15)
TYPOWY_TYDZIEN = 7

WAGA_DLA_RODZAJU = {
    "budynek": "uwagi_prowadzacych",
    "wolny_dzien": "uwagi_prowadzacych",
    "rano": "uwagi_prowadzacych",
    "popoludnie": "uwagi_prowadzacych",
    "max_przerwa": "uwagi_prowadzacych",
    "bez_po": "uwagi_po_godzinie",
}


@dataclass(frozen=True)
class Uwaga:
    prowadzacy: str
    tekst: str
    rodzaj: str | None  # None: nierozpoznana
    parametr: str | int | None = None

    def opis(self) -> str:
        """Jak rozumiemy uwagę, po polsku, do wyniki.md."""
        if self.rodzaj == "budynek":
            return f"sale w budynku {self.parametr}"
        if self.rodzaj == "wolny_dzien":
            return "co najmniej jeden dzień tygodnia bez zajęć"
        if self.rodzaj == "rano":
            return f"zajęcia w slotach 1-{OSTATNI_SLOT_RANO} (do 13:00)"
        if self.rodzaj == "popoludnie":
            return f"zajęcia od slotu {OSTATNI_SLOT_RANO + 1} (od 13:15)"
        if self.rodzaj == "max_przerwa":
            return f"najwyżej {limit_przerwy(self)} pusty slot między zajęciami w dniu (przerwa ≤ {self.parametr} h)"
        if self.rodzaj == "bez_po":
            return f"bez zajęć od slotu {self.parametr}"
        return "nierozpoznana, nie jest uwzględniana"


def _pierwszy_slot_po(godzina: int) -> int:
    """Pierwszy slot zaczynający się po pełnej godzinie `godzina` (slot n zaczyna się o 7+n:15)."""
    return max(1, godzina - 7)


def _rozpoznaj_zdanie(prowadzacy: str, tekst: str) -> Uwaga | None:
    t = tekst.lower()
    if m := re.search(r"budyn\w*\s+([a-z])\b", t):
        return Uwaga(prowadzacy, tekst, "budynek", m.group(1).upper())
    if re.search(r"dzie[nń]\w*[^.]*bez zaj|woln\w+ dzie[nń]", t):
        return Uwaga(prowadzacy, tekst, "wolny_dzien")
    if m := re.search(r"przerw\w*[^.]*nie d[lł]u[zż]sz\w* ni[zż]\s+(\d+)\s*godz", t):
        return Uwaga(prowadzacy, tekst, "max_przerwa", int(m.group(1)))
    if m := re.search(r"(?:nie planowa\w*|bez)\s+zaj\w*\s+po\s+(\d{1,2})(?:[:.]\d{2})?", t):
        return Uwaga(prowadzacy, tekst, "bez_po", _pierwszy_slot_po(int(m.group(1))))
    if re.search(r"popo[lł]udni", t):
        return Uwaga(prowadzacy, tekst, "popoludnie")
    if re.search(r"poran|\brano\b", t):
        return Uwaga(prowadzacy, tekst, "rano")
    return None


def rozpoznaj(prowadzacy: str, tekst: str) -> list[Uwaga]:
    """Uwagi z jednego tekstu, po jednej na zdanie; zdanie bez dopasowania daje uwagę nierozpoznaną."""
    zdania = [z.strip() for z in re.split(r"(?<!\d)[.;\n]+|[.;\n]+(?!\d)", tekst) if z.strip()]
    return [_rozpoznaj_zdanie(prowadzacy, z) or Uwaga(prowadzacy, z, None) for z in zdania] or [Uwaga(prowadzacy, tekst, None)]


def uwagi(dane: Dane) -> list[Uwaga]:
    return [u for p, tekst in sorted(dane.inne_uwagi.items()) for u in rozpoznaj(p, tekst)]


def rozpoznane(dane: Dane) -> dict[str, list[Uwaga]]:
    """Rozpoznane uwagi według prowadzącego."""
    wynik: dict[str, list[Uwaga]] = defaultdict(list)
    for u in uwagi(dane):
        if u.rodzaj:
            wynik[u.prowadzacy].append(u)
    return dict(wynik)


def limit_przerwy(u: Uwaga) -> int:
    """Najwięcej pustych slotów w przerwie: k pustych slotów to przerwa k h 15 min, a ma być ≤ N h."""
    return max(0, int(u.parametr) - 1)


def niechciane_sloty(u: Uwaga) -> range:
    """Sloty, za które uwaga daje karę (pora dnia); pusty zakres dla innych rodzajów."""
    if u.rodzaj == "rano":
        return range(OSTATNI_SLOT_RANO + 1, LICZBA_SLOTOW + 1)
    if u.rodzaj == "popoludnie":
        return range(1, OSTATNI_SLOT_RANO + 1)
    if u.rodzaj == "bez_po":
        return range(int(u.parametr), LICZBA_SLOTOW + 1)
    return range(0)


def _dluzsze_przerwy(sloty: set[int], limit: int) -> int:
    """Puste sloty przerw ponad `limit`, sumowane po przerwach między pierwszymi a ostatnimi zajęciami dnia."""
    zajete = sorted(sloty)
    return sum(max(0, b - a - 1 - limit) for a, b in zip(zajete, zajete[1:]))


def _sloty(p: Przydzial, z: Zajecia) -> range:
    return range(p.slot, p.slot + z.sloty)


def ocen(dane: Dane, plan: list[tuple[Przydzial, Zajecia]]) -> dict[str, int]:
    """Wartości surowe kar za uwagi, zsumowane po 14 tygodniach, według klucza wagi."""
    wynik = {k: 0 for k in dict.fromkeys(WAGA_DLA_RODZAJU.values())}
    for prow, lista in rozpoznane(dane).items():
        zajecia_p = [(p, z) for p, z in plan if prow in z.prowadzacy]
        for u in lista:
            wynik[WAGA_DLA_RODZAJU[u.rodzaj]] += _kara(dane, u, zajecia_p)
    return wynik


def _kara(dane: Dane, u: Uwaga, zajecia_p: list[tuple[Przydzial, Zajecia]], tydzien: int | None = None) -> int:
    """Kara za jedną uwagę w całym semestrze albo (z `tydzien`) w jednym tygodniu."""
    w_tygodniu = [(p, z) for p, z in zajecia_p if tydzien is None or tydzien in p.tygodnie]

    def razy(p: Przydzial) -> int:
        return 1 if tydzien is not None else len(p.tygodnie)

    if u.rodzaj == "budynek":
        return sum(razy(p) for p, _ in w_tygodniu if p.sala in dane.sale and dane.sale[p.sala].budynek != u.parametr)
    niechciane = set(niechciane_sloty(u))
    if niechciane:
        return sum(len(niechciane & set(_sloty(p, z))) * razy(p) for p, z in w_tygodniu)

    dzien_tyg: dict[tuple[int, int], set[int]] = defaultdict(set)
    for p, z in w_tygodniu:
        for t in p.tygodnie if tydzien is None else (tydzien,):
            dzien_tyg[(t, p.dzien)] |= set(_sloty(p, z))
    if u.rodzaj == "wolny_dzien":
        dni_w_tygodniu: dict[int, int] = defaultdict(int)
        for t, _ in dzien_tyg:
            dni_w_tygodniu[t] += 1
        return sum(1 for n in dni_w_tygodniu.values() if n >= len(DNI))
    if u.rodzaj == "max_przerwa":
        return sum(_dluzsze_przerwy(s, limit_przerwy(u)) for s in dzien_tyg.values())
    return 0


def spelnienie(
    dane: Dane, plan: list[tuple[Przydzial, Zajecia]], tydzien: int = TYPOWY_TYDZIEN
) -> list[tuple[Uwaga, int | None]]:
    """Każda uwaga z karą w typowym tygodniu (0 = spełniona, None = nierozpoznana)."""
    wynik: list[tuple[Uwaga, int | None]] = []
    for u in uwagi(dane):
        if u.rodzaj is None:
            wynik.append((u, None))
            continue
        zajecia_p = [(p, z) for p, z in plan if u.prowadzacy in z.prowadzacy]
        wynik.append((u, _kara(dane, u, zajecia_p, tydzien)))
    return wynik
