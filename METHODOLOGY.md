# RTIP — Methodology

**Reefer Trade Intelligence Platform**

A supply chain analytics platform for India's cold chain maritime exports. Maps trade flows, forecasts demand, scores route risk, and recommends optimal routing.

**Live dashboard**: [bhargavasp-rtip.streamlit.app](https://bhargavasp-rtip.streamlit.app)

---

## 1. Problem Statement

India exports roughly \$75 billion of cold chain commodities each year — pharmaceuticals, seafood, meat, dairy, vegetables, and fruits. These shipments move through 12 major ports to over 150 destination countries, carried by a concentrated set of shipping lines, often via transshipment hubs like Singapore, Colombo, and Jebel Ali.

Three structural problems make this network fragile:

- **Pharma exports** (US\$45+ billion annually, largely to the US and Europe) require strict 2-8°C or 15-25°C temperature control. A few hours of deviation can destroy a container.
- **Perishables** (seafood US\$12B, agriculture US\$15B+) lose 15-30% of value due to cold chain breaks before reaching destination.
- **No single view** exists that links trade flows, port capacity, forecasted demand, and cold chain risk at a lane-level granularity.

RTIP builds that view using open government data, published industry reports, and a reproducible analytics pipeline.

---

## 2. Data Sources

| Source | What It Provides | Granularity |
|---|---|---|
| **UN Comtrade** | India's bilateral exports by commodity (HS code) and destination country | Monthly, 2020-2024 |
| **Indian Ports Association** | Container throughput and total cargo capacity for 12 major ports | Annual |
| **MPEDA** (Marine Products Export Development Authority) | Port-wise seafood export shares | Annual |
| **Pharmexcil** (Pharmaceuticals Export Promotion Council) | Pharma export destination patterns | Annual |
| **APEDA** (Agricultural and Processed Food Products Export Development Authority) | Agricultural export flows | Annual |
| **Alphaliner, Drewry reports** | Carrier concentration by trade corridor | Quarterly |
| **Published shipping line schedules** | Transit times and transshipment patterns | Static reference |

### Why Not DGCIS Port-Level Data

The Directorate General of Commercial Intelligence and Statistics publishes trade data at commodity × country granularity via its EIDB public portal, but not at port-of-loading level. Port allocations in RTIP are estimated from industry-body reports. In a production environment, port-level data would be requested via formal application or RTI filing with the Ministry of Commerce.

---

## 3. Pipeline Architecture

```
UN Comtrade API ──┐
                  ├── Monthly commodity × country trade data (48K rows)
                  │
IPA + MPEDA +     ├── Port capacity + commodity-port allocation shares
Pharmexcil + APEDA┘
                  │
                  ▼
         [ Trade Lanes Table ]  — 30K+ rows at (year × commodity × port × destination)
                  │
                  ├── Prophet + XGBoost forecasting (24-month horizon)
                  ├── 5-factor composite risk scoring
                  ├── Isolation Forest anomaly detection
                  └── Multi-criteria route recommender
                  │
                  ▼
         [ Streamlit Dashboard ]
```

---

## 4. Methodology Per Layer

### 4.1 Trade Flow Decomposition

National exports from UN Comtrade are allocated to Indian ports using commodity-specific shares. For example, seafood exports from India are distributed across ports based on MPEDA's published port-wise shares: Vizag 22%, Kochi 18%, Mangalore 14%, and so on. Shares sum to 1.0 per commodity.

**Limitation**: Port shares are treated as destination-independent. In reality, Chennai dominates Southeast Asia pharma, while Mundra dominates US pharma. A full destination × port cross-tab would require DGCIS access.

### 4.2 Demand Forecasting

Monthly time series were built for each commodity at the national level (60 months × 6 commodities). Three forecasting approaches were tested:

- **SARIMA (1,1,1)(1,1,1,12)** — classical time series baseline
- **Prophet** with yearly multiplicative seasonality — handles trend changepoints
- **XGBoost** with engineered features (lag_1, lag_2, lag_3, lag_6, lag_12; rolling 3/6-month mean and std; month, quarter, year, trend)

A 48-month train / 12-month holdout split was used. Mean Absolute Percentage Error (MAPE) was computed per commodity.

**Final MAPE results (Prophet on cleaned data):**

| Commodity | MAPE |
|---|---|
| Pharma | 22.9% |
| Seafood | 26.7% |
| Meat | 28.2% |
| Dairy | 26.9% |
| Vegetables | 40.3% |
| Fruits | 42.4% |

Prophet was selected for production use given its handling of multiplicative seasonality and robustness on short series. XGBoost performed comparably but added complexity without clear accuracy gains at this data size.

### 4.3 Data Quality Diagnosis

Initial MAPE was 25-80% range, substantially higher than expected. Investigation revealed two structural data issues:

1. **UN Comtrade granularity shift** — Comtrade began publishing India's exports at HS 6-digit level from early 2023 (vs. HS 2-digit before). Total row counts roughly doubled, inflating 2023+ values relative to earlier years.

2. **Reporter-lag gap** — India's partner-level reporting for April, May, and June 2024 is incomplete, with major partners (notably the United States) absent from those months' records. This caused forecasts to overshoot actuals in the holdout.

Resolution: those three months were excluded from model training and evaluation, with the exclusion documented in the pipeline. MAPE dropped to the 22-42% range reported above.

### 4.4 Cold Chain Risk Scoring

A composite risk index was built per port × destination lane using five factors:

| Factor | Weight | Source |
|---|---|---|
| Transit time | 25% | Published shipping line schedules |
| Transshipment penalty | 20% | Direct vs. hub-routed |
| Port congestion | 25% | Estimated utilization (throughput / capacity) |
| Weather disruption | 15% | Regional climate exposure (monsoon, cyclone) |
| Carrier concentration | 15% | Top-3 share per corridor (Alphaliner) |

Each factor is normalized to 0-100. The composite score is the weighted average.

**Example**: Chennai → North America pharma — composite risk 73.5. Driven by long transit (34 days via Colombo transshipment), moderate port congestion (82%), and cyclone exposure.

### 4.5 Anomaly Detection

Isolation Forest was trained on the (lane_value, transit_days, composite_risk) feature set for 2024 lanes, with contamination set to 3%. Four anomalies were flagged:

- Nhava Sheva → North America → pharma (\$7.76B — the single largest flow)
- Chennai → North America → pharma (longest transit + high risk)
- Mundra → North America → pharma (second-largest flow)
- Mundra → Middle East → meat (unusual short-transit outlier)

**Interpretation**: Three of four anomalies are the top pharma corridors by value. The model correctly identifies them as structural concentration points — single points of failure in a cold chain resilience lens.

### 4.6 Route Recommender

A multi-criteria scoring function returns ranked port options for a given (commodity, destination) query. The user adjusts weights across three priorities:

- Transit time
- Cold chain risk
- Port congestion cost

Weights are normalized to sum to 1.0. The composite score per port is the weighted average of normalized factor values; lower score = better match.

---

## 5. Limitations

- **Port allocation is annually fixed**, not monthly — misses seasonal shifts in port usage.
- **Weather and congestion scores** are from published aggregates, not real-time feeds.
- **Carrier concentration** is corridor-level, not per-lane.
- **DGCIS port-level data** was unavailable — all port decomposition is estimated.
- **Air cargo routes** (Hyderabad Air, Delhi Air for pharma) are included structurally but not deeply modeled.
- **Residual forecast error** from Comtrade reporting irregularities is not fully recoverable without supplementary mirror-data pulls from destination countries.

---

## 6. Future Work

1. **Real-time integration** — pull live AIS vessel tracking and port congestion feeds
2. **Mirror data cross-check** — supplement India's exports with partner countries' import filings for reporter-gap months
3. **Per-SKU pharma analysis** — HS 6-digit breakdown for vaccines vs. APIs vs. formulations
4. **Scenario planning engine** — "what if Mundra closes for 10 days?" simulations
5. **Policy brief module** — generate top-3 capacity investment priorities for the Ministry of Ports

---

## 7. Technology Stack

- **Python 3.11** — orchestration
- **Pandas, NumPy** — data wrangling
- **Prophet, SARIMAX (statsmodels)** — time series forecasting
- **XGBoost** — gradient boosting
- **Scikit-Learn (Isolation Forest, StandardScaler)** — anomaly detection
- **Plotly** — visualization (Sankey, line, scatter, heatmap)
- **Streamlit** — dashboard and deployment
- **Google Colab** — development environment
- **GitHub + Streamlit Cloud** — version control and hosting

---

## 8. Results Summary

By end of this build:
- Mapped India's \$75B+ cold chain export network across 12 ports and 150+ destinations
- Built 30K+ trade lanes at (year × commodity × port × destination) granularity
- Generated 24-month forecasts per commodity with MAPE of 22-42%
- Scored every lane on 5-factor composite risk index
- Flagged 4 structurally anomalous high-value lanes
- Deployed interactive route recommender with 3-dimensional user priority control

**Dashboard**: [bhargavasp-rtip.streamlit.app](https://bhargavasp-rtip.streamlit.app)

**Code**: [github.com/BhargavaSP/reefer-trade-intelligence](https://github.com/BhargavaSP/reefer-trade-intelligence)

---

## Author

**Bhargava Sriram P** — Final-year Mechanical Engineering, BITS Pilani Hyderabad Campus (2027)

Built December 2026 as a supply chain analytics portfolio project.
