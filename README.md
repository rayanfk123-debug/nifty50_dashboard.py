# Nifty 50 Institutional Flow Dashboard

A Streamlit dashboard adapted from the supplied `nifty50_flows.py` script. It keeps the same NSE data areas (Nifty 50 constituents, FII/DII cash-market activity, bulk/block/short deals, and per-stock delivery/order-book data) and adds interactive charts, stock filters, refresh, caching, and CSV downloads.

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create/activate a virtual environment (recommended).
4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the dashboard:

   ```bash
   streamlit run app.py
   ```

6. Streamlit will print a local URL (usually `http://localhost:8501`). Open it in your browser.

## Preview without live NSE data

Use **Preview with sample data** in the sidebar. Sample figures are illustrative and are not current prices or market activity.

## Notes and limitations

- The original script's NSE endpoints are unofficial website endpoints, not a guaranteed public API. NSE may change, rate-limit, or block them.
- The dashboard caches most data for 5 minutes and delivery data for 10 minutes. Use **Refresh NSE data** to clear the cache.
- Delivery data is optional because it can require up to 50 sequential requests. Enable it only when needed.
- The FII/DII endpoint response is displayed in its returned field structure; check its date and units before interpreting it.
- This is an informational/educational tool, not investment advice or a trading signal.
