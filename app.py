"""Nifty 50 flows dashboard based on the user's original NSE tracker.

NSE endpoints used here are unofficial and may change, rate-limit, or block requests.
This is an analytics/educational tool, not investment advice.
"""
from __future__ import annotations

import time
from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

BASE = "https://www.nseindia.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": BASE,
}

st.set_page_config(page_title="Nifty 50 Flow Dashboard", page_icon="📈", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px;}
[data-testid="stMetric"] {background: #101d31; border: 1px solid #263a55; padding: 14px 16px; border-radius: 12px;}
[data-testid="stMetricLabel"] {color: #a9bad0;}
[data-testid="stMetricValue"] {color: #f3f7fc;}
.small-note {color:#8b9bb0;font-size:0.85rem;}
</style>
""", unsafe_allow_html=True)


def new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(BASE, timeout=15)
    time.sleep(0.8)
    return s


@st.cache_data(ttl=300, show_spinner=False)
def fetch_json(path: str, params: dict | None = None) -> Any:
    s = new_session()
    for attempt in range(3):
        try:
            response = s.get(f"{BASE}{path}", params=params, timeout=20)
            if response.status_code == 200:
                return response.json()
            if response.status_code in (401, 403):
                s.get(BASE, timeout=15)
            else:
                st.warning(f"NSE returned HTTP {response.status_code} for {path}.")
        except (requests.RequestException, ValueError) as exc:
            if attempt == 2:
                raise RuntimeError(f"Could not retrieve NSE data: {exc}") from exc
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError("NSE did not return usable data after retries. Try again later.")


@st.cache_data(ttl=300, show_spinner=False)
def get_stocks() -> pd.DataFrame:
    payload = fetch_json("/api/equity-stockIndices", {"index": "NIFTY 50"})
    rows = payload.get("data", []) if isinstance(payload, dict) else []
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    if "symbol" in df:
        df = df[df["symbol"] != "NIFTY 50"]
    cols = ["symbol", "lastPrice", "pChange", "totalTradedVolume", "totalTradedValue", "yearHigh", "yearLow"]
    return df[[c for c in cols if c in df.columns]].reset_index(drop=True)


@st.cache_data(ttl=300, show_spinner=False)
def get_flows() -> pd.DataFrame:
    payload = fetch_json("/api/fiidiiTradeReact")
    return pd.DataFrame(payload) if payload else pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def get_deals() -> dict[str, pd.DataFrame]:
    payload = fetch_json("/api/snapshot-capital-market-largedeal")
    if not isinstance(payload, dict):
        return {}
    return {
        "Bulk deals": pd.DataFrame(payload.get("BULK_DEALS_DATA", [])),
        "Block deals": pd.DataFrame(payload.get("BLOCK_DEALS_DATA", [])),
        "Short deals": pd.DataFrame(payload.get("SHORT_DEALS_DATA", [])),
    }


@st.cache_data(ttl=600, show_spinner=False)
def get_delivery(symbols: tuple[str, ...]) -> pd.DataFrame:
    s = new_session()
    rows = []
    for symbol in symbols:
        try:
            r = s.get(f"{BASE}/api/quote-equity", params={"symbol": symbol, "section": "trade_info"}, timeout=18)
            if r.status_code != 200:
                continue
            payload = r.json()
            sec = payload.get("securityWiseDP", {})
            book = payload.get("marketDeptOrderBook", {})
            trade = book.get("tradeInfo", {})
            rows.append({
                "symbol": symbol,
                "quantityTraded": sec.get("quantityTraded"),
                "deliveryQuantity": sec.get("deliveryQuantity"),
                "deliveryToTradedQty_%": sec.get("deliveryToTradedQuantity"),
                "totalBuyQty": book.get("totalBuyQuantity"),
                "totalSellQty": book.get("totalSellQuantity"),
                "totalTradedValue": trade.get("totalTradedValue"),
            })
        except (requests.RequestException, ValueError):
            continue
        time.sleep(0.45)  # keep request rate low
    return pd.DataFrame(rows)


def demo_data() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    stocks = pd.DataFrame({
        "symbol": ["RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "TCS", "BHARTIARTL", "SBIN", "LT", "ITC", "AXISBANK"],
        "lastPrice": [1450.5, 1750.2, 1280.4, 1600.0, 3200.5, 1890.0, 820.3, 3500.0, 430.2, 1180.5],
        "pChange": [1.25, -0.45, 0.92, 0.80, 0.35, 1.10, -0.30, 0.65, -0.15, 0.55],
        "totalTradedVolume": [1200000, 950000, 870000, 680000, 420000, 760000, 1500000, 210000, 500000, 390000],
        "totalTradedValue": [1740000000, 1660000000, 1110000000, 1088000000, 1344000000, 1436000000, 1230000000, 735000000, 215000000, 460000000],
        "yearHigh": [1550, 1800, 1350, 1700, 3500, 1950, 850, 3700, 470, 1250],
        "yearLow": [1200, 1450, 950, 1300, 2800, 1400, 600, 2800, 380, 900],
    })
    flows = pd.DataFrame([
        {"category": "FII/FPI", "buyValue": 12500, "sellValue": 13800, "netValue": -1300},
        {"category": "DII", "buyValue": 11200, "sellValue": 9800, "netValue": 1400},
    ])
    deals = {"Bulk deals": pd.DataFrame(), "Block deals": pd.DataFrame(), "Short deals": pd.DataFrame()}
    return stocks, flows, deals


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


st.title("📈 Nifty 50 | Institutional Flow & Stock Activity")
st.caption("Market snapshot • FII/DII cash activity • large deals • delivery participation")

with st.sidebar:
    st.header("Dashboard controls")
    demo = st.toggle("Preview with sample data", value=False, help="Shows illustrative data only; it is not live market data.")
    load_delivery = st.checkbox("Load per-stock delivery data", value=False, help="This makes up to 50 sequential NSE requests and may take around a minute.")
    if st.button("↻ Refresh NSE data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.divider()
    st.caption("Data cache: 5 minutes (delivery: 10 minutes). NSE endpoints are unofficial and may be unavailable.")

if demo:
    stocks, flows, deals = demo_data()
    delivery = pd.DataFrame({"symbol": stocks.symbol, "deliveryToTradedQty_%": [48, 62, 55, 43, 51, 58, 66, 47, 39, 53], "quantityTraded": stocks.totalTradedVolume, "deliveryQuantity": (stocks.totalTradedVolume * 0.52).astype(int)})
    st.info("Sample preview mode is ON. All displayed figures are illustrative, not current NSE quotes.")
else:
    try:
        with st.spinner("Connecting to NSE India and loading market data..."):
            stocks = get_stocks()
            flows = get_flows()
            deals = get_deals()
        if stocks.empty:
            st.error("NSE did not return Nifty 50 constituents. The endpoint may have changed or blocked the request.")
            st.stop()
        delivery = pd.DataFrame()
        if load_delivery:
            with st.spinner("Loading delivery and order-book details stock by stock. This can take about a minute..."):
                delivery = get_delivery(tuple(stocks["symbol"].dropna().astype(str).tolist()))
    except Exception as exc:
        st.error(f"Live NSE data could not be loaded. {exc}")
        st.info("Try again later, or enable **Preview with sample data** in the sidebar to explore the dashboard layout.")
        st.stop()

# Key metrics
n_stocks = len(stocks)
adv = int((pd.to_numeric(stocks.get("pChange", pd.Series(dtype=float)), errors="coerce") > 0).sum())
dec = int((pd.to_numeric(stocks.get("pChange", pd.Series(dtype=float)), errors="coerce") < 0).sum())
mean_change = pd.to_numeric(stocks.get("pChange", pd.Series(dtype=float)), errors="coerce").mean()
value_col = "totalTradedValue" if "totalTradedValue" in stocks else None
turnover = pd.to_numeric(stocks[value_col], errors="coerce").sum() if value_col else None
m1, m2, m3, m4 = st.columns(4)
m1.metric("Stocks received", f"{n_stocks}")
m2.metric("Advancers", f"{adv}")
m3.metric("Decliners", f"{dec}")
m4.metric("Average change", f"{mean_change:+.2f}%" if pd.notna(mean_change) else "N/A")
if turnover is not None:
    st.caption(f"Aggregate traded value in returned constituent data: ₹{turnover:,.0f} (units as supplied by NSE endpoint).")

st.divider()
left, right = st.columns([1.25, 1])
with left:
    st.subheader("Stock performance")
    chart_df = stocks.copy()
    if "pChange" in chart_df and "symbol" in chart_df:
        chart_df["pChange"] = pd.to_numeric(chart_df["pChange"], errors="coerce")
        chart_df = chart_df.sort_values("pChange", ascending=True)
        fig = px.bar(chart_df, x="pChange", y="symbol", orientation="h", color="pChange", color_continuous_scale="RdYlGn", labels={"pChange": "Change (%)", "symbol": "Stock"})
        fig.update_layout(height=520, coloraxis_showscale=False, margin=dict(l=5, r=5, t=20, b=5))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("Price-change fields were not present in the NSE response.")
with right:
    st.subheader("Institutional activity")
    if not flows.empty:
        st.dataframe(flows, use_container_width=True, hide_index=True)
        st.download_button("⬇ Download FII/DII CSV", to_csv(flows), "fii_dii.csv", "text/csv", use_container_width=True)
        st.caption("NSE response is shown in its original field structure; verify the date and units in the source fields.")
    else:
        st.info("No FII/DII rows were returned by the endpoint.")
    st.subheader("Market breadth")
    breadth = pd.DataFrame({"Direction": ["Advancing", "Declining", "Unchanged"], "Stocks": [adv, dec, max(0, n_stocks-adv-dec)]})
    fig2 = px.pie(breadth, names="Direction", values="Stocks", hole=0.58)
    fig2.update_layout(height=250, margin=dict(l=5, r=5, t=5, b=5), legend_title_text="")
    st.plotly_chart(fig2, use_container_width=True)

st.divider()
st.subheader("Nifty 50 constituents")
if "symbol" in stocks:
    symbols = sorted(stocks["symbol"].dropna().astype(str).unique().tolist())
    selected = st.multiselect("Filter stocks", symbols, default=symbols)
    view = stocks[stocks["symbol"].astype(str).isin(selected)].copy()
else:
    view = stocks.copy()
if "pChange" in view:
    view["pChange"] = pd.to_numeric(view["pChange"], errors="coerce")
    view = view.sort_values("pChange", ascending=False)
st.dataframe(view, use_container_width=True, hide_index=True)
st.download_button("⬇ Download stock snapshot CSV", to_csv(view), "nifty50_stocks.csv", "text/csv")

st.divider()
st.subheader("Bulk, block & short deals")
if deals:
    tabs = st.tabs(list(deals.keys()))
    for tab, (label, df) in zip(tabs, deals.items()):
        with tab:
            if df.empty:
                st.info(f"No {label.lower()} were returned by NSE.")
            else:
                symbol_col = next((c for c in df.columns if c.lower() in ("symbol", "security", "symbolname")), None)
                if symbol_col and "symbol" in stocks:
                    df = df[df[symbol_col].astype(str).isin(set(stocks["symbol"].astype(str)))]
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.download_button(f"⬇ Download {label.lower()} CSV", to_csv(df), f"{label.lower().replace(' ', '_')}_nifty50.csv", "text/csv", key=f"dl_{label}")
else:
    st.info("No deal data was returned.")

st.divider()
st.subheader("Per-stock delivery & order book")
if load_delivery and not delivery.empty:
    dview = delivery.copy()
    if "deliveryToTradedQty_%" in dview:
        dview["deliveryToTradedQty_%"] = pd.to_numeric(dview["deliveryToTradedQty_%"], errors="coerce")
        dview = dview.sort_values("deliveryToTradedQty_%", ascending=False)
        plot = dview.dropna(subset=["deliveryToTradedQty_%"]).head(15)
        if not plot.empty:
            fig3 = px.bar(plot, x="deliveryToTradedQty_%", y="symbol", orientation="h", labels={"deliveryToTradedQty_%": "Delivery / traded quantity (%)", "symbol": "Stock"}, color="deliveryToTradedQty_%", color_continuous_scale="Blues")
            fig3.update_layout(height=450, yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
            st.plotly_chart(fig3, use_container_width=True)
    st.dataframe(dview, use_container_width=True, hide_index=True)
    st.download_button("⬇ Download delivery CSV", to_csv(dview), "per_stock_delivery.csv", "text/csv")
elif load_delivery:
    st.warning("Delivery information could not be retrieved for the selected NSE session.")
else:
    st.info("Enable **Load per-stock delivery data** in the sidebar to fetch this section. It sends sequential requests to NSE to avoid excessive request rates.")

st.caption("Source: NSE India endpoints used by the supplied script. Endpoints are unofficial, can change or block automated access, and may return delayed or incomplete data. Verify important figures on NSE before acting. This dashboard is for information/education, not a trading signal or investment recommendation.")
