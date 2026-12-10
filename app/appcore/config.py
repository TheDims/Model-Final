# -*- coding: utf-8 -*-
"""Paden en instellingen van de app (overgenomen uit V5 solarhome/config.py; alleen wat de app gebruikt).
Model, natuurkunde en weer staan in solarcore/ (solarcore/config.py: APP_MODEL_FILE)."""
import os
from pathlib import Path

from solarcore.config import MODELS, APP_MODEL_FILE, APP_MODEL_INFO, TZ   # noqa: F401  (één bron van waarheid)

APP = Path(__file__).resolve().parent.parent
# profiel en ingevulde opwek van de gebruiker (lokaal, NIET in git: GDPR); de test gebruikt een tijdelijke map
USER = Path(os.environ.get("SOLARHOME_USER_DIR", APP / "gebruiker"))
MODEL_FILE = APP_MODEL_FILE
MODEL_INFO = APP_MODEL_INFO
RULES_FILE = MODELS / "meldingsregels.json"
PROFILE_FILE = USER / "profiel.json"
PANELS_FILE = USER / "mijn_panelen.json"

# TASK 10 (decision #76): shared neighbour table for new users. Per user ONLY the rounded location (~1 km) and the
# level factor f of the last 4 weeks, never production. Missing file = no neighbours = f = 1, as before.
COMMUNITY_FILE = Path(os.environ.get("SOLARHOME_COMMUNITY_FILE", MODELS / "community_f.csv"))
NEIGHBOURS_K = 3                 # mean of the 3 nearest users (UK test: 3, 5 and 10 give the same result)
NEIGHBOURS_MAX_KM = 300.0        # further away is not a neighbour (UK test: 3 nearest at 13-101 km)

INDIA = dict(lat=(6.0, 37.5), lon=(68.0, 97.5))          # ruwe grenzen: de app werkt alleen in India (IST)
