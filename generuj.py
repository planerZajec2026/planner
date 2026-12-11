"""Generator planu zajęć: python generuj.py --dane DANE.json --wynik PLAN.json --limit 1800

Cała logika jest w pakiecie `solver` (solver/generuj_plan.py); opis w README, rozdział „Uruchomienie systemu”.
"""

import sys

from solver.generuj_plan import main

if __name__ == "__main__":
    sys.exit(main())
