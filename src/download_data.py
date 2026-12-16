"""Fetch open inputs into ./data (git-ignored).

- WRI Global Power Plant Database v1.3.0 (CC BY 4.0)
- Natural Earth 1:10m rivers & lake centrelines, Admin-1 provinces; 1:50m Admin-0 (public domain)
"""
from pathlib import Path
import urllib.request

DATA = Path(__file__).resolve().parents[1] / "data"
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
SOURCES = {
    "global_power_plant_database.csv": "https://raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv",
    "ne_10m_rivers_lake_centerlines.geojson": NE + "ne_10m_rivers_lake_centerlines.geojson",
    "ne_10m_admin_1_states_provinces.geojson": NE + "ne_10m_admin_1_states_provinces.geojson",
    "ne_50m_admin_0_countries.geojson": NE + "ne_50m_admin_0_countries.geojson",
}

if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for name, url in SOURCES.items():
        if not (DATA / name).exists():
            print("[get]", name)
            urllib.request.urlretrieve(url, DATA / name)
