"""Czytelny eksport planu: jeden plik HTML z widokami dla roczników, prowadzących i sal, oraz wykres kosztu w SVG.

Nie potrzebuje bazy ani internetu: wszystko bierze z danych wejściowych i planu, style są w pliku.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from html import escape

from .data import DNI, LICZBA_SLOTOW, Dane, Zajecia
from .validator import Przydzial

NAZWY_DNI = {1: "Poniedziałek", 2: "Wtorek", 3: "Środa", 4: "Czwartek", 5: "Piątek"}


def godziny_slotu(slot: int) -> tuple[str, str]:
    """Slot 1 = 8:15–9:00, kolejne co godzinę (45 minut zajęć i 15 minut przerwy)."""
    start = 8 * 60 + 15 + (slot - 1) * 60
    koniec = start + 45
    return f"{start // 60}:{start % 60:02d}", f"{koniec // 60}:{koniec % 60:02d}"


def _zakresy(tygodnie: Iterable[int], krok: int = 1) -> str:
    t = sorted(tygodnie)
    if not t:
        return "—"
    czesci, od, do = [], t[0], t[0]
    for w in t[1:]:
        if w == do + krok:
            do = w
        else:
            czesci.append((od, do))
            od = do = w
    czesci.append((od, do))
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in czesci)


def opis_tygodni(z: Zajecia, tygodnie: tuple[int, ...]) -> str:
    if z.czestotliwosc == "co_2_tygodnie" and tygodnie:
        rodzaj = "parzyste" if tygodnie[0] % 2 == 0 else "nieparzyste"
        return f"tyg. {rodzaj}: {_zakresy(tygodnie, 2)}"
    return f"tyg. {_zakresy(tygodnie)}"


STYL = """
body { font: 14px/1.4 system-ui, sans-serif; margin: 0; color: #1d2433; background: #f6f7f9; }
header { background: #1d2433; color: #fff; padding: 16px 24px; }
header h1 { margin: 0 0 4px; font-size: 20px; }
header a { color: #9cc3ff; margin-right: 16px; }
main { padding: 16px 24px; }
h2 { margin-top: 32px; border-bottom: 2px solid #1d2433; }
h3 { margin: 24px 0 8px; }
.spis a { display: inline-block; margin: 0 10px 6px 0; }
table.plan { border-collapse: collapse; width: 100%; table-layout: fixed; background: #fff; }
table.plan th, table.plan td { border: 1px solid #d5d9e0; padding: 4px; vertical-align: top; }
table.plan th { background: #eef1f5; }
table.plan th.slot { width: 92px; font-weight: normal; font-size: 12px; }
.zaj { background: #e3eefc; border-left: 3px solid #2f6fdb; padding: 3px 5px; margin-bottom: 3px; font-size: 12px; }
.zaj b { font-size: 13px; }
.top { font-size: 12px; }
@media print { header a, .spis, .top { display: none; } section { break-before: page; } }
"""


def _karta(p: Przydzial, z: Zajecia) -> str:
    koniec = p.slot + z.sloty - 1
    od, _ = godziny_slotu(p.slot)
    _, do = godziny_slotu(koniec)
    return (
        f'<div class="zaj"><b>{escape(z.przedmiot)}</b> ({escape(z.forma)})<br>'
        f"{od}–{do} · sala {escape(p.sala)}<br>"
        f"{escape(', '.join(z.grupy))} · {escape(', '.join(z.prowadzacy))}<br>"
        f"{escape(opis_tygodni(z, p.tygodnie))} · {escape(z.id)}</div>"
    )


def _siatka(wpisy: list[tuple[Przydzial, Zajecia]]) -> str:
    """Tabela dzień × slot; zajęcia są w wierszu swojego slotu startowego."""
    komorki: dict[tuple[int, int], list[str]] = defaultdict(list)
    for p, z in sorted(wpisy, key=lambda pz: (pz[0].dzien, pz[0].slot, pz[1].id)):
        komorki[(p.dzien, p.slot)].append(_karta(p, z))
    wiersze = ["<tr><th class='slot'>slot</th>" + "".join(f"<th>{NAZWY_DNI[d]}</th>" for d in DNI) + "</tr>"]
    for s in range(1, LICZBA_SLOTOW + 1):
        od, do = godziny_slotu(s)
        wiersze.append(
            f"<tr><th class='slot'>{s}<br>{od}–{do}</th>"
            + "".join(f"<td>{''.join(komorki.get((d, s), []))}</td>" for d in DNI)
            + "</tr>"
        )
    return "<table class='plan'>" + "".join(wiersze) + "</table>"


def _widok(
    tytul: str,
    kotwica: str,
    klucze: list[str],
    nazwa: Callable[[str], str],
    wybierz: Callable[[str], list[tuple[Przydzial, Zajecia]]],
) -> str:
    # Kotwice z numerem, nie z nazwą: identyfikatory ze spacjami czy znakami spoza ASCII psułyby linki.
    spis = " ".join(f'<a href="#{kotwica}-{i}">{escape(k)}</a>' for i, k in enumerate(klucze))
    sekcje = []
    for i, k in enumerate(klucze):
        wpisy = wybierz(k)
        sekcje.append(
            f'<section id="{kotwica}-{i}"><h3>{escape(nazwa(k))} '
            f'<span class="top">({len(wpisy)} zajęć · <a href="#">do góry</a>)</span></h3>{_siatka(wpisy)}</section>'
        )
    return f'<h2 id="{kotwica}">{tytul}</h2><p class="spis">{spis}</p>' + "".join(sekcje)


def html_planu(dane: Dane, plan: list[Przydzial], tytul: str = "Plan zajęć") -> str:
    wpisy = [(p, dane.zajecia[p.zajecia_id]) for p in plan if p.zajecia_id in dane.zajecia]
    roczniki = sorted({z.rocznik for _, z in wpisy})
    prowadzacy = sorted({prow for _, z in wpisy for prow in z.prowadzacy})
    sale = sorted({p.sala for p, _ in wpisy})
    tresc = (
        _widok("Roczniki", "rocznik", roczniki, lambda r: f"Rocznik {r}", lambda r: [w for w in wpisy if w[1].rocznik == r])
        + _widok(
            "Prowadzący", "prowadzacy", prowadzacy, lambda p: f"Prowadzący {p}",
            lambda p: [w for w in wpisy if p in w[1].prowadzacy],
        )
        + _widok(
            "Sale", "sala", sale,
            lambda s: f"Sala {s} ({dane.sale[s].typ}, {dane.sale[s].pojemnosc or '?'} miejsc)" if s in dane.sale else s,
            lambda s: [w for w in wpisy if w[0].sala == s],
        )
    )
    return (
        "<!DOCTYPE html><html lang='pl'><head><meta charset='utf-8'>"
        f"<title>{escape(tytul)}</title><style>{STYL}</style></head><body>"
        f"<header><h1>{escape(tytul)}</h1>{len(wpisy)} zajęć. Zajęcia stoją w wierszu slotu, w którym się zaczynają. "
        "<br><a href='#rocznik'>Roczniki</a><a href='#prowadzacy'>Prowadzący</a><a href='#sala'>Sale</a></header>"
        f"<main>{tresc}</main></body></html>"
    )


def svg_kosztu(punkty: list[tuple[float, int, int | None]], szer: int = 760, wys: int = 380) -> str:
    """Wykres schodkowy funkcji celu modelu (i dolnej granicy) od czasu działania programu.

    punkty: (sekunda, wartość funkcji celu, dolna granica), tak jak zgłasza je solver w etapie optymalizacji."""
    lewy, prawy, gora, dol = 70, 20, 30, 50
    if not punkty:
        return (
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{szer}' height='{wys}'>"
            "<text x='20' y='40'>Brak rozwiązań w etapie optymalizacji.</text></svg>"
        )
    t_max = max(max(p[0] for p in punkty), 1.0)
    wartosci = [p[1] for p in punkty] + [p[2] for p in punkty if p[2] is not None]
    k_max, k_min = max(wartosci), min(min(wartosci), 0)
    zakres = max(k_max - k_min, 1)

    def x(t: float) -> float:
        return lewy + (szer - lewy - prawy) * t / t_max

    def y(k: float) -> float:
        return gora + (wys - gora - dol) * (1 - (k - k_min) / zakres)

    def schodki(seria: list[tuple[float, float]]) -> str:
        pkt = [f"{x(seria[0][0]):.1f},{y(seria[0][1]):.1f}"]
        for (_, k0), (t1, k1) in zip(seria, seria[1:]):
            pkt += [f"{x(t1):.1f},{y(k0):.1f}", f"{x(t1):.1f},{y(k1):.1f}"]
        pkt.append(f"{x(t_max):.1f},{y(seria[-1][1]):.1f}")
        return " ".join(pkt)

    kara = [(t, k) for t, k, _ in punkty]
    granica = [(t, g) for t, _, g in punkty if g is not None]
    osie = []
    for i in range(6):
        k = k_min + zakres * i / 5
        osie.append(
            f"<line x1='{lewy}' x2='{szer - prawy}' y1='{y(k):.1f}' y2='{y(k):.1f}' stroke='#e3e6eb'/>"
            f"<text x='{lewy - 6}' y='{y(k) + 4:.1f}' text-anchor='end'>{round(k)}</text>"
        )
        t = t_max * i / 5
        osie.append(f"<text x='{x(t):.1f}' y='{wys - dol + 18}' text-anchor='middle'>{t:.0f}</text>")
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{szer}' height='{wys}' font-family='sans-serif' font-size='12'>"
        "<rect width='100%' height='100%' fill='#fff'/>" + "".join(osie)
        + f"<polyline fill='none' stroke='#2f6fdb' stroke-width='2' points='{schodki(kara)}'/>"
        + (f"<polyline fill='none' stroke='#999' stroke-dasharray='4 3' points='{schodki(granica)}'/>" if granica else "")
        + f"<text x='{lewy}' y='18' font-weight='bold'>Funkcja celu modelu CP-SAT w czasie działania</text>"
        f"<text x='{(szer + lewy) / 2}' y='{wys - 10}' text-anchor='middle'>czas od uruchomienia [s]</text>"
        f"<text x='{szer - prawy}' y='18' text-anchor='end' fill='#2f6fdb'>funkcja celu</text>"
        f"<text x='{szer - prawy - 90}' y='18' text-anchor='end' fill='#999'>dolna granica</text>"
        "</svg>"
    )
