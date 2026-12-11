"""Eksperymenty do raportu: kilka ustawień generatora, każde powtórzone z różnymi ziarnami, i tabela porównawcza.

    python -m solver.eksperymenty --dane requirements/dane_planu.json --limit 300 --powtorzenia 3

Każde uruchomienie to zwykłe `generuj.py` z własnym katalogiem (KATALOG/<ustawienie>/ziarno-<n>/ z planem,
wyniki.md, wykresem kosztu itd.). Na końcu powstaje KATALOG/podsumowanie.md: średnie i zakresy kary,
wspólnych miar jakości i czasu dla każdego ustawienia.
"""

from __future__ import annotations

import argparse
import json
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


def podsumowanie(katalog: Path, limit: float) -> str:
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
    for nazwa in USTAWIENIA:
        wyniki = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((katalog / nazwa).glob("*/wyniki.json"))]
        if not wyniki:
            continue
        granice = [w["dolna_granica"] for w in wyniki if w.get("dolna_granica") is not None]
        wiersze.append(
            f"| {nazwa} | {len(wyniki)} | {_zakres([sum(w['naruszenia'].values()) for w in wyniki])} "
            f"| {_zakres([w['kara'] for w in wyniki])} | {_zakres(granice) if granice else '—'} "
            f"| {_zakres([round(w['czas_s'], 1) for w in wyniki])} | "
            + " | ".join(_zakres([w["miary"][k] for w in wyniki]) for k, _ in MIARY)
            + " |"
        )
    wiersze += ["", "Ustawienia (argumenty `generuj.py`):", ""]
    wiersze += [f"- `{n}`: `{' '.join(a)}`" for n, a in USTAWIENIA.items()]
    return "\n".join(wiersze) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m solver.eksperymenty")
    p.add_argument("--dane", required=True)
    p.add_argument("--limit", type=float, default=300)
    p.add_argument("--powtorzenia", type=int, default=3)
    p.add_argument("--katalog", default="wyniki/eksperymenty")
    p.add_argument("--ustawienia", nargs="*", choices=list(USTAWIENIA), help="domyślnie wszystkie")
    args = p.parse_args(argv)
    katalog = Path(args.katalog)

    for nazwa in args.ustawienia or USTAWIENIA:
        for ziarno in range(args.powtorzenia):
            cel = katalog / nazwa / f"ziarno-{ziarno}"
            print(f"== {nazwa}, ziarno {ziarno}")
            generuj(
                ["--dane", args.dane, "--wynik", str(cel / "plan.json"), "--limit", str(args.limit),
                 "--ziarno", str(ziarno), *USTAWIENIA[nazwa]]
            )
    (katalog / "podsumowanie.md").write_text(podsumowanie(katalog, args.limit), encoding="utf-8")
    print(f"podsumowanie: {katalog / 'podsumowanie.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
