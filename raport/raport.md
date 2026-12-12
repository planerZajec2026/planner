# Generator planu zajęć: raport

**Zespół:** Studenci zaoczni\
**Skład:** Mateusz Jaworski, Wojciech Jabłoński, Kuba Szczech\
**Repozytorium:** https://github.com/planerZajec2026/planner (tag `v1.0`)\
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
i pojemnością co najmniej `liczba_studentow + dodatkowi_studenci` (ograniczenia 6 i 7 z konstrukcji). Zmienne `x[zajęcia, sala]`
z więzem „dokładnie jedna”.

**Kolizje (3, 4, 5).** Dwa spotkania nakładają się, gdy mają ten sam dzień, wspólny slot i wspólny tydzień. Dla każdego
zasobu (prowadzący, sala, student) i każdego tygodnia dodajemy `NoOverlap` na przedziałach `[t, t + sloty)` zajęć,
które w tym tygodniu istnieją (przedziały opcjonalne, gdy obecność zależy od wyboru tygodni lub sali). Studentów nie
modelujemy pojedynczo: każdy unikalny zbiór grup, do których należy jakiś student, daje jeden zasób, a zbiory zawarte
w innych pomijamy. Kolizje wynikają więc dokładnie ze `studenci_grupy`.

**Powiązania (10).** `rozne_dni`: dni zajęć z jednego powiązania są różne. `ten_sam_termin`: te same `t` i ta sama sala.

**Uwagi prowadzących.** `dezyderaty_ogolne.inne_uwagi` to swobodny tekst, więc `solver/uwagi.py` rozpoznaje go
wzorcami i zamienia na ograniczenia miękkie. W danych jest 12 uwag pięciu rodzajów: sale w budynku A, jeden dzień
w tygodniu bez zajęć, zajęcia rano (sloty 1–5) albo po południu (od slotu 6), przerwa najwyżej 2 godziny (czyli
najwyżej jeden pusty slot, bo k pustych slotów to przerwa k h 15 min) oraz brak zajęć po 17:00. Uwaga, której wzorce
nie rozpoznają, jest wypisana w `wyniki.md` jako nierozpoznana, więc nowy zbiór danych nie zatrzyma generatora.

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
| uwagi: budynek, pora dnia / wolny dzień / przerwa | 1 | spotkanie / slot × spotkanie / tydzień / slot × tydzień |
| uwaga „bez zajęć po 17:00” | 3 | slot × spotkanie |

**Dlaczego CP-SAT.** Problem ma dużo ograniczeń „nie nakładaj się” z wyborem tygodni i sal. CP-SAT ma do tego gotowe
więzy (`NoOverlap` z przedziałami opcjonalnymi), szybko znajduje plan dopuszczalny, a przy optymalizacji podaje
dolną granicę kary, więc widać, jak daleko jest do optimum. Solver działa równolegle (portfolio strategii na wielu
wątkach) i przyjmuje limit czasu jako parametr.

**Dlaczego dwa etapy.** Jeden model z funkcją celu od początku był wolniejszy w znalezieniu pierwszego planu:
zmienne pomocnicze kosztów wydłużają propagację. Oddzielny etap 1 daje poprawny plan po sekundzie, więc nawet krótki
limit kończy się planem bez naruszeń.

**Co odrzuciliśmy.** Od początku używaliśmy tylko CP-SAT i nie implementowaliśmy innych algorytmów (heurystyk
zachłannych, przeszukiwania lokalnego, ILP). W obrębie CP-SAT odrzuciliśmy jeden model z funkcją celu od początku
(wolniejszy pierwszy plan, zob. wyżej) i liczenie na jednym wątku (rozdział 3: wyraźnie gorsza kara w tym samym czasie).

**Parametry solvera.** `num_workers` = min(8, liczba rdzeni logicznych) (argument `--workers`), `max_time_in_seconds` =
limit minus czas wczytania i budowy modelu oraz zapas 5% (od 2 do 30 s) na walidację i zapis, `random_seed` = 0
(argument `--ziarno`). Przy kilku wątkach CP-SAT nie jest w pełni deterministyczny, dlatego eksperymenty powtarzamy
z różnymi ziarnami.

## 3. Eksperymenty

**Sprzęt** (wszystkie przebiegi): AMD Ryzen 5 7600X (6 rdzeni, 12 wątków), kontener Docker
`python:3.12-slim` (Linux w WSL2, 15 GB RAM), Python 3.12, OR-Tools 9.15.

### Wynik dla `dane_planu.json`

`python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 1800` (8 wątków, ziarno 0),
jedno uruchomienie; pełne liczby w `wyniki/wyniki.md`. Plan zapisany po 1770,2 s.

**Sprawdzenie poprawności:** 0 naruszeń każdego z ograniczeń 1–10.

| Wspólna miara jakości (tydzień 7) | Wartość |
| --- | ---: |
| okienka studentów | 17 |
| okienka prowadzących | 4 |
| zajęcia po 17:00 | 8 |
| zajęcia przed 9:00 | 3 |
| przeciążone dni | 0 |
| niespełnione preferencje | 14 z 36 |
| wykorzystanie sal | 83,2% |

| Składnik naszej kary (14 tygodni) | Waga | Wartość | Waga × wartość |
| --- | ---: | ---: | ---: |
| preferencja dni | 5 | 56 | 280 |
| okienka studentów | 3 | 180 | 540 |
| okienka prowadzących | 2 | 38 | 76 |
| zajęcia przed 9:00 i po 17:00 | 1 | 240 | 240 |
| przeciążenie dnia | 4 | 0 | 0 |
| za duża sala | 1 | 2911 | 2911 |
| **kara** | | | **4047** |

Do tego kara za uwagi prowadzących: 121 (waga 1, kara za „bez zajęć po 17:00” z wagą 3 wynosi 0). W tygodniu 7
spełnionych jest 7 z 12 rozpoznanych uwag: częściowo niespełnione są dwie prośby o budynek A (P07: 2 spotkania, P38: 4 spotkania
w innym budynku) i trzy prośby o porę dnia (P12, P22, P50: po jednym slocie). Uwaga P37 (bez zajęć po 17:00), z większą wagą, jest spełniona.

Funkcja celu modelu dla tego planu wynosi 3549, a udowodniona dolna granica 2820, więc do optimum modelu zostaje
co najwyżej ok. 21%. Największy składnik kary to „za duża sala” (2911 z 4047).

![Funkcja celu modelu w czasie działania (`wyniki/koszt.svg`, dane w `wyniki/postep.csv`).](img/koszt.png){width=80%}

| Czas od uruchomienia | 60 s | 300 s | 600 s | 1200 s | 1800 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| funkcja celu modelu | 6 675 | 3 781 | 3 729 | 3 590 | 3 549 |

Etap 1 daje plan bez naruszeń po ok. 0,7 s. Pierwsze rozwiązanie etapu 2 pojawia się po ok. 37 s (prawdopodobnie
presolve dużego modelu z funkcją celu), potem funkcja celu szybko spada: po 5 minutach wynosi 3781, a dalsze 25 minut
obniża ją jeszcze o ok. 6%. Zdarzają się kilkuminutowe przerwy bez poprawy, po których solver znów znajduje lepszy plan.

### Porównanie ustawień

`python -m solver.eksperymenty --dane requirements/dane_planu.json --limit 300 --powtorzenia 3`: trzy ustawienia,
każde 3 razy (ziarna 0, 1, 2), limit 300 s. Średnia (min–max); tabela w `wyniki/eksperymenty/podsumowanie.md`.

| Ustawienie | Narusz. | Kara (min–max) | Okienka stud. | Okienka prow. | Po 17:00 | Przed 9:00 | Przeciąż. dni | Niespeł. pref. | Wykorz. sal |
| ------------- | ----: | ----------------: | -----: | -----: | -----: | -----: | -----: | -----: | -----: |
| 8 wątków | 0 | 4252 (4084–4350) | 20,7 | 4,3 | 15,0 | 9,0 | 1,0 | 16,7 | 83,4% |
| 1 wątek | 0 | 11 856 (9450–14 590) | 156,3 | 48,0 | 35,3 | 25,3 | 5,0 | 17,7 | 78,6% |
| wagi okienek ×3 | 0 | 5632* | 16,0 | 4,0 | 15,7 | 6,7 | 0,0 | 16,7 | 83,3% |

\* inne wagi, więc kara nie jest porównywalna z pozostałymi; porównujemy wspólne miary.

Wnioski:

- Wszystkie przebiegi dają plan bez naruszeń twardych, także jednowątkowy.
- Równoległe portfolio CP-SAT (8 wątków) daje w tym samym czasie ok. 2,4 raza mniejszą karę niż 1 wątek i lepsze
  wszystkie miary. Rozrzut między ziarnami przy 1 wątku jest duży (9450–14 590).
- Trzy razy większe wagi okienek zmniejszają okienka studentów (20,7 → 16,0, przy 8 wątkach od 10 do 37 zależnie od
  ziarna) i usuwają przeciążone dni (1,0 → 0), a przy tym zmniejszają liczbę zajęć przed 9:00 (9,0 → 6,7). Okienka
  prowadzących zostają podobne (4,3 → 4,0).
- 1800 s zamiast 300 s (8 wątków, ziarno 0) obniża karę z 4084 do 4047, ale okienka studentów w tygodniu 7 rosną z 10 do 17:
  dłuższy przebieg poprawia sumę po 14 tygodniach, nie miarę w tygodniu 7.
- Ten sam `random_seed` nie daje identycznego wyniku przy 8 wątkach, bo wątki portfolio współdzielą rozwiązania
  w kolejności zależnej od czasu.

## 4. Architektura

```
             dane_planu.json / .xlsx
                     |
     +---------------+------------------+
     |                                  |
     v                                  v
 generuj.py  (wiersz poleceń)       Interfejs Next.js (Vercel)
     |                                  |  /import: wczytanie danych do bazy
     v                                  v
 solver/data.py -- wczytanie        Supabase (Postgres): dane, plan_zajec,
     |                                  generation_jobs (kolejka zadań)
     v                                  |
 solver/model.py -- CP-SAT              v
     |  etap 1 -> zapis planu         solver/worker.py (GitHub Actions / Docker):
     |  etap 2 -> lepsze plany          bierze zadanie, woła solver/model.py,
     v                                  zapisuje plan i postęp w bazie
 solver/validator.py -- ograniczenia 1–10, kara      |
 solver/miary.py -- wspólne miary                     v
 solver/eksport.py, wyniki.py -- plan.html,      /plan, /harmonogram, /plan/edycja:
                       wyniki.md, koszt.svg       widoki, ręczna edycja, eksport xlsx
```

Moduły solvera: `data` (wczytanie i struktury), `checks` (spójność danych), `model` (CP-SAT), `validator`
(niezależna kontrola planu), `miary` (wspólne miary jakości), `eksport` i `wyniki` (plan.html, wyniki.md, wykres),
`generuj_plan` (polecenie `generuj.py`), `eksperymenty` (porównania), `worker`, `db` i `progress` (kolejka zadań
z interfejsu i postęp liczenia). Generator z wiersza poleceń nie korzysta z bazy ani z internetu.

## 5. Interfejs

Interfejs działa pod adresem https://studia-planer.vercel.app. Widoki:

- `/import`: wczytanie `dane_planu.json` / `.xlsx` do bazy,
- `/generator`: uruchomienie generatora (limit, wagi), postęp etapów, kara i lista miejsc, które ją podnoszą,
- `/plan`: tabela i kalendarz tygodnia z filtrami rocznik, grupa, prowadzący, sala, dzień i tydzień; eksport xlsx i JSON,
- `/plan/edycja`: ręczne przenoszenie zajęć na inny termin lub salę z podglądem konfliktów i zmiany kary,
- `/harmonogram`, `/harmonogram-prowadzacych`: kalendarze grupy i prowadzącego w wybranym tygodniu.

Zrzuty pokazują plan zapisany w bazie aplikacji (wygenerowany z interfejsu i poprawiony ręcznie), a nie plan
z `wyniki/`. Czytelny eksport planu z `wyniki/` (widoki rocznika, prowadzącego i sali) jest w `wyniki/plan.html`.

![Generator: parametry, wynik zadania i składniki kary.](img/generator.png){width=72%}

![Plan zajęć: tabela z filtrami i eksportem.](img/plan.png){width=72%}

![Harmonogram grupy INF1-R1-G1 w wybranym tygodniu.](img/harmonogram.png){width=72%}

![Harmonogram prowadzącego.](img/harmonogram-prowadzacych.png){width=72%}

![Edycja planu: przeciąganie zajęć na siatce tygodnia z kontrolą konfliktów.](img/edycja.png){width=72%}

## 6. Ograniczenia i wnioski

- Solver nie dowodzi optymalności: po 30 minutach funkcja celu (3549) jest o ok. 26% nad dolną granicą (2820).
- Funkcja celu w modelu liczy okienka i przeciążenie po dniu niezależnie od tygodnia (suma zajęć ze wszystkich
  tygodni), a walidator w każdym tygodniu osobno. Dla zajęć co 2 tygodnie model może więc widzieć okienko, którego
  w danym tygodniu nie ma, i odwrotnie.
- Przy kilku wątkach wynik zależy od przebiegu, nie tylko od ziarna; powtórzenia dają różne kary.
- Uwagi prowadzących (`inne_uwagi`) rozpoznajemy wzorcami tekstu. Uwaga sformułowana inaczej niż w danych zostanie
  pominięta (jest wtedy wypisana w `wyniki.md` jako nierozpoznana). Kara za uwagi nie wchodzi do kary liczonej przez
  interfejs przy ręcznej edycji, bo interfejs uwag nie zna.

Co byśmy poprawili:

- przeszukiwanie lokalne (LNS) na gotowym planie: CP-SAT robi je wewnętrznie, ale własne sąsiedztwa (np. jeden
  rocznik albo jeden prowadzący naraz) mogłyby szybciej zmniejszać okienka,
- dokładniejszy model okienek i przeciążenia: osobno w każdym tygodniu, tak jak liczy walidator,
- uwagi prowadzących wpisywane w interfejsie jako dane strukturalne (rodzaj i parametr) zamiast swobodnego tekstu.

## 7. Zaangażowanie członków zespołu

<!-- DO UZUPEŁNIENIA przez zespół: za co odpowiadała każda osoba, które części systemu, eksperymentów i raportu
przygotowała oraz jaki był jej udział w pracy. -->

| Osoba | Części systemu | Eksperymenty / raport | Udział |
| --- | --- | --- | --- |
| Mateusz Jaworski | … | … | …% |
| Wojciech Jabłoński | … | … | …% |
| Kuba Szczech | … | … | …% |

## 8. Użycie narzędzi AI

Wymagania i plan pracy przygotował zespół: analizę zasad projektu i danych, wybór metody (CP-SAT), listę funkcji
systemu i kolejność etapów (specyfikacje w `docs/specs/`).

Z asystenta programistycznego **Claude Code** korzystaliśmy przy realizacji: dzielił wymagania na zadania
programistyczne i implementował je: kod solvera i interfejsu, testy, migracje bazy, przegląd kodu (code review)
i redakcję dokumentacji. Zespół przeglądał zmiany, uruchamiał system i decydował o tym, co trafia do repozytorium.
