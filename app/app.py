
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

st.set_page_config(page_title="RTIP — India Cold Chain", layout="wide", page_icon="🚢")

DATA_DIR = Path(__file__).parent / "data"

@st.cache_data
def load_data():
    lanes = pd.read_csv(DATA_DIR / "trade_lanes_enriched.csv")
    port_forecast = pd.read_csv(DATA_DIR / "port_level_24m_forecast.csv")
    port_forecast['ds'] = pd.to_datetime(port_forecast['ds'])
    risk = pd.read_csv(DATA_DIR / "lane_risk_scores.csv")
    anomaly = pd.read_csv(DATA_DIR / "anomaly_detection.csv")
    port_cap = pd.read_csv(DATA_DIR / "port_capacity.csv")
    allocation = pd.read_csv(DATA_DIR / "port_allocation_by_commodity.csv")
    monthly = pd.read_csv(DATA_DIR / "monthly_national_timeseries.csv")
    monthly['date'] = pd.to_datetime(monthly['date'])
    return lanes, port_forecast, risk, anomaly, port_cap, allocation, monthly

lanes, port_forecast, risk, anomaly, port_cap, allocation, monthly = load_data()

st.sidebar.title("🚢 RTIP")
st.sidebar.markdown("**Reefer Trade Intelligence Platform**")
st.sidebar.markdown("India's Cold Chain Maritime Exports")
st.sidebar.markdown("---")

page = st.sidebar.radio("Navigate", ["Overview", "Trade Flows", "Forecasts", "Risk", "Recommender", "Methodology"])

st.sidebar.markdown("---")
st.sidebar.caption("Built by Bhargava Sriram P")
st.sidebar.caption("BITS Hyderabad, 2026")
st.sidebar.caption("[GitHub repo](https://github.com/BhargavaSP/reefer-trade-intelligence)")

if page == "Overview":
    st.title("India's Cold Chain Maritime Exports")
    st.markdown("Pharmaceuticals, seafood, meat, dairy, vegetables, fruits — flowing from Indian ports to global markets.")

    col1, col2, col3, col4 = st.columns(4)
    total_2024 = monthly[monthly['date'].dt.year == 2024]['usd_bn'].sum()
    pharma_2024 = monthly[(monthly['date'].dt.year == 2024) & (monthly['commodity'] == 'pharma')]['usd_bn'].sum()
    col1.metric("2024 Total Cold Chain Exports", f"${total_2024:.1f} Bn")
    col2.metric("Pharma Share", f"{pharma_2024/total_2024*100:.0f}%")
    col3.metric("Ports Covered", "12")
    col4.metric("Destination Countries", "150+")

    st.markdown("---")
    yearly = monthly.groupby([monthly['date'].dt.year, 'commodity'])['usd_bn'].sum().reset_index()
    yearly.columns = ['year', 'commodity', 'usd_bn']
    yearly['year'] = yearly['year'].astype(str)
    fig = px.line(yearly, x='year', y='usd_bn', color='commodity', markers=True, title="India's Cold Chain Exports by Commodity, 2020-2024 (USD Bn)")
    fig.update_layout(template='plotly_white', height=450)
    st.plotly_chart(fig, use_container_width=True)

elif page == "Trade Flows":
    st.title("Port → Destination → Commodity Trade Flows")
    st.caption("2024 flows (USD Bn). Hover any ribbon to see detail.")

    chapter_names = {'02': 'meat', '03': 'seafood', '04': 'dairy', '07': 'vegetables', '08': 'fruits', '30': 'pharma'}
    sankey_data = (
        lanes[(lanes['refYear'] == 2024)]
        .groupby(['port', 'destination_region', 'hs_chapter'])['lane_usd_bn'].sum().reset_index()
    )
    sankey_data['commodity'] = sankey_data['hs_chapter'].astype(str).str.zfill(2).map(chapter_names)
    sankey_data = sankey_data[sankey_data['lane_usd_bn'] >= 0.1]

    ports = sankey_data['port'].unique().tolist()
    regions = sankey_data['destination_region'].unique().tolist()
    commodities = sankey_data['commodity'].unique().tolist()
    nodes = ports + regions + commodities
    idx = {n: i for i, n in enumerate(nodes)}

    p2r = sankey_data.groupby(['port', 'destination_region'])['lane_usd_bn'].sum().reset_index()
    r2c = sankey_data.groupby(['destination_region', 'commodity'])['lane_usd_bn'].sum().reset_index()

    sources = [idx[p] for p in p2r['port']] + [idx[r] for r in r2c['destination_region']]
    targets = [idx[r] for r in p2r['destination_region']] + [idx[c] for c in r2c['commodity']]
    values = p2r['lane_usd_bn'].tolist() + r2c['lane_usd_bn'].tolist()

    fig = go.Figure(go.Sankey(node=dict(pad=15, thickness=20, label=nodes), link=dict(source=sources, target=targets, value=values)))
    fig.update_layout(height=650)
    st.plotly_chart(fig, use_container_width=True)

elif page == "Forecasts":
    st.title("24-Month Forward Forecast by Port × Commodity")

    commodity = st.selectbox("Commodity", sorted(port_forecast['commodity'].unique()))
    sub = port_forecast[port_forecast['commodity'] == commodity]

    totals = sub.groupby('port')['port_usd_bn'].sum().sort_values(ascending=False)
    top_ports = totals.head(6).index.tolist()
    sub = sub[sub['port'].isin(top_ports)]

    fig = px.line(sub, x='ds', y='port_usd_bn', color='port',
                  title=f"{commodity.title()} — 24-Month Forecast (top 6 ports)")
    fig.update_layout(template='plotly_white', height=500)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Model MAPE (12-month holdout)")
    mape_data = pd.DataFrame([
        {'commodity': 'pharma', 'prophet_mape': 22.9},
        {'commodity': 'seafood', 'prophet_mape': 26.7},
        {'commodity': 'meat', 'prophet_mape': 28.2},
        {'commodity': 'dairy', 'prophet_mape': 26.9},
        {'commodity': 'vegetables', 'prophet_mape': 40.3},
        {'commodity': 'fruits', 'prophet_mape': 42.4},
    ])
    st.dataframe(mape_data, use_container_width=True)

elif page == "Risk":
    st.title("Cold Chain Risk Scoring")
    st.caption("Composite risk index per lane: transit time, transshipment, congestion, weather, carrier concentration.")

    heat = risk.groupby(['port', 'destination_region'])['composite_risk'].mean().reset_index().pivot(
        index='port', columns='destination_region', values='composite_risk')
    fig = px.imshow(heat, text_auto='.0f', color_continuous_scale='RdYlGn_r', aspect='auto',
                    title="Risk Heatmap — Port × Destination Region")
    fig.update_layout(height=500)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Top-15 Highest-Risk Lanes")
    top = risk.groupby(['port', 'destination_region']).agg(
        {'composite_risk': 'mean', 'lane_usd_bn': 'sum'}).reset_index().sort_values('composite_risk', ascending=False).head(15)
    st.dataframe(top.round(2), use_container_width=True)

    st.markdown("### Anomaly Detection (Isolation Forest)")
    fig = px.scatter(anomaly, x='lane_usd_bn', y='composite_risk', color='anomaly_flag',
                     hover_data=['port', 'destination_region', 'hs_chapter'], log_x=True,
                     color_discrete_map={'normal': 'lightblue', 'anomaly': 'crimson'})
    fig.update_layout(height=450)
    st.plotly_chart(fig, use_container_width=True)
    
elif page == "Recommender":
    st.title("Route Recommender")
    st.caption("Pick a commodity and destination. Adjust what matters most to you. Get the top-ranked Indian port options.")

    col_a, col_b = st.columns(2)
    with col_a:
        chapter_options = {'pharma': '30', 'seafood': '03', 'meat': '02',
                           'dairy': '04', 'vegetables': '07', 'fruits': '08'}
        commodity_pick = st.selectbox("Commodity", list(chapter_options.keys()))
        hs_pick = chapter_options[commodity_pick]

    with col_b:
        dest_options = sorted(risk['destination_region'].dropna().unique().tolist())
        dest_pick = st.selectbox("Destination region", dest_options)

    st.markdown("### Priority Weights")
    st.caption("Slide to the right to make that factor matter more.")

    col1, col2, col3 = st.columns(3)
    with col1:
        w_time = st.slider("Transit Time", 0, 100, 33)
    with col2:
        w_risk = st.slider("Cold Chain Risk", 0, 100, 34)
    with col3:
        w_cost = st.slider("Port Congestion Cost", 0, 100, 33)

    total_w = w_time + w_risk + w_cost
    if total_w == 0:
        total_w = 1
    w_time_n, w_risk_n, w_cost_n = w_time/total_w, w_risk/total_w, w_cost/total_w

    candidates = risk[
        (risk['hs_chapter'].astype(str).str.zfill(2) == hs_pick) &
        (risk['destination_region'] == dest_pick)
    ].copy()

    if len(candidates) == 0:
        st.warning("No port-destination pairs found for this combination. Try another destination.")
    else:
        port_util = pd.read_csv(DATA_DIR / "port_utilization.csv")
        candidates = candidates.merge(port_util[['port', 'utilization_pct']], on='port', how='left')
        candidates['utilization_pct'] = candidates['utilization_pct'].fillna(70)

        candidates['score_time'] = candidates['transit_days'] / candidates['transit_days'].max() * 100
        candidates['score_risk'] = candidates['composite_risk']
        candidates['score_cost'] = candidates['utilization_pct']

        candidates['composite_score'] = (
            w_time_n * candidates['score_time'] +
            w_risk_n * candidates['score_risk'] +
            w_cost_n * candidates['score_cost']
        ).round(1)

        ranked = (
            candidates
            .groupby('port')
            .agg({
                'composite_score': 'mean',
                'transit_days': 'mean',
                'composite_risk': 'mean',
                'utilization_pct': 'mean',
                'transshipment': lambda x: x.mode().iloc[0] if len(x) > 0 else 'unknown'
            })
            .round(1)
            .reset_index()
            .sort_values('composite_score', ascending=True)
            .head(8)
        )
        ranked.columns = ['Port', 'Score (lower better)', 'Transit Days', 'Risk', 'Port Utilization %', 'Routing']

        st.markdown(f"### Recommended Ports for {commodity_pick.title()} → {dest_pick}")
        st.dataframe(ranked, use_container_width=True, hide_index=True)

        fig = px.bar(ranked, x='Score (lower better)', y='Port', orientation='h',
                     title='Port Rankings — Lower Score = Better Match',
                     color='Score (lower better)', color_continuous_scale='Teal')
        fig.update_layout(template='plotly_white', height=400, yaxis={'categoryorder':'total descending'})
        st.plotly_chart(fig, use_container_width=True)

        best = ranked.iloc[0]
        st.success(f"**Top pick: {best['Port']}** — Transit {best['Transit Days']:.0f} days, Risk {best['Risk']:.0f}/100, Utilization {best['Port Utilization %']:.0f}%, Routing: {best['Routing']}")

elif page == "Methodology":
    st.title("Methodology & Data Sources")
    st.markdown("📄 **[Download full methodology document](https://github.com/BhargavaSP/reefer-trade-intelligence/blob/main/METHODOLOGY.md)** — expanded version with pipeline diagrams, full MAPE tables, and future work.")
    st.markdown("---")
    st.markdown("""
### Data
- **UN Comtrade** — India's exports by commodity × country × month (HS 02, 03, 04, 07, 08, 30)
- **Indian Ports Association** — port capacity, container TEU throughput
- **MPEDA / Pharmexcil / APEDA** — port allocation shares per commodity
- **Alphaliner / Drewry reports** — carrier concentration

### Pipeline
1. Pulled 48,000+ monthly trade rows for 2020-2024
2. Diagnosed and excluded Apr-Jun 2024 as US partner reporter-gap months
3. Estimated port allocation from industry reports (not available via DGCIS public API)
4. Trained Prophet and XGBoost for 6 commodities with 12-month holdout
5. Built 5-factor composite risk score (transit, transshipment, congestion, weather, carrier)
6. Isolation Forest to flag anomalous trade lanes

### Limitations
- Port allocation is annually fixed, not monthly
- Weather and congestion scores from published aggregates, not real-time feeds
- Reporter-lag gaps in UN Comtrade 2024 reporting reduce forecast accuracy
- Carrier concentration based on published corridor-level aggregates

### Built With
Python · Pandas · Prophet · XGBoost · Scikit-Learn · PuLP · Plotly · Streamlit
""")
    st.markdown("---")
    st.caption("Last updated: December 2026")

