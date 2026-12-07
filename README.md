# RTIP — Reefer Trade Intelligence Platform

India's cold chain maritime exports — mapped, forecasted, and risk-scored.

## Live Dashboard
🚢 **[bhargavasp-rtip.streamlit.app](https://bhargavasp-rtip.streamlit.app)**

📄 **[Full Methodology](./METHODOLOGY.md)** — data sources, modeling choices, limitations

## What It Does
- Maps India's $75B+ cold chain export network: pharma, seafood, meat, dairy, vegetables, fruits
- Forecasts 24 months ahead at the (port × commodity) level using Prophet + XGBoost
- Scores every trade lane on composite cold chain risk (transit, transshipment, congestion, weather, carrier concentration)
- Flags anomalous flows using Isolation Forest

## Data Sources
- UN Comtrade bilateral trade API
- Indian Ports Association port statistics
- MPEDA, Pharmexcil, APEDA export allocations

## Built With
Python · Prophet · XGBoost · Scikit-Learn · Plotly · Streamlit

## Author
Bhargava Sriram P — BITS Hyderabad (ME, 2027)
