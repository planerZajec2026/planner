# Porównanie ustawień generatora

Limit czasu 300 s na uruchomienie. Wartości: średnia (min–max) z powtórzeń o różnych ziarnach.
Kara wg walidatora (wyniki.md); dolna granica dotyczy funkcji celu modelu CP-SAT, liczonej trochę inaczej.
Kary z różnymi wagami nie są porównywalne, wspólne miary jakości tak.

| Ustawienie | Powtórzenia | Naruszenia | Kara | Dolna granica | Czas [s] | okienka stud. | okienka prow. | po 17:00 | przed 9:00 | przeciąż. dni | niespeł. pref. | wykorz. sal % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8-watkow | 3 | 0 | 4710.0 (4494–4818) | 2743 | 285.4 | 23.7 (17–33) | 11.0 (5–15) | 14.3 (12–17) | 9.3 (8–12) | 3.0 (1–6) | 16.0 (14–18) | 83.4 (83.1–83.6) |
| 1-watek | 3 | 0 | 11199.3 (9094–13948) | 2633 | 285.1 | 139.7 (115–178) | 47.0 (27–74) | 26.7 (26–28) | 24.3 (16–32) | 5.0 (4–6) | 13.3 (12–15) | 81.3 (80–82.1) |
| okienka-x3 | 3 | 0 | 5663.0 (4868–6579) | 2743 | 285.4 | 19.3 (11–35) | 2.7 (2–3) | 18.0 (15–21) | 5.3 (4–7) | 0.3 (0–1) | 17.7 (16–21) | 82.9 (82.3–83.5) |

Ustawienia (argumenty `generuj.py`):

- `8-watkow`: `--workers 8`
- `1-watek`: `--workers 1`
- `okienka-x3`: `--workers 8 --waga okienka_studentow=9 --waga okienka_prowadzacych=6`
