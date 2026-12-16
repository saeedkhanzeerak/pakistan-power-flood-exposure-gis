"""Pakistan power-generation assets: spatial structure and riverine flood exposure.

Pipeline
  1. Load WRI GPPD plants for Pakistan -> GeoDataFrame (WGS84) -> project to a
     Pakistan Lambert Conformal Conic (metres) for all distance work.
  2. Clean Natural Earth Admin-1 (merge FATA into Khyber Pakhtunkhwa, 2018 merger;
     standardise names) and spatially join plants -> provinces.
  3. Clip Natural Earth major rivers to Pakistan + 25 km, compute each plant's
     distance to the nearest major river channel and assign an exposure class.
  4. Spatial statistics: capacity-weighted mean centre, Clark-Evans nearest
     neighbour index (clustering test) and province fuel mix.
  5. Export GeoPackage + CSV tables + figures.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"
FIG, TAB = OUT / "figures", OUT / "tables"
for d in (FIG, TAB):
    d.mkdir(parents=True, exist_ok=True)

PK_LCC = "+proj=lcc +lat_1=27 +lat_2=35 +lat_0=30 +lon_0=69 +x_0=0 +y_0=0 +datum=WGS84 +units=m"
EXPOSURE_BINS = [0, 2_000, 5_000, 15_000, np.inf]
EXPOSURE_LABELS = ["Very high (<2 km)", "High (2-5 km)", "Moderate (5-15 km)", "Low (>15 km)"]
PROVINCE_NAMES = {
    "Northern Areas": "Gilgit-Baltistan", "K.P.": "Khyber Pakhtunkhwa",
    "F.A.T.A.": "Khyber Pakhtunkhwa", "Baluchistan": "Balochistan", "Punjab": "Punjab",
    "Sind": "Sindh", "Azad Kashmir": "Azad Jammu & Kashmir", "F.C.T.": "Islamabad CT",
}
FUEL_COLORS = {"Gas": "#f28e2b", "Oil": "#7f3c8d", "Coal": "#3a3a3a", "Hydro": "#1f78b4",
               "Nuclear": "#e15759", "Wind": "#59a14f", "Solar": "#edc948"}
THERMAL = {"Gas", "Oil", "Coal", "Nuclear"}

plt.rcParams.update({"figure.dpi": 150, "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False})


def load_layers():
    pp = pd.read_csv(DATA / "global_power_plant_database.csv", low_memory=False)
    pp = pp[pp.country == "PAK"].copy()
    plants = gpd.GeoDataFrame(
        pp[["gppd_idnr", "name", "capacity_mw", "primary_fuel", "commissioning_year", "owner"]],
        geometry=gpd.points_from_xy(pp.longitude, pp.latitude), crs="EPSG:4326")
    assert plants.geometry.is_valid.all() and not plants.geometry.is_empty.any()

    adm1 = gpd.read_file(DATA / "ne_10m_admin_1_states_provinces.geojson")
    adm1 = adm1[adm1.adm0_a3 == "PAK"].copy()
    adm1["province"] = adm1["name"].map(PROVINCE_NAMES)
    assert adm1.province.notna().all(), "unmapped province name"
    prov = adm1.dissolve(by="province", as_index=False)[["province", "geometry"]]

    rivers = gpd.read_file(DATA / "ne_10m_rivers_lake_centerlines.geojson")
    rivers = rivers[rivers.featurecla.str.contains("River", na=False)]
    return plants.to_crs(PK_LCC), prov.to_crs(PK_LCC), rivers.to_crs(PK_LCC)


def main() -> None:
    plants, prov, rivers = load_layers()
    country = prov.union_all()
    rivers = gpd.clip(rivers, country.buffer(25_000))
    rivers = rivers[rivers.length > 0]

    # 1) Province join (nearest within 10 km catches coastal/border points on generalised coasts)
    plants = gpd.sjoin_nearest(plants, prov, how="left", max_distance=10_000).drop(columns="index_right")
    print(f"[QA] plants without province: {plants.province.isna().sum()} of {len(plants)}")

    # 2) Distance to nearest major river + exposure class
    river_union = rivers.union_all()
    plants["dist_river_km"] = plants.geometry.distance(river_union) / 1000
    plants["exposure"] = pd.cut(plants.dist_river_km * 1000, EXPOSURE_BINS,
                                labels=EXPOSURE_LABELS, right=False)
    plants["group"] = np.where(plants.primary_fuel.isin(THERMAL), "Thermal",
                               np.where(plants.primary_fuel == "Hydro", "Hydro", "Wind/Solar"))
    nearest = gpd.sjoin_nearest(plants[["gppd_idnr", "geometry"]], rivers[["name", "geometry"]],
                                how="left").drop_duplicates("gppd_idnr")
    plants["nearest_river"] = plants.gppd_idnr.map(nearest.set_index("gppd_idnr")["name"])

    # 3) Spatial statistics
    w = plants.capacity_mw
    centre = gpd.GeoSeries.from_xy([np.average(plants.geometry.x, weights=w)],
                                   [np.average(plants.geometry.y, weights=w)], crs=PK_LCC)
    centre_ll = centre.to_crs(4326).iloc[0]
    xy = np.column_stack([plants.geometry.x, plants.geometry.y])
    d = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(d, np.inf)
    nn_obs = d.min(axis=1).mean()
    area, n = country.area, len(plants)
    nn_exp = 0.5 / np.sqrt(n / area)
    se = 0.26136 / np.sqrt(n ** 2 / area)
    R, z = nn_obs / nn_exp, (nn_obs - nn_exp) / se

    # 4) Tables
    by_exp = (plants.pivot_table(index="exposure", columns="group", values="capacity_mw",
                                 aggfunc="sum", fill_value=0, observed=False))
    by_exp["Total MW"] = by_exp.sum(axis=1)
    by_exp["Share %"] = (100 * by_exp["Total MW"] / by_exp["Total MW"].sum()).round(1)
    by_prov = plants.pivot_table(index="province", columns="primary_fuel", values="capacity_mw",
                                 aggfunc="sum", fill_value=0)
    by_prov["Total MW"] = by_prov.sum(axis=1)
    by_prov = by_prov.sort_values("Total MW", ascending=False)
    thermal_hi = plants[(plants.group == "Thermal") & (plants.dist_river_km < 5)]
    by_exp.to_csv(TAB / "capacity_by_exposure_class.csv")
    by_prov.to_csv(TAB / "capacity_by_province_fuel.csv")
    cols = ["name", "primary_fuel", "capacity_mw", "province", "nearest_river",
            "dist_river_km", "exposure", "commissioning_year"]
    plants.sort_values("dist_river_km")[cols].round({"dist_river_km": 2}).to_csv(
        TAB / "plant_exposure_register.csv", index=False)
    plants.to_crs(4326).to_file(OUT / "pakistan_power_exposure.gpkg", layer="plants", driver="GPKG")
    rivers.to_crs(4326)[["name", "geometry"]].to_file(OUT / "pakistan_power_exposure.gpkg",
                                                      layer="major_rivers", driver="GPKG")
    prov.to_crs(4326).to_file(OUT / "pakistan_power_exposure.gpkg", layer="provinces", driver="GPKG")

    # 5) Figures
    fig, ax = plt.subplots(figsize=(7.5, 8))
    prov.plot(ax=ax, color="#f4f1ea", edgecolor="#9a9a9a", linewidth=0.6)
    rivers.plot(ax=ax, color="#6baed6", linewidth=1.1)
    for fuel, g in plants.groupby("primary_fuel"):
        g.plot(ax=ax, color=FUEL_COLORS[fuel], markersize=np.sqrt(g.capacity_mw) * 6,
               alpha=0.85, edgecolor="white", linewidth=0.5, zorder=3)
    centre.plot(ax=ax, marker="*", color="red", markersize=180, zorder=4)
    label_shift = {"Khyber Pakhtunkhwa": (-120_000, -60_000), "Azad Jammu & Kashmir": (150_000, 40_000)}
    for _, r in prov[prov.province != "Islamabad CT"].iterrows():
        p = r.geometry.representative_point()
        dx, dy = label_shift.get(r.province, (0, 0))
        ax.annotate(r.province, (p.x + dx, p.y + dy), fontsize=7, color="#666666", ha="center")
    handles = [Line2D([], [], marker="o", ls="", color=c, label=f, markersize=7)
               for f, c in FUEL_COLORS.items() if f in set(plants.primary_fuel)]
    handles += [Line2D([], [], color="#6baed6", label="Major river"),
                Line2D([], [], marker="*", ls="", color="red", markersize=10,
                       label="Capacity-weighted centre")]
    ax.legend(handles=handles, loc="lower right", frameon=False, title="Symbol area ∝ MW")
    ax.set_axis_off()
    ax.set_title(f"Pakistan: {n} grid-scale power plants, {plants.capacity_mw.sum():,.0f} MW",
                 loc="left", fontweight="bold")
    ax.text(0, -0.02, "Data: WRI Global Power Plant Database v1.3.0, Natural Earth. "
            "CRS: Lambert Conformal Conic (27°N/35°N, 69°E).", transform=ax.transAxes,
            fontsize=6, color="#555555", va="top")
    fig.savefig(FIG / "01_power_plants_rivers_map.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.4))
    stack = by_exp[[c for c in ["Thermal", "Hydro", "Wind/Solar"] if c in by_exp]]
    left = np.zeros(len(stack))
    for col, c in zip(stack.columns, ["#d95f02", "#1f78b4", "#66a61e"]):
        ax.barh(stack.index.astype(str), stack[col], left=left, color=c, label=col)
        left += stack[col].values
    for i, (tot, sh) in enumerate(zip(by_exp["Total MW"], by_exp["Share %"])):
        ax.text(tot + 150, i, f"{tot:,.0f} MW ({sh}%)", va="center", fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Installed capacity (MW)")
    ax.set_xlim(0, by_exp["Total MW"].max() * 1.3)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    ax.set_title("Capacity by distance to the nearest major river channel", loc="left",
                 fontweight="bold")
    fig.savefig(FIG / "02_capacity_by_exposure.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.4))
    fuels = [f for f in FUEL_COLORS if f in by_prov.columns]
    by_prov[fuels].plot.bar(stacked=True, ax=ax, color=[FUEL_COLORS[f] for f in fuels], width=0.7)
    ax.set_ylabel("MW")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=0)
    ax.legend(frameon=False, ncol=4, fontsize=7)
    ax.set_title("Generation mix by province", loc="left", fontweight="bold")
    fig.savefig(FIG / "03_province_fuel_mix.png", bbox_inches="tight")
    plt.close(fig)

    # Console summary (copied into README)
    print(f"Plants: {n} | Capacity: {plants.capacity_mw.sum():,.0f} MW")
    print(f"Capacity-weighted centre: {centre_ll.y:.3f}N, {centre_ll.x:.3f}E")
    print(f"Clark-Evans R = {R:.3f}, z = {z:.2f}  (R<1 clustered)")
    print(by_exp.to_string())
    print(by_prov[["Total MW"]].to_string())
    print(f"Thermal capacity within 5 km of a major river: {thermal_hi.capacity_mw.sum():,.0f} MW "
          f"across {len(thermal_hi)} plants")
    print(thermal_hi.sort_values("capacity_mw", ascending=False)[cols].head(10).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
