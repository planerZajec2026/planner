"""Eksperymenty do raportu: kilka ustawień generatora, każde powtórzone z różnymi ziarnami, i tabela porównawcza.

    python -m solver.eksperymenty --dane requirements/dane_planu.json --limit 300 --powtorzenia 3

Każde uruchomienie to zwykłe `generuj.py` z własnym katalogiem (KATALOG/<ustawienie>/ziarno-<n>/ z wyniki.md,
wyniki.json i wykresem kosztu; plan.json i plan.html zostają tylko z --zachowaj-plany). Katalog przebiegu jest
czyszczony przed startem. Na końcu powstaje KATALOG/podsumowanie.md: średnie i zakresy kary, wspólnych miar jakości
i czasu dla każdego uruchomionego ustawienia, tylko z przebiegów tego uruchomienia.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from statistics import mean

from .generuj_plan import main as generuj

# Ustawienie -> dodatkowe argumenty generuj.py. Wagi zmieniają funkcję kosztu, więc kary z różnych wag nie są
# porównywalne; porównujemy je wspólnymi miarami jakości.
USTAWIENIA: dict[str, list[str]] = {
    "8-watkow": ["--workers", "8"],
    "1-watek": ["--workers", "1"],
    "okienka-x3": ["--workers", "8", "--waga", "okienka_studentow=9", "--waga", "okienka_prowadzacych=6"],
}

MIARY = [
    ("okienka_studentow", "okienka stud."),
    ("okienka_prowadzacych", "okienka prow."),
    ("zajecia_po_17", "po 17:00"),
    ("zajecia_przed_9", "przed 9:00"),
    ("przeciazone_dni", "przeciąż. dni"),
    ("niespelnione_preferencje", "niespeł. pref."),
    ("wykorzystanie_sal_proc", "wykorz. sal %"),
]


def _zakres(wartosci: list[float]) -> str:
    if len(set(wartosci)) == 1:
        return f"{wartosci[0]:.10g}"
    return f"{mean(wartosci):.1f} ({min(wartosci):.10g}–{max(wartosci):.10g})"


def katalog_przebiegu(katalog: Path, nazwa: str, ziarno: int) -> Path:
    return katalog / nazwa / f"ziarno-{ziarno}"


def podsumowanie(katalog: Path, limit: float, ustawienia: list[str], powtorzenia: int) -> str:
    """Tabela tylko z przebiegów tego uruchomienia: ustawienia z listy, ziarna 0..powtorzenia-1.

    Przebieg bez wyniki.json (solver nie znalazł planu) liczy się jako nieudany: w kolumnie powtórzeń jest
    „udane z wszystkich”, a średnie są z udanych."""
    wiersze = [
        "# Porównanie ustawień generatora",
        "",
        f"Limit czasu {limit:.0f} s na uruchomienie. Wartości: średnia (min–max) z powtórzeń o różnych ziarnach.",
        "Kara wg walidatora (wyniki.md); dolna granica dotyczy funkcji celu modelu CP-SAT, liczonej trochę inaczej.",
        "Kary z różnymi wagami nie są porównywalne, wspólne miary jakości tak.",
        "",
        "| Ustawienie | Powtórzenia | Naruszenia | Kara | Dolna granica | Czas [s] | "
        + " | ".join(n for _, n in MIARY) + " |",
        "| --- | ---: | ---: | ---: | ---: | ---: | " + " | ".join("---:" for _ in MIARY) + " |",
    ]
    for nazwa in ustawienia:
        pliki = [katalog_przebiegu(katalog, nazwa, z) / "wyniki.json" for z in range(powtorzenia)]
        wyniki = [json.loads(p.read_text(encoding="utf-8")) for p in pliki if p.exists()]
        udane = str(len(wyniki)) if len(wyniki) == powtorzenia else f"{len(wyniki)} z {powtorzenia}"
        if not wyniki:
            wiersze.append(f"| {nazwa} | {udane} | " + " | ".join("—" for _ in range(4 + len(MIARY))) + " |")
            continue
        granice = [w["dolna_granica"] for w in wyniki if w.get("dolna_granica") is not None]
        wiersze.append(
            f"| {nazwa} | {udane} | {_zakres([sum(w['naruszenia'].values()) for w in wyniki])} "
            f"| {_zakres([w['kara'] for w in wyniki])} | {_zakres(granice) if granice else '—'} "
            f"| {_zakres([round(w['czas_s'], 1) for w in wyniki])} | "
            + " | ".join(_zakres([w["miary"][k] for w in wyniki]) for k, _ in MIARY)
            + " |"
        )
    wiersze += ["", "Ustawienia (argumenty `generuj.py`):", ""]
    wiersze += [f"- `{n}`: `{' '.join(USTAWIENIA[n])}`" for n in ustawienia]
    return "\n".join(wiersze) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m solver.eksperymenty")
    p.add_argument("--dane", required=True)
    p.add_argument("--limit", type=float, default=300)
    p.add_argument("--powtorzenia", type=int, default=3)
    p.add_argument("--katalog", default="wyniki/eksperymenty")
    p.add_argument("--ustawienia", nargs="*", choices=list(USTAWIENIA), help="domyślnie wszystkie")
    p.add_argument(
        "--zachowaj-plany", action="store_true",
        help="zostaw plan.json i plan.html każdego przebiegu (domyślnie usuwane, tabela ich nie potrzebuje)",
    )
    args = p.parse_args(argv)
    katalog = Path(args.katalog)
    ustawienia = args.ustawienia or list(USTAWIENIA)

    nieudane = 0
    for nazwa in ustawienia:
        for ziarno in range(args.powtorzenia):
            cel = katalog_przebiegu(katalog, nazwa, ziarno)
            # Stare pliki z poprzedniego uruchomienia nie mogą trafić do tabeli, gdy ten przebieg się nie uda.
            shutil.rmtree(cel, ignore_errors=True)
            print(f"== {nazwa}, ziarno {ziarno}")
            kod = generuj(
                ["--dane", args.dane, "--wynik", str(cel / "plan.json"), "--limit", str(args.limit),
                 "--ziarno", str(ziarno), *USTAWIENIA[nazwa]]
            )
            if not (cel / "wyniki.json").exists():
                nieudane += 1
                print(f"   nie znaleziono planu (kod {kod})")
            if not args.zachowaj_plany:
                for plik in ("plan.json", "plan.html"):
                    (cel / plik).unlink(missing_ok=True)
    (katalog / "podsumowanie.md").write_text(
        podsumowanie(katalog, args.limit, ustawienia, args.powtorzenia), encoding="utf-8"
    )
    print(f"podsumowanie: {katalog / 'podsumowanie.md'}")
    return 1 if nieudane else 0


if __name__ == "__main__":
    raise SystemExit(main())
