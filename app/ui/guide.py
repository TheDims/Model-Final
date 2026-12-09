# -*- coding: utf-8 -*-
"""
User guide: de handleiding (app/user_guide.html) in de app laten zien
=====================================================================
Eén los HTML-bestand met alle plaatjes erin, zodat het ook zonder internet werkt.
Dezelfde handleiding staat op de wiki (Deliverables) en in MS Teams.
"""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from .style import t

GUIDE = Path(__file__).resolve().parent.parent / "user_guide.html"
# In een Streamlit-kader (srcdoc) wijst "#forecast" naar de app zelf en laadt de hele app opnieuw.
# Dit scriptje scrolt daarom zelf naar het kopje en opent externe links in een nieuw tabblad.
LINK_FIX = """<script>
document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (!a) return;
  const h = a.getAttribute('href');
  if (h.startsWith('#')) {
    e.preventDefault();
    const el = document.getElementById(h.slice(1));
    if (el) el.scrollIntoView({behavior: 'smooth'});
  } else if (/^https?:/.test(h)) {
    a.target = '_blank'; a.rel = 'noopener';
  }
});
</script>"""


def render():
    """Handleiding tonen, met een knop om hem te downloaden."""
    if not GUIDE.exists():
        st.error(t("guide_missing"))
        return
    page = GUIDE.read_text(encoding="utf-8")
    a, b = st.columns([3, 1], vertical_alignment="center")
    a.markdown(f"#### {t('guide_title')}")
    b.download_button(t("guide_download"), page, file_name="SolarHome Forecast User Guide.html",
                      mime="text/html", width="stretch")
    components.html(page.replace("</body>", LINK_FIX + "</body>"), height=900, scrolling=True)
