# Wyniki generowania planu

Plik wygenerował `generuj.py` (wszystkie liczby poniżej policzył kod, nie ręczna kontrola).

- polecenie: `python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 1800`
- dane: `dane_planu.json`
- status solvera: FEASIBLE
- czas generowania: 1770.5 s (limit 1800 s), od uruchomienia do zapisu planu
- solver: OR-Tools CP-SAT, 8 wątków, ziarno losowe 0

## Sprzęt

| Parametr | Wartość |
| --- | --- |
| procesor | AMD Ryzen 5 7600 6-Core Processor |
| rdzenie logiczne | 12 |
| pamięć RAM | 31.1 GB |
| system | Windows 10 |
| Python | 3.14.0 |
| OR-Tools | 9.15.6755 |

## Sprawdzenie poprawności

Liczba naruszeń każdego ograniczenia twardego z sekcji 5 README danych (walidator `solver/validator.py`,
niezależny od modelu solvera). Poprawny plan ma wszędzie 0.

| Ograniczenie (README, sekcja 5) | Liczba naruszeń |
| --- | ---: |
| 1. dzień, slot startowy i sala; sloty 1–12 | 0 |
| 2. liczba spotkań, tygodnie, częstotliwość | 0 |
| 3. kolizje prowadzących | 0 |
| 4. kolizje sal | 0 |
| 5. kolizje studentów | 0 |
| 6. typ sali, wyposażenie, dostępność | 0 |
| 7. pojemność sali | 0 |
| 8. dezyderaty i Rada Wydziału | 0 |
| 9. blokady stałe | 0 |
| 10. powiązania | 0 |
| **razem** | **0** |

## Wspólne miary jakości

Typowy tydzień = tydzień 7. Moduł `solver/miary.py`.

| Miara | Wartość |
| --- | ---: |
| okienka studentów | 17 |
| okienka prowadzących | 9 |
| zajęcia po 17:00 | 8 |
| zajęcia przed 9:00 | 6 |
| przeciążone dni | 0 |
| niespełnione preferencje | 17 (z 35 prowadzących z preferencją) |
| wykorzystanie sal | 83.7% |

Jak liczymy miary tam, gdzie zasady zostawiają wybór:

- **Okienka studentów** i **przeciążone dni**: dla każdej grupy z tabeli `grupy` bez grup `…-ALL`. Dzień grupy
  to jej zajęcia oraz zajęcia jej grup nadrzędnych (`grupa_nadrzedna`, aż do `…-ALL`), np. wykład dla rocznika.
  Przeciążony dzień to para (grupa, dzień) z więcej niż 8 zajętymi slotami.
- **Zajęcia po 17:00 / przed 9:00**: liczba spotkań w tygodniu 7, które zajmują choć jeden ze slotów 10–12 / slot 1.
- **Niespełnione preferencje**: prowadzący z preferencją i zajęciami w tygodniu 7. `skumulowane` jest spełniona,
  gdy liczba dni z zajęciami ≤ ⌈sloty prowadzącego w tygodniu / 8⌉; `nieskumulowane`, gdy
  zajęcia są w co najmniej min(3, liczba spotkań w tygodniu) różnych dniach.
- **Wykorzystanie sal**: średnia po wszystkich zajęciach z (`liczba_studentow` + `dodatkowi_studenci`) /
  pojemność sali × 100%. Każde zajęcia liczą się raz, bo mają jedną salę przez cały semestr.

## Funkcja kosztu (nasze wagi)

Kara = Σ waga × wartość. Wartości są sumowane po wszystkich 14 tygodniach (`solver/validator.py`, `ocen_miekkie`),
więc nie są porównywalne z miarami wspólnymi.

| Składnik | Waga | Wartość | Waga × wartość |
| --- | ---: | ---: | ---: |
| preferencja_dni | 5 | 56 | 280 |
| okienka_studentow | 3 | 216 | 648 |
| okienka_prowadzacych | 2 | 55 | 110 |
| poza_godzinami | 1 | 224 | 224 |
| przeciazenie_dnia | 4 | 0 | 0 |
| zla_wielkosc_sali | 1 | 2831 | 2831 |
| **kara** | | | **4093** |

Solver minimalizuje funkcję celu modelu CP-SAT z tymi samymi wagami, ale okienka i przeciążenie dnia liczy
po dniu grupy lub prowadzącego łącznie ze wszystkich tygodni (razy 14), a nie w każdym tygodniu osobno.
Dlatego jej wartość dla tego planu to 3363, a nie 4093; dolna granica funkcji celu udowodniona przez solver to 2743.

Funkcja celu modelu w czasie działania: `postep.csv` i wykres `koszt.svg`.
