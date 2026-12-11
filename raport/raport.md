<!--
SZKIC raportu. Przed oddaniem:
- uzupełnić miejsca oznaczone TODO (strona tytułowa, zrzuty ekranu, zaangażowanie, użycie AI),
- sprawdzić, że liczby w rozdziale 3 zgadzają się z wyniki/wyniki.md i wyniki/eksperymenty/podsumowanie.md,
- wyeksportować do PDF jako raport/raport.pdf (6–10 stron bez strony tytułowej i załączników).
-->

# Generator planu zajęć: raport

**Zespół:** TODO nazwa zespołu
**Skład:** TODO imiona i nazwiska
**Repozytorium:** https://github.com/planerZajec2026/planner (tag `v1.0`)
**Aplikacja:** https://studia-planer.vercel.app

---

## 1. Model problemu

**Dane.** `solver/data.py` wczytuje `dane_planu.json` do niezmiennych struktur: zajęcia (cykle spotkań), sale,
grupy z grupami nadrzędnymi, blokady stałe, terminy wykluczone prowadzących (dezyderaty i Rada Wydziału dla członków
rady) i preferencje dni. Kolizje grup liczymy sami ze `studenci_grupy`: dwie grupy kolidują, gdy mają wspólnego
studenta. Tabela `kolizje_grup` służy tylko do kontroli spójności danych (`python -m solver.cli dane`).

**Plan.** Dla każdych zajęć: dzień planu 1–5, slot startowy 1–12, sala i lista tygodni 1–14 (format w README).
Jeden wiersz `zajecia` to cykl spotkań o stałym dniu, godzinie i sali, więc plan jest tygodniowy, a tygodnie
określają, w których wystąpieniach dnia zajęcia się odbywają.

**Czas.** Start zajęć kodujemy jako `t = 12·(dzień−1) + (slot−1)`, czyli 0..59. Dziedzina `t` obejmuje tylko starty,
przy których wszystkie sloty zajęć mieszczą się w dniu i nie trafiają w godziny wykluczone przez któregokolwiek
z prowadzących (ograniczenie 8) ani w blokady stałe grup kolidujących z grupami zajęć (ograniczenie 9). Te dwa
ograniczenia są więc spełnione z konstrukcji, bez dodatkowych więzów.

**Tygodnie i częstotliwość.** Dla `co_tydzien` tygodnie są stałe (zakres bez `tygodnie_niedostepne`). Dla
`co_2_tygodnie` jedna zmienna logiczna wybiera parzystość, a obecność w tygodniu `w` to ta zmienna albo jej
zaprzeczenie. Dla `wybrane_tygodnie` każdy dostępny tydzień ma zmienną logiczną, a ich suma równa się
`liczba_spotkan`.

**Sale.** Dla zajęć bierzemy tylko sale z dozwolonym typem (albo z `dozwolone_sale`), wymaganym wyposażeniem
i pojemnością ≥ `liczba_studentow + dodatkowi_studenci` (ograniczenia 6 i 7 z konstrukcji). Zmienne `x[zajęcia, sala]`
z więzem „dokładnie jedna”.

**Kolizje (3, 4, 5).** Dwa spotkania nakładają się, gdy mają ten sam dzień, wspólny slot i wspólny tydzień. Dla każdego
zasobu (prowadzący, sala, student) i każdego tygodnia dodajemy `NoOverlap` na przedziałach `[t, t + sloty)` zajęć,
które w tym tygodniu istnieją (przedziały opcjonalne, gdy obecność zależy od wyboru tygodni lub sali). Studentów nie
modelujemy pojedynczo: każdy unikalny zbiór grup, do których należy jakiś student, daje jeden zasób, a zbiory zawarte
w innych pomijamy. Kolizje wynikają więc dokładnie ze `studenci_grupy`.

**Powiązania (10).** `rozne_dni`: dni zajęć z jednego powiązania są różne. `ten_sam_termin`: te same `t` i ta sama sala.

**Walidator.** `solver/validator.py` sprawdza gotowy plan bez użycia modelu solvera, bezpośrednio z danych, i liczy
naruszenia każdego z ograniczeń 1–10. Każde ograniczenie ma test, który je łamie (`solver/tests/test_validator.py`).

## 2. Metoda

**Algorytm.** OR-Tools CP-SAT w dwóch etapach (`solver/model.py`):

1. *Plan dopuszczalny:* model tylko z ograniczeniami twardymi, limit min(½ limitu, 60 s). Na `dane_planu.json`
   etap kończy się zwykle w około sekundę. Plan od razu trafia do pliku wynikowego.
2. *Optymalizacja:* plan z etapu 1 jest podpowiedzią (`AddHint`), dochodzą zmienne pomocnicze (one-hot czasu
   startu, zajętość slotów w dniu) i funkcja celu. Solver minimalizuje ją do końca limitu.

**Funkcja celu** (wagi w `solver/weights.py`):

| Składnik | Waga | Jednostka |
| --- | ---: | --- |
| preferencja dni (`skumulowane`: każdy dzień z zajęciami; `nieskumulowane`: brakujący dzień do min(3, liczba zajęć)) | 5 | dzień |
| okienka studentów (dzień grupy razem z grupami nadrzędnymi) | 3 | slot × tydzień |
| okienka prowadzących | 2 | slot × tydzień |
| zajęcia przed 9:00 i po 17:00 | 1 | slot × spotkanie |
| przeciążenie dnia grupy ponad 8 slotów | 4 | slot × tydzień |
| za duża sala | 1 | punkt procentowy wolnych miejsc |

**Dlaczego CP-SAT.** Problem ma dużo ograniczeń „nie nakładaj się” z wyborem tygodni i sal. CP-SAT ma do tego gotowe
więzy (`NoOverlap` z przedziałami opcjonalnymi), szybko znajduje plan dopuszczalny, a przy optymalizacji podaje
dolną granicę kary, więc widać, jak daleko jest do optimum. Solver działa równolegle (portfolio strategii na wielu
wątkach) i przyjmuje limit czasu jako parametr.

**Dlaczego dwa etapy.** Jeden model z funkcją celu od początku był wolniejszy w znalezieniu pierwszego planu:
zmienne pomocnicze kosztów wydłużają propagację. Oddzielny etap 1 daje poprawny plan po sekundzie, więc nawet krótki
limit kończy się planem bez naruszeń. TODO: opisać inne próbowane i odrzucone podejścia (jeśli były), np. heurystyki
zachłanne albo przeszukiwanie lokalne.

**Parametry solvera.** `num_workers` = min(8, liczba rdzeni logicznych) (argument `--workers`), `max_time_in_seconds` =
limit minus czas wczytania i budowy modelu oraz zapas 5% (od 2 do 30 s) na walidację i zapis, `random_seed` = 0
(argument `--ziarno`). Przy kilku wątkach CP-SAT nie jest w pełni deterministyczny, dlatego eksperymenty powtarzamy
z różnymi ziarnami.

## 3. Eksperymenty

**Sprzęt:** TODO z `wyniki/wyniki.md` (procesor, rdzenie, RAM, system, wersje Pythona i OR-Tools).

**Wynik dla `dane_planu.json`** (`python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json
--limit 1800`): TODO przepisać z `wyniki/wyniki.md` tabelę naruszeń (wszędzie 0), wspólne miary jakości, składniki
kary z wagami, czas i dolną granicę.

**Kara w czasie działania:** wykres `wyniki/koszt.svg` (dane w `wyniki/postep.csv`). TODO wstawić wykres i opisać:
duży spadek w pierwszych sekundach optymalizacji, potem powolne poprawki; odległość od dolnej granicy.

**Porównanie ustawień** (`python -m solver.eksperymenty --dane requirements/dane_planu.json --limit 300
--powtorzenia 3`, tabela w `wyniki/eksperymenty/podsumowanie.md`): 8 wątków, 1 wątek i wagi okienek ×3, każde
z 3 ziarnami. TODO przepisać tabelę i wnioski.

## 4. Architektura

```
             dane_planu.json / .xlsx
                     │
     ┌───────────────┴──────────────────┐
     │                                  │
     ▼                                  ▼
 generuj.py  (wiersz poleceń)       Interfejs Next.js (Vercel)
     │                                  │  /import: wczytanie danych do bazy
     ▼                                  ▼
 solver/data.py ── wczytanie        Supabase (Postgres): dane, plan_zajec,
     │                                  generation_jobs (kolejka zadań)
     ▼                                  │
 solver/model.py ── CP-SAT              ▼
     │  etap 1 → zapis planu         solver/worker.py (GitHub Actions / Docker):
     │  etap 2 → lepsze plany          bierze zadanie, woła solver/model.py,
     ▼                                  zapisuje plan i postęp w bazie
 solver/validator.py ── ograniczenia 1–10, kara      │
 solver/miary.py ── wspólne miary                     ▼
 solver/eksport.py, wyniki.py ── plan.html,      /plan, /harmonogram, /plan/edycja:
                       wyniki.md, koszt.svg       widoki, ręczna edycja, eksport xlsx
```

Moduły solvera: `data` (wczytanie i struktury), `checks` (spójność danych), `model` (CP-SAT), `validator`
(niezależna kontrola planu), `miary` (wspólne miary jakości), `eksport` i `wyniki` (plan.html, wyniki.md, wykres),
`generuj_plan` (polecenie `generuj.py`), `eksperymenty` (porównania), `worker`, `db` i `progress` (kolejka zadań
z interfejsu i postęp liczenia). Generator z wiersza poleceń nie korzysta z bazy ani z internetu.

## 5. Interfejs

TODO zrzuty ekranu z https://studia-planer.vercel.app:

- `/import`: wczytanie `dane_planu.json` / `.xlsx`,
- `/generator`: uruchomienie generatora (limit, wagi), postęp etapów, kara i lista problemów planu,
- `/plan`: tabela i kalendarz tygodnia z filtrami rocznik, grupa, prowadzący, sala, dzień i tydzień; eksport xlsx,
- `/plan/edycja`: ręczne przenoszenie zajęć na inny termin lub salę z podglądem naruszeń i zmiany kary,
- `/harmonogram`, `/harmonogram-prowadzacych`: kalendarze grupy i prowadzącego.

## 6. Ograniczenia i wnioski

- Solver nie dowodzi optymalności: po 30 minutach zostaje różnica między karą a dolną granicą (rozdział 3).
- Funkcja celu w modelu liczy okienka i przeciążenie po dniu niezależnie od tygodnia (suma zajęć ze wszystkich
  tygodni), a walidator w każdym tygodniu osobno. Dla zajęć co 2 tygodnie model może więc widzieć okienko, którego
  w danym tygodniu nie ma, i odwrotnie.
- Przy kilku wątkach wynik zależy od przebiegu, nie tylko od ziarna; powtórzenia dają różne kary.
- Nie modelujemy `dezyderaty_ogolne.inne_uwagi` (tekst dowolny).
- TODO: co byśmy poprawili, np. przeszukiwanie lokalne (LNS) na gotowym planie albo dokładniejszy model okienek
  w tygodniach.

## 7. Zaangażowanie członków zespołu

TODO dla każdej osoby: za co odpowiadała, które części systemu, eksperymentów i raportu przygotowała, udział w pracy.

| Osoba | Części systemu | Eksperymenty / raport | Udział |
| --- | --- | --- | --- |
| … | … | … | …% |

## 8. Użycie narzędzi AI

TODO: do czego i w jakim zakresie zespół używał narzędzi AI (np. asystent programistyczny przy kodzie, testach,
dokumentacji, przeglądzie kodu).
