from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

# SETTINGS
FOLDER = Path(__file__).parent
CONSTANT = 0.5          # how much to trust the latest year
TREND_CONSTANT = 0.3    # how quickly the trend can change
YEARS_AHEAD = 3
SAFE_LIMIT = 70         # % of available water that is safe to use
ROOF_SIZE = 300         # assumed roof size in square metres
ROOF_SHARE = 0.8        # share of roof rain that is collected

# Colours used for warnings and wells
RED = "#C93636"
YELLOW = "#B87500"
GREEN = "#238650"


# READ ONE EXCEL FILE
def read_file(filename):
    table = pd.read_excel(FOLDER / filename, usecols=[0, 1])
    table.columns = ["year", "value"]
    table = table.dropna().sort_values("year")
    table["year"] = table["year"].astype(int)
    return table


# FORECASTS
def forecast_flat(values):
    """Simple exponential smoothing (no trend)."""
    level = values[0]
    for actual in values[1:]:
        level = CONSTANT * actual + (1 - CONSTANT) * level
    return [level] * YEARS_AHEAD


def forecast_trend(values):
    """Holt's method: level + trend."""
    level = values[0]
    trend = values[1] - values[0]
    for actual in values[1:]:
        old_level = level
        level = CONSTANT * actual + (1 - CONSTANT) * (level + trend)
        trend = TREND_CONSTANT * (level - old_level) + (1 - TREND_CONSTANT) * trend
    return [level + trend * n for n in range(1, YEARS_AHEAD + 1)]


# WARNING: status, advice and colour
def get_warning(usage):
    if usage > 100:
        return "OVER-EXPLOITED", "Stop new borewells and cut pumping now", RED
    if usage > 90:
        return "CRITICAL", "Limit pumping and bring in water budgets", RED
    if usage > SAFE_LIMIT:
        return "SEMI-CRITICAL", "Increase rainwater harvesting and reduce use", YELLOW
    return "SAFE", "Keep monitoring", GREEN


# CHART: solid line for the past, dashed line for the forecast
def show_chart(table, forecast, unit):
    last = table.iloc[-1]
    past = table.assign(Line="Past")
    future = pd.DataFrame({
        "year": [int(last["year"]) + n for n in range(YEARS_AHEAD + 1)],
        "value": [last["value"], *forecast],    # start at the last real value
        "Line": "Forecast",
    })
    chart = alt.Chart(pd.concat([past, future])).mark_line(point=True).encode(
        x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("value:Q", title=unit),
        color=alt.Color("Line:N", title=None, sort=["Past", "Forecast"],
                        scale=alt.Scale(domain=["Past", "Forecast"], range=["#2E9BD6", "#E58A2B"]),
                        legend=alt.Legend(orient="top")),
        strokeDash=alt.StrokeDash("Line:N", title=None, sort=["Past", "Forecast"]),
        tooltip=[
            alt.Tooltip("year:O", title="Year"),
            alt.Tooltip("value:Q", title=unit, format=",.1f"),
            alt.Tooltip("Line:N", title="Type"),
        ],
    )
    st.altair_chart(chart)


# LOAD DATA
st.set_page_config(page_title="Groundwater Early Warning", layout="wide")

try:
    rain = read_file("rainfall.xlsx")
    ground = read_file("groundwater.xlsx")
    water = read_file("Availble_ground_water.xlsx")
    extracted = read_file("extracted_ground_water.xlsx")
except FileNotFoundError as error:
    st.error(f"File not found: {Path(error.filename).name}. "
             "Put it in the same folder as app.py.")
    st.stop()

rain_forecast = forecast_flat(rain["value"].tolist())
ground_forecast = forecast_trend(ground["value"].tolist())
water_forecast = forecast_trend(water["value"].tolist())
extracted_forecast = forecast_trend(extracted["value"].tolist())

last_year = int(water["year"].max())
future_years = [last_year + n for n in range(1, YEARS_AHEAD + 1)]


# SIDEBAR
st.sidebar.header("Choose a year")
year = st.sidebar.selectbox("Forecast year", future_years)

st.sidebar.header("Try a solution")
cut = st.sidebar.slider("Reduce pumping by (%)", 0, 50, 0, step=5)
homes = st.sidebar.slider("Homes collecting rainwater", 0, 1_000_000, 0, step=50_000)


# APPLY THE SOLUTIONS
# 1 mm of rain on 1 square metre is 1 litre; divide by 1 billion for billion litres
collected = [homes * ROOF_SIZE * mm * ROOF_SHARE / 1_000_000_000 for mm in rain_forecast]
after_cut = [value * (1 - cut / 100) for value in extracted_forecast]
pumped = [max(0, value - saved) for value, saved in zip(after_cut, collected)]
usage = [used / available * 100 for used, available in zip(pumped, water_forecast)]


# Slightly smaller numbers, so they fit in their boxes
st.markdown("<style>[data-testid='stMetricValue'] {font-size: 1.5rem}</style>",
            unsafe_allow_html=True)

# HEADER
st.title("💧 Groundwater Early Warning")
st.write("Bengaluru groundwater forecast for the next 3 years, with warnings before it runs short.")

if len({int(table["year"].max()) for table in (rain, ground, water, extracted)}) > 1:
    st.warning("Your files end in different years, so the results may not line up.")


# CHARTS
st.subheader("Past and forecast")
tabs = st.tabs(["Extracted", "Available", "Water depth", "Rainfall"])
with tabs[0]:
    show_chart(extracted, pumped, "Billion litres")
with tabs[1]:
    show_chart(water, water_forecast, "Billion litres")
with tabs[2]:
    show_chart(ground, ground_forecast, "Metres below ground")
with tabs[3]:
    show_chart(rain, rain_forecast, "Rainfall (mm)")


# WARNING CARD
i = future_years.index(year)
status, action, colour = get_warning(usage[i])
bar_width = min(usage[i], 200) / 2    # the bar runs from 0% to 200%

st.markdown(f"""
<div style="background:{colour}; color:white; border-radius:14px; padding:22px 26px; margin-bottom:10px">
  <div style="font-size:15px">Status in {year}</div>
  <div style="font-size:32px; font-weight:700; line-height:1.3">{status}</div>
  <div style="font-size:17px">{usage[i]:.1f}% of available water is used. {action}.</div>
  <div style="background:rgba(255,255,255,0.3); border-radius:6px; height:12px; margin-top:16px; position:relative">
    <div style="background:white; border-radius:6px; height:12px; width:{bar_width:.1f}%"></div>
    <div style="position:absolute; left:50%; top:-4px; width:3px; height:20px; background:#111"></div>
  </div>
  <div style="display:flex; justify-content:space-between; font-size:13px; margin-top:6px">
    <span style="flex:1">0%</span><span>100% = all available water</span><span style="flex:1; text-align:right">200%</span>
  </div>
</div>
""", unsafe_allow_html=True)


# KEY NUMBERS
safe_amount = water_forecast[i] * SAFE_LIMIT / 100
cut_needed = max(0, pumped[i] - safe_amount)

st.subheader(f"Forecast for {year}")
numbers = [
    ("Available", f"{water_forecast[i]:.1f} BL"),
    ("Extracted", f"{pumped[i]:.1f} BL"),
    ("Safe pumping limit", f"{safe_amount:.1f} BL"),
    ("Further cut needed", f"{cut_needed:.1f} BL"),
    ("Rainfall", f"{rain_forecast[i]:.0f} mm"),
    ("Water depth", f"{ground_forecast[i]:.2f} m"),
    ("Rain collected", f"{collected[i]:.1f} BL"),
    ("Usage without rain", f"{after_cut[i] / water_forecast[i] * 100:.1f}%"),
]
for row in (numbers[:4], numbers[4:]):
    for column, (name, value) in zip(st.columns(4), row):
        column.metric(name, value, border=True)
st.caption("BL = billion litres. A bigger water depth means less water.")


# 3-YEAR TABLE
st.subheader("3-year outlook")
outlook = pd.DataFrame({
    "Year": [str(y) for y in future_years],
    "Available (BL)": [f"{value:.1f}" for value in water_forecast],
    "Extracted (BL)": [f"{value:.1f}" for value in pumped],
    "Usage": [f"{value:.1f}%" for value in usage],
    "Status": [get_warning(value)[0] for value in usage],
})
st.table(outlook.set_index("Year"))


# WELL MAP (CGWB readings from India-WRIS)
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
usual = wells[["d2022", "d2023", "d2024", "d2025"]].mean(axis=1)
wells["change"] = (wells["d2026"] - usual).round(1)

colours = []
statuses = []
for change in wells["change"]:
    if change > 2:
        colours.append([201, 54, 54])      # red
        statuses.append("Falling fast")
    elif change > 0:
        colours.append([184, 117, 0])      # yellow
        statuses.append("Falling")
    else:
        colours.append([35, 134, 80])      # green
        statuses.append("Stable or rising")
wells["colour"] = colours
wells["status"] = statuses
wells["label"] = wells["name"] + "\n" + wells["d2026"].astype(str) + " m"

dots = pdk.Layer(
    "ScatterplotLayer", wells, get_position=["lon", "lat"],
    get_fill_color="colour", get_radius=500, radius_min_pixels=10, pickable=True,
)
labels = pdk.Layer(
    "TextLayer", wells, get_position=["lon", "lat"], get_text="label",
    get_size=11, get_color=[30, 30, 30], get_pixel_offset=[0, -28],
)

st.subheader("Well map: water depth in 2026")
st.write("Each dot is one borewell. The number beside it is how far down the water is, in metres. "
         "The colour compares 2026 with that well's own 2022 to 2025 average.")

st.pydeck_chart(pdk.Deck(
    layers=[dots, labels],
    initial_view_state=pdk.ViewState(latitude=12.92, longitude=77.64, zoom=10.7),
    map_style="light",
    tooltip={"text": "{name}\n{status}\nDepth in 2026: {d2026} m\nChange: {change} m"},
))

st.markdown("**What the colours mean**")
guide = [
    (RED, "Falling fast", "more than 2 m deeper than usual"),
    (YELLOW, "Falling", "up to 2 m deeper than usual"),
    (GREEN, "Stable or rising", "not deeper than usual"),
]
for dot, name, meaning in guide:
    st.markdown(f'<span style="color:{dot}; font-size:22px">&#9679;</span> **{name}:** {meaning}',
                unsafe_allow_html=True)

st.markdown("**Wells, worst first**")
ranked = wells.sort_values("change", ascending=False)
st.table(pd.DataFrame({
    "Well": ranked["name"],
    "Change (m)": [f"{value:+.1f}" for value in ranked["change"]],
    "Status": ranked["status"],
}).set_index("Well"))
st.caption("Change = 2026 depth - average depth from 2022 to 2025. "
           "Plus means the water is deeper than usual (bad). "
           "Minus means it is closer to the surface (good).")

st.caption("Deeper means less water. Green does not mean plenty of water, only that the level "
           "is not deeper than usual. These are past CGWB readings, so the sliders do not change them.")


# ASSUMPTIONS
with st.expander("Assumptions"):
    st.markdown(
        f"- The extracted forecast includes a {cut}% pumping cut "
        f"and rainwater from {homes:,} homes.\n"
        f"- Each roof is {ROOF_SIZE} square metres, and {ROOF_SHARE:.0%} of its rain is "
        "collected and used instead of borewell water.\n"
        "- Forecasts continue recent trends from a few years of data, "
        "so later years are less certain."
    )
# REFERENCES
with st.expander("References"):
    st.markdown(
        "**Data**\n"
        "- Rainfall: [Antharjala karnataka website ]\n"
        "- Water depth: [Antharjala karnataka website]\n"
        "- Available and extracted groundwater: [Gemini]\n"
        "- Central Ground Water Board (CGWB), Government of India. "
        "*Dynamic Ground Water Resources of India*, "
        "groundwater extraction. [cgwb.gov.in](https://cgwb.gov.in)"
    )