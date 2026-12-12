# Porównanie ustawień generatora

Limit czasu 300 s na uruchomienie. Wartości: średnia (min–max) z powtórzeń o różnych ziarnach.
Kara wg walidatora (wyniki.md); dolna granica dotyczy funkcji celu modelu CP-SAT, liczonej trochę inaczej.
Kary z różnymi wagami nie są porównywalne, wspólne miary jakości tak.

| Ustawienie | Powtórzenia | Naruszenia | Kara | Dolna granica | Czas [s] | okienka stud. | okienka prow. | po 17:00 | przed 9:00 | przeciąż. dni | niespeł. pref. | wykorz. sal % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8-watkow | 3 | 0 | 4251.7 (4084–4350) | 2819 | 285.2 (285.1–285.2) | 20.7 (10–37) | 4.3 (2–7) | 15.0 (8–25) | 9.0 (7–12) | 1.0 (0–2) | 16.7 (16–18) | 83.4 (83.1–83.8) |
| 1-watek | 3 | 0 | 11856.0 (9450–14590) | 2709 | 285.1 (285–285.1) | 156.3 (80–240) | 48.0 (29–76) | 35.3 (31–43) | 25.3 (20–28) | 5.0 (3–8) | 17.7 (16–20) | 78.6 (75.8–80.2) |
| okienka-x3 | 3 | 0 | 5632.3 (5144–6072) | 2819 | 285.2 | 16 | 4.0 (0–12) | 15.7 (9–20) | 6.7 (4–8) | 0 | 16.7 (15–19) | 83.3 (83–83.6) |

Ustawienia (argumenty `generuj.py`):

- `8-watkow`: `--workers 8`
- `1-watek`: `--workers 1`
- `okienka-x3`: `--workers 8 --waga okienka_studentow=9 --waga okienka_prowadzacych=6`
