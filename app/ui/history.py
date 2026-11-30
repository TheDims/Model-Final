# -*- coding: utf-8 -*-
"""
History (verleden: opwek per dag of per week)
=============================================
Opwek in het verleden = berekend met het weer zoals het was,
of gemeten, als de gebruiker die op My Usage heeft ingevuld.
"""
import pandas as pd
import streamlit as st

from appcore.i18n import day_month
from .style import t, html, energy, header, ICON, lang, unit_name
from .data import bundle, year, measured
from .charts import day_bars


def _past_daily(B):
    """Tabel met kolom kWh per dag, van 1 januari tot gisteren (gemeten waar ingevuld)."""
    with st.spinner(t("loading_year")):
        y = year(*B["key"])
    daily = pd.DataFrame({"kWh": (y.pred_kW * 0.25).groupby(y.DATE_TIME.dt.date).sum()})
    for day, v in measured(B["readings"], "solar").items():
        if day in daily.index and day < B["today"]:
            daily.loc[day, "kWh"] = v
    return daily


def _weekly(daily):
    """Weken van maandag t/m zondag; de index is de maandag van die week."""
    w = daily.copy()
    w.index = pd.to_datetime(w.index)
    w = w.resample("W-MON", closed="left", label="left").sum()
    w.index = w.index.date
    return w


def render():
    B = bundle()
    today = B["today"]
    header(t("history_title"), t("history_sub"),
           ICON["bars"].replace('width="40" height="40"', 'width="58" height="58"'),
           B["place"], today, B["cur"])
    daily = _past_daily(B)
    if daily.empty:
        return

    # laatst gekozen tab onthouden (opnieuw klikken op dezelfde tab laat de keuze niet los)
    if st.session_state.get("history_view") is None:
        st.session_state["history_view"] = st.session_state.get("_last_history_view", "daily")
    view = st.session_state["history_view"]
    st.session_state["_last_history_view"] = view
    st.segmented_control("period", ["daily", "weekly"], key="history_view",
                         label_visibility="collapsed", format_func=lambda v: t("history_" + v))

    if view == "daily":
        shown = daily.tail(30)
        fmt = None
    else:
        shown = _weekly(daily).tail(12)
        fmt = lambda ts: day_month(ts, lang())      # noqa: E731
    span = daily[daily.index >= shown.index[0]]
    first, last = pd.Timestamp(span.index[0]), pd.Timestamp(span.index[-1])

    c1, c2 = st.columns(2, gap="medium")
    html(f'<div class="card"><div class="label">{t("history_total")}</div>'
         f'<div class="mid">{energy(span.kWh.sum())}</div>'
         f'<div class="small">{day_month(first, lang())} – {day_month(last, lang())} {last.year}</div></div>', c1)
    html(f'<div class="card"><div class="label">{t("history_avg")}</div>'
         f'<div class="mid">{energy(span.kWh.mean())}</div></div>', c2)

    with st.container(key="panel_history"):
        meas = set(measured(B["readings"], "solar").index) if view == "daily" else None
        day_bars(shown, today, height=320, fmt=fmt, measured_days=meas,
                 title=t("history_per_week", u=unit_name()) if view == "weekly" else None)
    st.caption(t("history_note"))
    if view == "weekly" and (last - pd.Timestamp(shown.index[-1])).days < 6:
        st.caption(t("history_partial"))