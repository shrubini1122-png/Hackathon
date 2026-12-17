from pathlib import Path
import pandas as pd

folder = Path(__file__).parent
constant = 0.5          # how much to trust the latest year
trend_constant = 0.3    # how quickly the trend can change
rain_share = 0.6        # assumed share of groundwater refill that comes from rain

# 1. RAINFALL (no trend)
rain = pd.read_excel(folder / "rainfall.xlsx", usecols=[0, 1])
rain.columns = ["year", "rainfall_mm"]
rain = rain.dropna().sort_values("year")
values_rain = rain["rainfall_mm"].tolist()

forecast_rain = values_rain[0]
for actual in values_rain[1:]:
    forecast_rain = constant * actual + (1 - constant) * forecast_rain

# 2. GROUNDWATER DEPTH
ground = pd.read_excel(folder / "groundwater.xlsx", usecols=[0, 1])
ground.columns = ["year", "depth_m"]
ground = ground.dropna().sort_values("year")
values_ground = ground["depth_m"].tolist()

level_ground = values_ground[0]
trend_ground = values_ground[1] - values_ground[0]
for actual in values_ground[1:]:
    old_level = level_ground
    level_ground = constant * actual + (1 - constant) * (level_ground + trend_ground)
    trend_ground = trend_constant * (level_ground - old_level) + (1 - trend_constant) * trend_ground

# 3. AVAILABLE GROUNDWATER
water = pd.read_excel(folder / "Availble_ground_water.xlsx", usecols=[0, 1])
water.columns = ["year", "available_bl"]
water = water.dropna().sort_values("year")
values_water = water["available_bl"].tolist()
last_year = int(water["year"].max())    

level_water = values_water[0]
trend_water = values_water[1] - values_water[0]
for actual in values_water[1:]:
    old_level = level_water
    level_water = constant * actual + (1 - constant) * (level_water + trend_water)
    trend_water = trend_constant * (level_water - old_level) + (1 - trend_constant) * trend_water

# 4. EXTRACTED GROUNDWATER
extracted = pd.read_excel(folder / "extracted_ground_water.xlsx", usecols=[0, 1])
extracted.columns = ["year", "extracted_bl"]
extracted = extracted.dropna().sort_values("year")
values_extracted = extracted["extracted_bl"].tolist()

level_extracted = values_extracted[0]
trend_extracted = values_extracted[1] - values_extracted[0]
for actual in values_extracted[1:]:
    old_level = level_extracted
    level_extracted = constant * actual + (1 - constant) * (level_extracted + trend_extracted)
    trend_extracted = trend_constant * (level_extracted - old_level) + (1 - trend_constant) * trend_extracted

# 5. 3-YEAR FORECAST AND WARNING
print("\n3-YEAR FORECAST")
for n in [1, 2, 3]:
    depth = level_ground + trend_ground * n
    available = level_water + trend_water * n
    pumped = level_extracted + trend_extracted * n
    stage = pumped / available * 100

    if stage > 100:
        status = "OVER-EXPLOITED"
        action = "Stop new borewells and cut pumping now"
    elif stage > 90:
        status = "CRITICAL"
        action = "Limit pumping and bring in water budgets"
    else:
        status = "SAFE"
        action = "Keep monitoring"

    print(f"\n{last_year + n}")
    print(f"  Rainfall:  {forecast_rain:.0f} mm")
    print(f"  Depth:     {depth:.2f} m")
    print(f"  Available: {available:.2f} billion litres")
    print(f"  Extracted: {pumped:.2f} billion litres")
    print(f"  Stage:     {stage:.1f}% -> {status}")
    print(f"  Action:    {action}")

# 6. NEXT YEAR'S AVAILABLE GROUNDWATER, USING THE USER'S RAINFALL
next_year = last_year + 1
normal = level_water + trend_water

rain_change = float(input(f"\nRainfall change in {next_year} in % (example: -20 or 10): "))
new_available = normal * (1 + rain_change / 100 * rain_share)

print(f"\nAvailable groundwater in {next_year}")
print(f"  Normal rainfall: {normal:.2f} billion litres")
print(f"  With {rain_change:+.0f}% rainfall: {new_available:.2f} billion litres")
print(f"  Difference: {new_available - normal:+.2f} billion litres")

# 7. WELL MAP
import webbrowser
import pydeck as pdk

# name, latitude, longitude, then average depth in metres for 2022 to 2026
wells = pd.DataFrame([
    ["Indiranagar",     12.9708, 77.6375,  6.7,  9.2, 12.7, 15.5, 17.8],
    ["Jayanagar",       12.8667, 77.5833,  4.7,  9.1, 10.4,  8.7, 10.3],
    ["Lalbagh",         12.9517, 77.5856,  6.8,  5.9,  5.7,  6.3,  8.1],
    ["Singasandra",     12.8681, 77.6500,  6.4, 21.6, 28.8, 19.9, 16.7],
    ["Thalaghattapura", 12.8694, 77.5389,  4.4,  6.9,  6.4,  6.3,  6.7],
    ["Varathur",        12.9333, 77.7417, 28.0, 30.8, 32.0, 33.1, 38.3],
], columns=["name", "lat", "lon", "d2022", "d2023", "d2024", "d2025", "d2026"])

# Compare 2026 with the average of the 4 years before it
wells["usual"] = wells[["d2022", "d2023", "d2024", "d2025"]].mean(axis=1)
wells["change"] = (wells["d2026"] - wells["usual"]).round(1)

colours = []
statuses = []
for change in wells["change"]:
    if change > 2:
        colours.append([220, 50, 50])      # red
        statuses.append("FALLING FAST")
    elif change > 0:
        colours.append([240, 170, 0])      # yellow
        statuses.append("FALLING")
    else:
        colours.append([40, 160, 80])      # green
        statuses.append("STABLE OR RISING")
wells["colour"] = colours
wells["status"] = statuses
wells["label"] = wells["name"] + "\n" + wells["d2026"].astype(str) + " m"

print("\nWELL STATUS IN 2026")
for _, well in wells.iterrows():
    print(f"  {well['name']}: {well['d2026']} m deep, {well['change']:+.1f} m vs usual -> {well['status']}")

dots = pdk.Layer(
    "ScatterplotLayer", wells, get_position=["lon", "lat"],
    get_fill_color="colour", get_radius=500, radius_min_pixels=10, pickable=True,
)
labels = pdk.Layer(
    "TextLayer", wells, get_position=["lon", "lat"], get_text="label",
    get_size=13, get_color=[30, 30, 30], get_pixel_offset=[0, -28],
)
well_map = pdk.Deck(
    layers=[dots, labels],
    initial_view_state=pdk.ViewState(latitude=12.92, longitude=77.64, zoom=11),
    map_style="light",
    tooltip={"text": "{name}\n{status}\nDepth in 2026: {d2026} m\nChange: {change} m"},
)

map_file = Path(__file__).parent / "well_map.html"
well_map.to_html(str(map_file), open_browser=False)
webbrowser.open(map_file.as_uri())
print(f"\nMap saved as {map_file.name}")