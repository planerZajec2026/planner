"""`python generuj.py --dane DANE.json --wynik PLAN.json --limit 1800`: plan i komplet wyników do oddania.

Bez interfejsu, bez pytań i bez internetu. Limit czasu obejmuje cały program: wczytanie danych, budowę modelu,
solver i zapis wyników; z limitu odejmujemy zapas na walidację i zapis. Plan startowy (etap 1, bez naruszeń twardych)
trafia do pliku od razu, a lepszy plan z etapu 2 go nadpisuje, więc przerwany program i tak zostawia poprawny plan.

Obok planu (albo w katalogu z --raport) powstają: wyniki.md (te same liczby w wyniki.json), <plan>.html
(widoki rocznik / prowadzący / sala), postep.csv i koszt.svg (kara w czasie działania).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shlex
import subprocess
import sys
import threading
import time
from dataclasses import asdict
from pathlib import Path

from .data import wczytaj
from .eksport import html_planu, svg_kosztu
from .miary import policz
from .uwagi import spelnienie as spelnienie_uwag
from .validator import waliduj, zapisz_plan
from .weights import DOMYSLNE_WAGI
from .wyniki import Przebieg, markdown, sprzet


MIN_NA_SOLVER_S = 1.0


def zapas_s(limit: float) -> float:
    """Czas zostawiony po solverze na walidację, eksport i zapis: 5% limitu, od 2 do 30 sekund."""
    return min(30.0, max(2.0, 0.05 * limit))


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="generuj.py", description="Generator planu zajęć (OR-Tools CP-SAT).")
    p.add_argument("--dane", required=True, help="plik danych w formacie dane_planu.json")
    p.add_argument("--wynik", required=True, help="gdzie zapisać plan (JSON, format opisany w README)")
    p.add_argument("--limit", type=float, default=1800, help="limit czasu w sekundach (domyślnie 1800)")
    p.add_argument("--raport", help="katalog na wyniki.md, eksport HTML i wykres (domyślnie katalog planu)")
    p.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1), help="wątki solvera")
    p.add_argument("--ziarno", type=int, default=0, help="ziarno losowe solvera (random_seed)")
    p.add_argument(
        "--waga", action="append", default=[], metavar="NAZWA=WARTOSC",
        help=f"nadpisz wagę ograniczenia miękkiego ({', '.join(DOMYSLNE_WAGI)}); można powtarzać",
    )
    p.add_argument("--log", action="store_true", help="pokaż log solvera")
    return p


def _wagi(parser: argparse.ArgumentParser, pary: list[str]) -> dict[str, int]:
    wagi = {}
    for para in pary:
        nazwa, _, wartosc = para.partition("=")
        try:
            liczba = int(wartosc)
        except ValueError:
            liczba = -1
        # Ujemna waga nagradzałaby to, co miała karać (solver minimalizuje karę).
        if nazwa not in DOMYSLNE_WAGI or liczba < 0:
            parser.error(
                f"zła waga '{para}', oczekiwano NAZWA=LICZBA (liczba całkowita ≥ 0), NAZWA z: {', '.join(DOMYSLNE_WAGI)}"
            )
        wagi[nazwa] = liczba
    return wagi


def _polecenie(argv: list[str]) -> str:
    """Polecenie do wyniki.md w składni powłoki tego systemu, żeby dało się je skopiować i uruchomić."""
    argumenty = ["python", "generuj.py", *argv]
    return subprocess.list2cmdline(argumenty) if sys.platform == "win32" else shlex.join(argumenty)


def main(argv: list[str] | None = None) -> int:
    start = time.monotonic()
    parser = _parser()
    args = parser.parse_args(argv)
    if args.limit <= 0:
        parser.error("--limit musi być dodatni")
    wagi = {**DOMYSLNE_WAGI, **_wagi(parser, args.waga)}
    sciezka_planu = Path(args.wynik)
    katalog = Path(args.raport) if args.raport else sciezka_planu.parent
    sciezka_planu.parent.mkdir(parents=True, exist_ok=True)
    katalog.mkdir(parents=True, exist_ok=True)

    def uplynelo() -> float:
        return time.monotonic() - start

    dane_sprzetu = sprzet()  # przed solverem: na macOS woła sysctl, a to ma się zmieścić w limicie
    dane = wczytaj(args.dane)
    from .model import Planista  # ortools ładuje się kilka sekund, a jest potrzebny dopiero tu

    planista = Planista(dane, wagi)
    na_solver = args.limit - uplynelo() - zapas_s(args.limit)
    if na_solver < MIN_NA_SOLVER_S:
        # Nie dokładamy czasu ponad limit: lepiej jasny błąd niż przekroczony limit.
        print(
            f"limit {args.limit:.0f}s za mały: po wczytaniu danych i budowie modelu ({uplynelo():.1f}s) oraz zapasie "
            f"{zapas_s(args.limit):.0f}s na zapis zostaje {max(na_solver, 0):.1f}s na solver",
            file=sys.stderr,
        )
        return 1
    print(f"dane: {len(dane.zajecia)} zajęć; model gotowy po {uplynelo():.1f}s; solver dostaje {na_solver:.0f}s")

    punkty: list[tuple[float, int, int | None]] = []
    blokada = threading.Lock()

    def postep(etap: str, **pola) -> None:
        if "kara" in pola:
            with blokada:
                punkty.append((round(uplynelo(), 2), pola["kara"], pola.get("dolna_granica")))

    def po_etapie_1(plan) -> None:
        zapisz_plan(plan, sciezka_planu)
        print(f"plan startowy bez naruszeń twardych zapisany po {uplynelo():.1f}s; optymalizuję")

    wynik = planista.rozwiaz(na_solver, args.workers, args.log, postep, args.ziarno, po_etapie_1)
    if not wynik.znaleziono:
        print(f"nie znaleziono planu (status {wynik.status}) w {uplynelo():.1f}s", file=sys.stderr)
        return 1
    zapisz_plan(wynik.plan, sciezka_planu)
    czas = uplynelo()

    raport = waliduj(dane, wynik.plan, wagi)
    miary = policz(dane, wynik.plan)
    (katalog / f"{sciezka_planu.stem}.html").write_text(
        html_planu(dane, wynik.plan, f"Plan zajęć ({Path(args.dane).name})"), encoding="utf-8"
    )
    with blokada:
        punkty_kopia = sorted(punkty)
    with open(katalog / "postep.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sekunda", "kara", "dolna_granica"])
        w.writerows(punkty_kopia)
    (katalog / "koszt.svg").write_text(svg_kosztu(punkty_kopia), encoding="utf-8")

    # wyniki.md i wyniki.json powstają na końcu, żeby czas całkowity obejmował walidację i eksport.
    przebieg = Przebieg(
        polecenie=_polecenie(sys.argv[1:] if argv is None else argv),
        dane=Path(args.dane).name,
        limit_s=args.limit,
        czas_s=czas,
        status=wynik.status,
        workers=args.workers,
        ziarno=args.ziarno,
        wagi=wagi,
        kara_modelu=wynik.cel,
        dolna_granica=wynik.dolna_granica,
        sprzet=dane_sprzetu,
        tylko_etap_1=wynik.tylko_etap_1,
        czas_calkowity_s=uplynelo(),
    )
    uwagi = spelnienie_uwag(dane, [(p, dane.zajecia[p.zajecia_id]) for p in wynik.plan if p.zajecia_id in dane.zajecia])
    (katalog / "wyniki.md").write_text(markdown(raport, miary, przebieg, uwagi), encoding="utf-8")
    podsumowanie = {
        **asdict(przebieg),
        "naruszenia": {str(n): raport.liczba_wg_ograniczenia().get(n, 0) for n in range(1, 11)},
        "miary": asdict(miary),
        "kara": raport.wynik_miekkich,
        "skladniki_kary": raport.miekkie,
        "kara_uwag": raport.wynik_uwag,
        "skladniki_kary_uwag": raport.uwagi,
        "uwagi_spelnione_w_tygodniu_7": sum(1 for _, k in uwagi if k == 0),
        "uwagi_rozpoznane": sum(1 for _, k in uwagi if k is not None),
    }
    (katalog / "wyniki.json").write_text(json.dumps(podsumowanie, ensure_ascii=False, indent=1), encoding="utf-8")

    etap = " (plan z etapu 1, optymalizacja nie dała planu)" if wynik.tylko_etap_1 else ""
    print(f"status: {wynik.status}{etap}; plan zapisany w {sciezka_planu} po {czas:.1f}s")
    print(f"czas całkowity: {uplynelo():.1f}s (limit {args.limit:.0f}s)")
    print(f"naruszenia twarde: {len(raport.naruszenia)}; kara: {raport.wynik_miekkich}; wyniki w {katalog}")
    for n in raport.naruszenia:
        print(f"  {n}")
    return 0 if raport.poprawny else 1
