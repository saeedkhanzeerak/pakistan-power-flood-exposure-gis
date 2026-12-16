# Pakistan Power Infrastructure & Riverine Flood-Exposure GIS

A reproducible GeoPandas pipeline that maps all **62 grid-scale power plants (21,455 MW)** in Pakistan from the **WRI Global Power Plant Database** and measures how much of that capacity sits close to the **Indus river system**. Every plant is screened by its distance to the nearest major river channel. The pipeline also runs spatial-pattern statistics and builds a provincial generation profile.

The question matters because Pakistan's 2022 monsoon floods hit Sindh and Balochistan hardest, and asset owners and planners need a first-pass screen of which generation assets lie close to riverine flood hazard.

![Map](outputs/figures/01_power_plants_rivers_map.png)

## Results

| Distance to major river | Thermal MW | Hydro MW | Wind/Solar MW | Total MW | Share |
|---|---:|---:|---:|---:|---:|
| Very high (< 2 km) | 0 | 4,478 | 0 | 4,478 | 20.9% |
| High (2–5 km) | 361 | 1,781 | 0 | 2,142 | 10.0% |
| Moderate (5–15 km) | 2,144 | 1,404 | 498 | 4,046 | 18.9% |
| Low (> 15 km) | 9,776 | 327 | 686 | 10,789 | 50.3% |

- **31% of installed capacity lies within 5 km of a major river.** Hydropower dominates this band, which is expected because it is built on rivers. Its main risk is sediment load and flood surges, not inundation of the site.
- **361 MW of thermal capacity lies within 5 km of the Indus**, at three plants in Sindh (Lakhra coal, Guddu gas, Naudero-I gas). These are the priority sites for a site-level hazard study with a DEM and HAND.
- **Generation is strongly clustered.** The Clark–Evans nearest-neighbour index is R = 0.50 (z = −7.6, p < 0.001), and capacity concentrates along the Punjab–Sindh corridor. The capacity-weighted centre is at 29.98°N, 70.57°E, close to the Punjab–Balochistan–Sindh junction.
- **Punjab** has the most capacity (8,779 MW), followed by **Sindh** (5,094 MW) and **Khyber Pakhtunkhwa** (3,778 MW, mostly hydro).

| Exposure profile | Provincial mix |
|---|---|
| ![](outputs/figures/02_capacity_by_exposure.png) | ![](outputs/figures/03_province_fuel_mix.png) |

## Methods

1. **ETL.** The GPPD CSV is filtered to Pakistan and converted to points (EPSG:4326), then projected to a **Pakistan Lambert Conformal Conic** (standard parallels 27°N and 35°N, central meridian 69°E). Over the country this keeps distance error well below that of a single UTM zone.
2. **Admin cleaning.** FATA is merged into Khyber Pakhtunkhwa to reflect the 2018 merger, and province names are standardised. Plants are joined to provinces with `sjoin_nearest` (10 km tolerance for generalised coastlines). QA: 0 of 62 plants are left unmatched.
3. **Hazard proxy.** Natural Earth 1:10m river centrelines are clipped to Pakistan plus a 25 km buffer. Each plant gets its Euclidean distance to the nearest channel and is placed in one of four exposure classes.
4. **Spatial statistics.** The pipeline computes the capacity-weighted mean centre and the Clark–Evans nearest-neighbour test (observed versus expected mean NN distance under complete spatial randomness, using the national area).
5. **Deliverables.** `outputs/pakistan_power_exposure.gpkg` holds three layers (plants, rivers, provinces) and opens directly in ArcGIS Pro or QGIS. The `outputs/tables/` folder holds a plant-level exposure register and pivot tables.

## Limitations and next steps
- GPPD v1.3.0 (2021) does not list every plant in Pakistan's fleet, and some capacities are recorded per unit rather than per complex. Treat the results as a methods demonstrator, and update them with NEPRA or NTDC registers for operational use.
- Distance to a channel is a screening proxy, not a flood model. Next steps are to add Copernicus GLO-30 **HAND**, the **JRC Global Surface Water** maximum extent and the Sentinel-1 2022 flood extent from [pakistan-2022-flood-mapping-gee](https://github.com/saeedkhanzeerak/pakistan-2022-flood-mapping-gee), then run HEC-RAS 2D at the priority sites.

## Reproduce
```bash
pip install -r requirements.txt
python src/download_data.py
python src/exposure_analysis.py
```

---
**Author:** Muhammad Saeed Akhtar, GIS & Remote Sensing Specialist · [GeoVarix Solutions LLC](https://saeedkhanzeerak.github.io) · [GitHub](https://github.com/saeedkhanzeerak)
