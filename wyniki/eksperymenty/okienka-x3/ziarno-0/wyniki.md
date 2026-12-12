# Wyniki generowania planu

Plik wygenerował `generuj.py` (wszystkie liczby poniżej policzył kod, nie ręczna kontrola).

- polecenie: `python generuj.py --dane requirements/dane_planu.json --wynik wyniki/eksperymenty/okienka-x3/ziarno-0/plan.json --limit 300.0 --ziarno 0 --workers 8 --waga okienka_studentow=9 --waga okienka_prowadzacych=6`
- dane: `dane_planu.json`
- status solvera: FEASIBLE
- czas generowania: 285.2 s (limit 300 s), od uruchomienia do zapisu planu
- czas całkowity: 285.2 s, razem z walidacją, eksportem i zapisem wyników
- solver: OR-Tools CP-SAT, 8 wątków, ziarno losowe 0

## Sprzęt

| Parametr | Wartość |
| --- | --- |
| procesor | AMD Ryzen 5 7600X 6-Core Processor |
| rdzenie logiczne | 12 |
| pamięć RAM | 15.2 GB |
| system | Linux 6.18.58.1-microsoft-standard-WSL2 |
| Python | 3.12.15 |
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
| okienka studentów | 16 |
| okienka prowadzących | 12 |
| zajęcia po 17:00 | 9 |
| zajęcia przed 9:00 | 8 |
| przeciążone dni | 0 |
| niespełnione preferencje | 16 (z 35 prowadzących z preferencją) |
| wykorzystanie sal | 83.4% |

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
| preferencja_dni | 5 | 59 | 295 |
| okienka_studentow | 9 | 200 | 1800 |
| okienka_prowadzacych | 6 | 115 | 690 |
| poza_godzinami | 1 | 270 | 270 |
| przeciazenie_dnia | 4 | 34 | 136 |
| zla_wielkosc_sali | 1 | 2881 | 2881 |
| **kara** | | | **6072** |

Solver minimalizuje funkcję celu modelu CP-SAT z tymi samymi wagami i z karą za uwagi prowadzących, ale okienka
i przeciążenie dnia liczy po dniu grupy lub prowadzącego łącznie ze wszystkich tygodni (razy 14), a nie w każdym
tygodniu osobno. Dlatego jej wartość dla tego planu to 4152, a nie 6072 + 118; dolna granica funkcji celu udowodniona przez solver to 2819.

## Uwagi prowadzących (`inne_uwagi`)

Uwagi z `dezyderaty_ogolne.inne_uwagi` to prośby, więc są ograniczeniami miękkimi (`solver/uwagi.py`).
W tygodniu 7 spełnionych jest 8 z 12 rozpoznanych uwag.

| Prowadzący | Uwaga | Jak ją rozumiemy | Kara w tygodniu 7 |
| --- | --- | --- | ---: |
| P07 | Proszę o zajęcia w budynku A, jeśli to możliwe | sale w budynku A | 1 |
| P10 | Proszę o jeden dzień w tygodniu bez zajęć | co najmniej jeden dzień tygodnia bez zajęć | 0 (spełniona) |
| P12 | Wolę zajęcia w godzinach popołudniowych | zajęcia od slotu 6 (od 13:15) | 3 |
| P21 | Proszę o przerwę między zajęciami nie dłuższą niż 2 godziny | najwyżej 1 pusty slot między zajęciami w dniu (przerwa ≤ 2 h) | 0 (spełniona) |
| P22 | Wolę zajęcia w godzinach porannych | zajęcia w slotach 1-5 (do 13:00) | 0 (spełniona) |
| P27 | Wolę zajęcia w godzinach porannych | zajęcia w slotach 1-5 (do 13:00) | 0 (spełniona) |
| P32 | Proszę o zajęcia w budynku A, jeśli to możliwe | sale w budynku A | 0 (spełniona) |
| P37 | Proszę nie planować zajęć po 17:00 | bez zajęć od slotu 10 | 0 (spełniona) |
| P38 | Proszę o zajęcia w budynku A, jeśli to możliwe | sale w budynku A | 4 |
| P45 | Wolę zajęcia w godzinach porannych | zajęcia w slotach 1-5 (do 13:00) | 0 (spełniona) |
| P47 | Proszę o jeden dzień w tygodniu bez zajęć | co najmniej jeden dzień tygodnia bez zajęć | 0 (spełniona) |
| P50 | Wolę zajęcia w godzinach popołudniowych | zajęcia od slotu 6 (od 13:15) | 2 |

Kara w tygodniu 7: spotkania w innym budynku, sloty o niechcianej porze, pusty slot przerwy ponad limit albo 1,
gdy prowadzący ma zajęcia we wszystkie dni tygodnia. W całym semestrze (suma po 14 tygodniach):

| Składnik | Waga | Wartość | Waga × wartość |
| --- | ---: | ---: | ---: |
| uwagi_prowadzacych | 1 | 118 | 118 |
| uwagi_po_godzinie | 3 | 0 | 0 |
| **kara za uwagi** | | | **118** |

Kara za uwagi jest w funkcji celu solvera, ale nie w karze z poprzedniej tabeli, bo tę samą karę liczy web
(edycja planu), który uwag nie zna.

Funkcja celu modelu w czasie działania: `postep.csv` i wykres `koszt.svg`.
