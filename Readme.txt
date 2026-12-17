# Groundwater Early Warning

Forecasts Bengaluru's groundwater for the next 3 years, warns when too much is being pumped, and shows how saving water could help.

Built for [Code4Climate] by [DPS].

## The problem

Groundwater is hidden, so people often notice a shortage only when borewells run dry. This project gives an earlier warning, using past rainfall and groundwater data.

## What it does

- Forecasts water depth, available groundwater and extracted groundwater for 3 years
- Estimates a typical rainfall value for the coming years
- Gives each year a status, from Safe to Over-exploited, with a suggested action
- Shows the safe pumping limit 
- Gives solution by: pumping less and collecting rainwater
- Estimates next year's available groundwater if rainfall changes


## How to run it

1.  install pandas openpyxl streamlit altair
   
2. Put these Excel files in the same folder as the code. Each needs the year in the first column and the value in the second.

  
   | rainfall.xlsx
   | groundwater.xlsx
   | Availble_ground_water.xlsx
   | extracted_ground_water.xlsx

   All four files should end in the same year.

3. Start the dashboard:

python -m streamlit run app.py  

## How it works

Forecast .Depth, available and extracted groundwater use Holt's linear trend method, which follows both the current level and the yearly trend:


level    = 0.5 × actual + 0.5 × (old level + old trend)
trend    = 0.3 × (new level - old level) + 0.7 × old trend
forecast = level + trend × years ahead


Rainfall uses simple exponential smoothing, because it has no clear trend.

groundwater usage (%) = extracted ÷ available × 100


**Rainwater collection.** 1 mm of rain on 1 square metre is 1 litre:

litres = homes × roof size × rainfall × 0.8

Rainfall change. Only part of groundwater refill comes from rain:

new available = normal forecast × (1 + rainfall change × 0.6)

## Assumptions 

- The forecasts use only a few years of data and continue recent trends, so later years are less certain.
- Pumping less does not change the depth forecast in this version.
- Results are for the whole city, not for individual areas.

## Built with

Python, pandas, Streamlit and Altair
AI was used for preparing the dashboard

## Sources

all the sources are sited in the end of the dash board
