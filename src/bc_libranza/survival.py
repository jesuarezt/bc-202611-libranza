"""Supervivencia discreta por MOB: hazard, Kaplan-Meier y mora acumulada (curvas S).

Un crédito "muere" en el primer MOB en que cumple el evento (p. ej. entrar a 90+). Si nunca
lo cumple, queda censurado en su último MOB observado: sigue en riesgo hasta ese mes y sale
sin contar como evento. Así las cosechas jóvenes no parecen mejores por falta de tiempo.
"""

import pandas as pd


def durations(panel: pd.DataFrame, loan: str, mob: str, event: str) -> pd.DataFrame:
    """Por crédito: MOB del primer evento, o último MOB observado si está censurado."""
    ordered = panel.sort_values([loan, mob])
    first_event = ordered[ordered[event].astype(bool)].groupby(loan)[mob].min()
    last_seen = ordered.groupby(loan)[mob].max()
    out = pd.DataFrame({"duration": last_seen, "event": False})
    out.loc[first_event.index, "duration"] = first_event
    out.loc[first_event.index, "event"] = True
    return out.reset_index()


def life_table(duration: pd.Series, event: pd.Series) -> pd.DataFrame:
    """Tabla de vida: en riesgo, eventos, hazard(t), supervivencia KM y mora acumulada 1 − S(t).

    hazard(t) = eventos en t ÷ créditos aún en riesgo al inicio de t.
    """
    df = pd.DataFrame({"t": duration.astype(int), "e": event.astype(bool)})
    times = range(int(df["t"].min()), int(df["t"].max()) + 1)
    rows, survival = [], 1.0
    for t in times:
        at_risk = int((df["t"] >= t).sum())
        events = int(((df["t"] == t) & df["e"]).sum())
        hazard = events / at_risk if at_risk else 0.0
        survival *= 1 - hazard
        rows.append(
            {
                "t": t,
                "at_risk": at_risk,
                "events": events,
                "censored": int(((df["t"] == t) & ~df["e"]).sum()),
                "hazard": hazard,
                "survival": survival,
                "cumulative_default": 1 - survival,
            }
        )
    return pd.DataFrame(rows)
