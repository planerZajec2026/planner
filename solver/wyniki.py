"""wyniki.md: sprawdzenie poprawności (ograniczenia 1-10), wspólne miary jakości, nasza funkcja kosztu, czas i sprzęt."""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .miary import LIMIT_SLOTOW_DNIA, TYPOWY_TYDZIEN, Miary
from .uwagi import Uwaga
from .validator import Raport

OGRANICZENIA = {
    1: "dzień, slot startowy i sala; sloty 1–12",
    2: "liczba spotkań, tygodnie, częstotliwość",
    3: "kolizje prowadzących",
    4: "kolizje sal",
    5: "kolizje studentów",
    6: "typ sali, wyposażenie, dostępność",
    7: "pojemność sali",
    8: "dezyderaty i Rada Wydziału",
    9: "blokady stałe",
    10: "powiązania",
}


@dataclass
class Przebieg:
    polecenie: str
    dane: str
    limit_s: float
    czas_s: float
    status: str
    workers: int
    ziarno: int
    wagi: dict[str, int]
    kara_modelu: int | None = None
    dolna_granica: float | None = None
    sprzet: dict[str, str] = field(default_factory=dict)
    tylko_etap_1: bool = False
    czas_calkowity_s: float | None = None  # od uruchomienia do końca zapisu wyników (z walidacją i eksportem)


def _polecenie(*args: str) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _procesor() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            klucz = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return str(winreg.QueryValueEx(klucz, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    elif sys.platform == "darwin":
        if nazwa := _polecenie("sysctl", "-n", "machdep.cpu.brand_string"):
            return nazwa
    else:
        try:
            for linia in Path("/proc/cpuinfo").read_text().splitlines():
                if linia.startswith("model name"):
                    return linia.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def _ram_gb() -> float | None:
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stan = MEMORYSTATUSEX()
            stan.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stan))
            return stan.ullTotalPhys / 2**30
        if sys.platform == "darwin":
            return int(_polecenie("sysctl", "-n", "hw.memsize")) / 2**30
        for linia in Path("/proc/meminfo").read_text().splitlines():
            if linia.startswith("MemTotal:"):
                return int(linia.split()[1]) / 2**20
    except (OSError, ValueError, AttributeError):
        pass
    return None


def sprzet() -> dict[str, str]:
    ram = _ram_gb()
    try:
        from ortools import __version__ as ortools
    except ImportError:
        ortools = "?"
    return {
        "procesor": _procesor(),
        "rdzenie logiczne": str(os.cpu_count() or "?"),
        "pamięć RAM": f"{ram:.1f} GB" if ram else "?",
        "system": f"{platform.system()} {platform.release()}",
        "Python": platform.python_version(),
        "OR-Tools": ortools,
    }


def _uwagi(raport: Raport, przebieg: Przebieg, uwagi: list[tuple[Uwaga, int | None]]) -> list[str]:
    if not uwagi:
        return []
    spelnione = sum(1 for _, k in uwagi if k == 0)
    rozpoznane = sum(1 for _, k in uwagi if k is not None)
    return [
        "## Uwagi prowadzących (`inne_uwagi`)",
        "",
        "Uwagi z `dezyderaty_ogolne.inne_uwagi` to prośby, więc są ograniczeniami miękkimi (`solver/uwagi.py`).",
        f"W tygodniu {TYPOWY_TYDZIEN} spełnionych jest {spelnione} z {rozpoznane} rozpoznanych uwag"
        + (f" ({len(uwagi) - rozpoznane} nierozpoznanych)." if rozpoznane < len(uwagi) else "."),
        "",
        "| Prowadzący | Uwaga | Jak ją rozumiemy | Kara w tygodniu 7 |",
        "| --- | --- | --- | ---: |",
        *[
            f"| {u.prowadzacy} | {u.tekst} | {u.opis()} | {'—' if k is None else ('0 (spełniona)' if k == 0 else k)} |"
            for u, k in uwagi
        ],
        "",
        "Kara w tygodniu 7: spotkania w innym budynku, sloty o niechcianej porze, pusty slot przerwy ponad limit albo 1,",
        "gdy prowadzący ma zajęcia we wszystkie dni tygodnia. W całym semestrze (suma po 14 tygodniach):",
        "",
        "| Składnik | Waga | Wartość | Waga × wartość |",
        "| --- | ---: | ---: | ---: |",
        *[
            f"| {k} | {przebieg.wagi.get(k, 0)} | {v} | {przebieg.wagi.get(k, 0) * v} |"
            for k, v in raport.uwagi.items()
        ],
        f"| **kara za uwagi** | | | **{raport.wynik_uwag}** |",
        "",
        "Kara za uwagi jest w funkcji celu solvera, ale nie w karze z poprzedniej tabeli, bo tę samą karę liczy web",
        "(edycja planu), który uwag nie zna.",
        "",
    ]


def markdown(
    raport: Raport, miary: Miary, przebieg: Przebieg, uwagi: list[tuple[Uwaga, int | None]] | None = None
) -> str:
    liczby = raport.liczba_wg_ograniczenia()
    w = [
        "# Wyniki generowania planu",
        "",
        "Plik wygenerował `generuj.py` (wszystkie liczby poniżej policzył kod, nie ręczna kontrola).",
        "",
        f"- polecenie: `{przebieg.polecenie}`",
        f"- dane: `{przebieg.dane}`",
        f"- status solvera: {przebieg.status}"
        + (" (plan startowy z etapu 1: optymalizacja nie zwróciła planu w limicie czasu)" if przebieg.tylko_etap_1 else ""),
        f"- czas generowania: {przebieg.czas_s:.1f} s (limit {przebieg.limit_s:.0f} s), od uruchomienia do zapisu planu",
        *(
            [f"- czas całkowity: {przebieg.czas_calkowity_s:.1f} s, razem z walidacją, eksportem i zapisem wyników"]
            if przebieg.czas_calkowity_s is not None
            else []
        ),
        f"- solver: OR-Tools CP-SAT, {przebieg.workers} wątków, ziarno losowe {przebieg.ziarno}",
        "",
        "## Sprzęt",
        "",
        "| Parametr | Wartość |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in przebieg.sprzet.items()],
        "",
        "## Sprawdzenie poprawności",
        "",
        "Liczba naruszeń każdego ograniczenia twardego z sekcji 5 README danych (walidator `solver/validator.py`,",
        "niezależny od modelu solvera). Poprawny plan ma wszędzie 0.",
        "",
        "| Ograniczenie (README, sekcja 5) | Liczba naruszeń |",
        "| --- | ---: |",
        *[f"| {n}. {opis} | {liczby.get(n, 0)} |" for n, opis in OGRANICZENIA.items()],
        f"| **razem** | **{len(raport.naruszenia)}** |",
        "",
        "## Wspólne miary jakości",
        "",
        f"Typowy tydzień = tydzień {TYPOWY_TYDZIEN}. Moduł `solver/miary.py`.",
        "",
        "| Miara | Wartość |",
        "| --- | ---: |",
        f"| okienka studentów | {miary.okienka_studentow} |",
        f"| okienka prowadzących | {miary.okienka_prowadzacych} |",
        f"| zajęcia po 17:00 | {miary.zajecia_po_17} |",
        f"| zajęcia przed 9:00 | {miary.zajecia_przed_9} |",
        f"| przeciążone dni | {miary.przeciazone_dni} |",
        f"| niespełnione preferencje | {miary.niespelnione_preferencje} (z {miary.prowadzacy_z_preferencja} prowadzących z preferencją) |",
        f"| wykorzystanie sal | {miary.wykorzystanie_sal_proc:.1f}% |",
        "",
        "Jak liczymy miary tam, gdzie zasady zostawiają wybór:",
        "",
        "- **Okienka studentów** i **przeciążone dni**: dla każdej grupy z tabeli `grupy` bez grup `…-ALL`. Dzień grupy",
        "  to jej zajęcia oraz zajęcia jej grup nadrzędnych (`grupa_nadrzedna`, aż do `…-ALL`), np. wykład dla rocznika.",
        f"  Przeciążony dzień to para (grupa, dzień) z więcej niż {LIMIT_SLOTOW_DNIA} zajętymi slotami.",
        "- **Zajęcia po 17:00 / przed 9:00**: liczba spotkań w tygodniu 7, które zajmują choć jeden ze slotów 10–12 / slot 1.",
        "- **Niespełnione preferencje**: prowadzący z preferencją i zajęciami w tygodniu 7. `skumulowane` jest spełniona,",
        f"  gdy liczba dni z zajęciami ≤ ⌈sloty prowadzącego w tygodniu / {LIMIT_SLOTOW_DNIA}⌉; `nieskumulowane`, gdy",
        "  zajęcia są w co najmniej min(3, liczba spotkań w tygodniu) różnych dniach.",
        "- **Wykorzystanie sal**: średnia po wszystkich zajęciach z (`liczba_studentow` + `dodatkowi_studenci`) /",
        "  pojemność sali × 100%. Każde zajęcia liczą się raz, bo mają jedną salę przez cały semestr.",
        "",
        "## Funkcja kosztu (nasze wagi)",
        "",
        "Kara = Σ waga × wartość. Wartości są sumowane po wszystkich 14 tygodniach (`solver/validator.py`, `ocen_miekkie`),",
        "więc nie są porównywalne z miarami wspólnymi.",
        "",
        "| Składnik | Waga | Wartość | Waga × wartość |",
        "| --- | ---: | ---: | ---: |",
        *[
            f"| {k} | {przebieg.wagi.get(k, 0)} | {v} | {przebieg.wagi.get(k, 0) * v} |"
            for k, v in raport.miekkie.items()
        ],
        f"| **kara** | | | **{raport.wynik_miekkich}** |",
        "",
    ]
    if przebieg.kara_modelu is not None:
        w += [
            "Solver minimalizuje funkcję celu modelu CP-SAT z tymi samymi wagami i z karą za uwagi prowadzących, ale okienka",
            "i przeciążenie dnia liczy po dniu grupy lub prowadzącego łącznie ze wszystkich tygodni (razy 14), a nie w każdym",
            f"tygodniu osobno. Dlatego jej wartość dla tego planu to {przebieg.kara_modelu}, a nie"
            f" {raport.wynik_miekkich} + {raport.wynik_uwag}"
            + (
                f"; dolna granica funkcji celu udowodniona przez solver to {przebieg.dolna_granica:.0f}."
                if przebieg.dolna_granica is not None
                else "."
            ),
            "",
        ]
    w += _uwagi(raport, przebieg, uwagi or [])
    w += ["Funkcja celu modelu w czasie działania: `postep.csv` i wykres `koszt.svg`.", ""]
    return "\n".join(w)
