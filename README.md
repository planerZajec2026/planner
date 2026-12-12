# Planner: generator planu zajęć

System, który z danych w formacie `dane_planu.json` układa semestralny plan zajęć wydziału. Każde zajęcia dostają dzień,
slot startowy, salę i tygodnie, a plan spełnia wszystkie ograniczenia twarde 1–10 z
[README danych](requirements/README.md), sekcja 5.

System ma dwie części:

- **Generator** (Python, [`solver/`](solver/)) układa plan, sprawdza go i liczy miary jakości. Uruchamia go
  [`generuj.py`](generuj.py) z wiersza poleceń, bez interfejsu i bez internetu.
- **Interfejs** (Next.js + Supabase, [`src/`](src/)) służy do importu danych, uruchamiania generatora, przeglądania
  planu (rocznik, grupa, prowadzący, sala), ręcznej edycji i eksportu do xlsx. Wdrożona wersja działa pod adresem
  **https://studia-planer.vercel.app**.

## Metoda

Plan układa solver **OR-Tools CP-SAT** w dwóch etapach:

1. **Plan dopuszczalny.** Model zawiera tylko ograniczenia twarde. Zmienne każdych zajęć to czas startu
   `t = 12·(dzień−1) + slot−1` (dziedzina bez godzin wykluczonych przez prowadzących, bez Rady Wydziału i bez blokad
   stałych), wybór sali spośród sal o dobrym typie, wyposażeniu i pojemności, oraz wybór tygodni (parzystość dla
   `co_2_tygodnie`, podzbiór dla `wybrane_tygodnie`). Kolizje prowadzących, sal i studentów to `NoOverlap` na
   przedziałach czasu w każdym tygodniu. Dla studentów budujemy jeden zasób na każdą kombinację grup, do której
   należy choć jeden student (`studenci_grupy`), więc kolizje wynikają z danych o studentach, a nie z nazw grup.
   Powiązania `rozne_dni` i `ten_sam_termin` są ograniczeniami równości i różności. Etap trwa zwykle około sekundy.
2. **Optymalizacja.** Plan z etapu 1 jest podpowiedzią startową, a solver do końca limitu czasu minimalizuje karę
   za ograniczenia miękkie: preferencje `skumulowane` / `nieskumulowane`, okienka studentów i prowadzących, zajęcia
   przed 9:00 i po 17:00, dni ponad 8 slotów, za duże sale oraz uwagi prowadzących z `dezyderaty_ogolne.inne_uwagi`
   (budynek, wolny dzień, pora dnia, długość przerwy, brak zajęć po danej godzinie;
   [`solver/uwagi.py`](solver/uwagi.py)). Wagi są w [`solver/weights.py`](solver/weights.py).

Niezależny walidator ([`solver/validator.py`](solver/validator.py)) sprawdza gotowy plan bez użycia modelu solvera
i liczy naruszenia każdego ograniczenia 1–10. Wspólne miary jakości z zasad oddania liczy
[`solver/miary.py`](solver/miary.py).

## Wymagania

- **Generator:** Python 3.12 lub nowszy (testowane na 3.12 i 3.14), pakiety z
  [`solver/requirements.txt`](solver/requirements.txt) (OR-Tools ≥ 9.10). System: Windows 10/11, Linux lub macOS.
  Do generowania nie jest potrzebny internet, baza danych ani Node.
- **Interfejs lokalnie (opcjonalnie):** Node.js 22 i Docker (lokalny Supabase przez `supabase` CLI z `devDependencies`).

## Instalacja

Polecenia po kolei, na nowym komputerze.

**Windows (PowerShell):**

```powershell
git clone https://github.com/planerZajec2026/planner.git
cd planner
git checkout v1.0

python --version                  # musi być 3.12 lub nowszy
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r solver/requirements.txt -r solver/requirements-dev.txt

python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 300
```

**Linux / macOS:**

```bash
git clone https://github.com/planerZajec2026/planner.git
cd planner
git checkout v1.0

python3 --version                 # musi być 3.12 lub nowszy
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r solver/requirements.txt -r solver/requirements-dev.txt

python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 300
```

Ostatnie polecenie to krótki test (5 minut). Pełne uruchomienie opisuje następny rozdział.

Typowe problemy:

- **`Fatal error in launcher: Unable to create process using ...`** przy `pip`: folder `.venv` został skopiowany
  z innego miejsca albo innego komputera. Środowiska wirtualnego nie da się przenieść, trzeba je utworzyć od nowa:
  `deactivate`, `Remove-Item -Recurse -Force .venv` (Linux / macOS: `rm -rf .venv`) i znów kroki od `python -m venv`.
  Przy kopiowaniu projektu pomijaj `.venv` (i `node_modules`).
- **`ModuleNotFoundError: No module named 'ortools'`**: pakiety nie są zainstalowane w aktywnym środowisku. Aktywuj
  `.venv` i uruchom `python -m pip install ...` jak wyżej. `python -m pip` zamiast samego `pip` zawsze instaluje do
  Pythona, który jest aktywny.
- **PowerShell nie pozwala uruchomić `Activate.ps1`** (pytanie o niezaufanego wydawcę albo błąd o wyłączonych
  skryptach): odpowiedz `R` (raz) lub `A` (zawsze), albo raz wykonaj
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- **`FileNotFoundError: ... 'DANE.json'`**: `DANE.json` to tylko nazwa przykładowa. Dane z repozytorium leżą w
  `requirements/dane_planu.json`.

## Uruchomienie systemu

```bash
python generuj.py --dane DANE.json --wynik PLAN.json --limit 1800
```

| Argument | Znaczenie |
| --- | --- |
| `--dane` | plik danych w formacie `dane_planu.json` |
| `--wynik` | gdzie zapisać plan (format poniżej) |
| `--limit` | limit czasu w sekundach, domyślnie 1800 |

Na przykład dla danych z repozytorium:

```bash
python generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 1800
```

Limit obejmuje cały program: wczytanie danych, budowę modelu, solver i zapis wyników. Z limitu odejmujemy zapas
(5%, od 2 do 30 s) na walidację i zapis, a resztę dostaje solver jako `max_time_in_seconds`. Plan z etapu 1 trafia
do pliku od razu, a lepszy plan go nadpisuje (zapis atomowy). Po upływie limitu w pliku jest więc najlepszy plan
znaleziony do tej pory. Kod wyjścia 0 oznacza poprawny plan, 1 brak planu albo naruszenia.

Obok planu (albo w katalogu `--raport KATALOG`) program zapisuje:

| Plik | Zawartość |
| --- | --- |
| `wyniki.md` | liczba naruszeń ograniczeń 1–10, wspólne miary jakości (tydzień 7), nasza funkcja kosztu, czas i sprzęt |
| `<plan>.html` | czytelny eksport planu z widokami dla roczników, prowadzących i sal |
| `postep.csv`, `koszt.svg` | kara i dolna granica w czasie działania (dane i wykres) |

Dodatkowe argumenty (do eksperymentów): `--workers N` (wątki solvera, domyślnie min(8, liczba rdzeni)),
`--ziarno N` (`random_seed`, domyślnie 0), `--waga NAZWA=WARTOSC` (zmiana wagi, można powtarzać), `--log` (log CP-SAT).

Porównanie ustawień do raportu (każde ustawienie z kilkoma ziarnami, tabela w `wyniki/eksperymenty/podsumowanie.md`):

```bash
python -m solver.eksperymenty --dane requirements/dane_planu.json --limit 300 --powtorzenia 3
```

Ten sam program w Dockerze (obraz z [`solver/Dockerfile`](solver/Dockerfile), repozytorium montowane jako katalog
roboczy):

```bash
docker build -f solver/Dockerfile -t planner-solver .
docker run --rm -v "$PWD:/praca" -w /praca --entrypoint python planner-solver \
  generuj.py --dane requirements/dane_planu.json --wynik wyniki/plan.json --limit 1800
```

Inne polecenia generatora: `python -m solver.cli dane` (kontrola spójności danych) i
`python -m solver.cli waliduj --plan PLAN.json` (sprawdzenie dowolnego planu).

### Format planu

```json
{
 "przydzialy": [
  {"zajecia_id": "Z001", "dzien": 1, "slot": 3, "sala": "A281", "tygodnie": [1, 3, 5, 7, 9, 11, 13]}
 ]
}
```

Jeden przydział na każde zajęcia z tabeli `zajecia`:

- `dzien` to dzień planu 1–5 (poniedziałek–piątek), a `slot` to slot startowy 1–12. Zajęcia zajmują sloty od `slot`
  do `slot + sloty_na_spotkanie − 1`.
- `sala` to `id` z tabeli `sale`.
- `tygodnie` to numery tygodni 1–14, w których odbywają się spotkania. Dla `co_2_tygodnie` są to same tygodnie
  nieparzyste albo same parzyste.

## Wyniki

[`wyniki/`](wyniki/) zawiera plan dla `requirements/dane_planu.json` wygenerowany poleceniem z rozdziału
„Uruchomienie systemu” (`--limit 1800`), eksport `plan.html` i `wyniki.md`.

## Testy

```bash
python -m pytest solver/tests
```

Testy sprawdzają wczytywanie danych, każde ograniczenie twarde 1–10 w walidatorze, poprawność planów z solvera,
wspólne miary jakości, eksport i pełny przebieg `generuj.py` na małym zestawie danych. Testy workera z bazą danych
są pomijane, chyba że ustawisz `RUN_DB_TESTS=1` i uruchomisz lokalny Supabase.

Testy interfejsu:

```bash
npm ci
npm run test        # testy jednostkowe i komponentów (Vitest)
npm run test:e2e    # testy end-to-end (Playwright), wymagają lokalnego Supabase z danymi
```

## Interfejs

Wdrożona wersja: **https://studia-planer.vercel.app**.

| Strona | Co robi |
| --- | --- |
| `/import` | wczytanie `dane_planu.json` albo `dane_planu.xlsx` do bazy, czyszczenie bazy |
| `/generator` | uruchomienie generatora z limitem czasu i wagami, postęp i problemy planu |
| `/plan` | plan w tabeli lub kalendarzu tygodnia, filtry: rocznik, grupa, prowadzący, sala, dzień, tydzień; eksport xlsx |
| `/plan/edycja` | ręczna edycja planu (przeniesienie zajęć na inny termin lub salę) z kontrolą naruszeń |
| `/harmonogram`, `/harmonogram-prowadzacych` | tygodniowy kalendarz grupy i prowadzącego |
| `/kierunki`, `/prowadzacy` | roczniki i grupy, lista prowadzących |

Uruchomienie lokalne (Node 22 i działający Docker):

```bash
npm ci
npm run db:start    # lokalny Supabase (Postgres + API) z migracjami i danymi z requirements/
npm run db:env      # zapisuje .env.local z adresem i kluczami lokalnej bazy
npm run dev         # http://localhost:3000
```

Plan z `/generator` liczy worker, który bierze zadania z kolejki w bazie. Lokalnie uruchamia się go w drugim
terminalu:

```bash
# Linux / macOS
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres python -m solver.cli worker
# Windows (PowerShell)
$env:DATABASE_URL="postgresql://postgres:postgres@127.0.0.1:54322/postgres"; python -m solver.cli worker
```

Zamiast tego można użyć `docker compose up solver-worker`. W wersji wdrożonej worker działa w GitHub Actions
([`.github/workflows/solver-worker.yml`](.github/workflows/solver-worker.yml)).

## Wdrożenie

- **Produkcja:** aplikacja działa na Vercelu (region `dub1`, Node 22), baza na Supabase (`eu-west-1`). Każdy push do
  `main` to nowe wdrożenie produkcyjne, ale dopiero gdy przejdzie `CI`.
- **Podgląd PR:** Vercel buduje każdy pull request i dodaje do niego adres Preview.
- **Migracje:** trafiają do bazy w chmurze tylko przez workflow `.github/workflows/deploy-db.yml`, uruchamiany po
  scaleniu do `main` zmian w `supabase/migrations/`. Nigdy ręcznie.

Konfigurację, wycofywanie zmian i zasady bezpieczeństwa opisuje [docs/wdrozenie.md](docs/wdrozenie.md).

## Struktura

| Ścieżka | Zawartość |
| --- | --- |
| `generuj.py` | polecenie generowania planu (wywołuje `solver/generuj_plan.py`) |
| `solver/` | model CP-SAT, walidator, miary jakości, eksport HTML, worker kolejki, testy |
| `requirements/` | dane wejściowe (`dane_planu.json`, `dane_planu.xlsx`) i ich opis |
| `wyniki/` | plan dla `dane_planu.json`, eksport i `wyniki.md` |
| `src/` | interfejs: strony (App Router), komponenty, dostęp do danych |
| `supabase/` | schemat bazy (migracje), dane startowe |
| `e2e/` | testy end-to-end (Playwright) |
| `docs/specs/` | specyfikacje kolejnych etapów |

## Zespół

**Studenci zaoczni**: Mateusz Jaworski, Wojciech Jabłoński, Kuba Szczech. Podział pracy opisuje rozdział 7 raportu
([`raport/raport.pdf`](raport/raport.pdf)).
