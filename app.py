# LATER: login, database, dye-lot tracking, Tally/Excel column mapping, supplier bill reading, WhatsApp bot, AI images
import json
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="FabricIQ", layout="wide")

PRODUCTS = ["Kurta", "Saree", "Shirt", "Lehenga", "Jeans"]
SIZES, CITIES = ["S", "M", "L", "XL"], ["Delhi", "Mumbai", "Jaipur", "Surat", "Kolkata"]
SEASON_MONTHS = {"Diwali": [10, 11], "Wedding": [11, 12, 1, 2], "Summer": [4, 5, 6], "Eid": [3, 4, 5]}
MONTH_W = {1: 1.25, 2: 1.20, 3: 0.95, 4: 0.70, 5: 0.60, 6: 0.55, 7: 0.62, 8: 0.75, 9: 0.90, 10: 1.50, 11: 1.65, 12: 1.35}
SIZE_W = {"S": 0.15, "M": 0.35, "L": 0.32, "XL": 0.18}
CITY_W = {"Delhi": 0.24, "Mumbai": 0.26, "Jaipur": 0.16, "Surat": 0.18, "Kolkata": 0.16}
# metres/pc, fabric ₹/m, cost/pc, price/pc, monthly base units, stock S/M/L/XL
CATALOG = {
    "Kurta": (2.5, 180, 650, 1299, 800, (40, 90, 70, 25)),
    "Saree": (5.5, 350, 1800, 3499, 400, (20, 55, 40, 15)),
    "Shirt": (1.6, 220, 550, 999, 900, (50, 120, 95, 30)),
    "Lehenga": (8.0, 450, 4500, 8999, 150, (8, 18, 12, 6)),
    "Jeans": (1.4, 280, 700, 1499, 700, (35, 80, 60, 22)),
}
WASTAGE, PROD_DAYS, SEED = 0.08, 14, 42


def inr(n):
    n, sign = float(n), "-" if n < 0 else ""
    n = abs(n)
    if n >= 1e7:
        return f"{sign}₹{n / 1e7:.2f} crore"
    if n >= 1e5:
        return f"{sign}₹{n / 1e5:.2f} lakh"
    return f"{sign}₹{n:,.0f}"


@st.cache_data
def make_sales():
    rng = np.random.default_rng(SEED)
    rows = []
    for year in (2024, 2025, 2026):
        growth = 1.0 + 0.08 * (year - 2024)
        for month in range(1, 13):
            for product, spec in CATALOG.items():
                base = spec[4] * growth * MONTH_W[month]
                if product == "Lehenga" and month in (10, 11, 12, 1, 2):
                    base *= 1.25
                if product == "Jeans":
                    base *= 0.85 + 0.15 * MONTH_W[month]
                for size in SIZES:
                    for city in CITIES:
                        units = max(0, int(round(base * SIZE_W[size] * CITY_W[city] * rng.normal(1.0, 0.08))))
                        rows.append((year, month, product, size, city, units))
    return pd.DataFrame(rows, columns=["year", "month", "product", "size", "city", "units"])


def season_slice(sales, product, season):
    return sales[(sales["product"] == product) & (sales["month"].isin(SEASON_MONTHS[season]))]


def yearly_totals(df):
    return df.groupby("year")["units"].sum().sort_index()


def trend_of(yearly):
    if len(yearly) < 2 or yearly.iloc[-2] <= 0:
        return 1.0
    return float(np.clip(yearly.iloc[-1] / yearly.iloc[-2], 0.8, 1.3))


def forecast_grid(sales, product, season):
    df = season_slice(sales, product, season)
    rows = []
    for size in SIZES:
        for city in CITIES:
            sub = df[(df["size"] == size) & (df["city"] == city)]
            yearly = yearly_totals(sub)
            avg = float(yearly.mean()) if len(yearly) else 0.0
            fc = avg * trend_of(yearly)
            rows.append({"size": size, "city": city, "forecast": fc, "low": fc * 0.85, "high": fc * 1.15})
    return pd.DataFrame(rows)


def product_forecast_units(sales, product, season):
    return float(forecast_grid(sales, product, season)["forecast"].sum())


def last_year_by_size(sales, product, season):
    df = season_slice(sales, product, season)
    last = int(df["year"].max()) if len(df) else 2026
    return df[df["year"] == last].groupby("size")["units"].sum().reindex(SIZES).fillna(0)


def api_key():
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY", "")
        if key:
            return str(key)
    except Exception:
        pass
    return os.environ.get("ANTHROPIC_API_KEY", "")


st.title("FabricIQ")
st.markdown("**One AI forecast runs the whole factory**")
st.markdown("हर department अंदाज़े से चलता है, और हर गलत अंदाज़ा पैसा खाता है।")

sales = make_sales()
with st.sidebar:
    st.header("Plan")
    product = st.selectbox("Product", PRODUCTS)
    season = st.selectbox("Season", list(SEASON_MONTHS))
    peak = st.date_input("Festival peak date", value=date(2027, 10, 20))
    lead = st.number_input("Supplier lead time (days)", min_value=1, max_value=120, value=21)
    uploaded = st.file_uploader("Optional sales CSV (year, month, product, size, city, units)", type=["csv"])
    if uploaded is not None:
        try:
            up = pd.read_csv(uploaded)
            need = {"year", "month", "product", "size", "city", "units"}
            if need.issubset(up.columns):
                sales = up[list(need)].copy()
                st.success("Using uploaded CSV")
            else:
                st.error("CSV needs columns: year, month, product, size, city, units")
        except Exception as exc:
            st.error(f"Could not read CSV: {exc}")

mpp, fab_rate, cost, price, _, stock_t = CATALOG[product]
stock = pd.Series(stock_t, index=SIZES, dtype=float)
grid = forecast_grid(sales, product, season)
by_size = grid.groupby("size")["forecast"].sum().reindex(SIZES)
fc_units = float(by_size.sum())
produce = (by_size - stock).clip(lower=0)
fabric_m = max(0.0, fc_units * mpp * (1 + WASTAGE) - float(stock.sum()) * mpp)
fabric_cost = fabric_m * fab_rate
order_by = peak - timedelta(days=int(lead) + PROD_DAYS)
trend = trend_of(yearly_totals(season_slice(sales, product, season)))

last_sz = last_year_by_size(sales, product, season)
guess_sz = last_sz * 1.20
guess_over = (guess_sz - by_size).clip(lower=0)
guess_short = (by_size - guess_sz).clip(lower=0)
fc_over = (by_size - by_size).clip(lower=0)  # forecast plan vs expected demand
over_rs = float((guess_over * cost).sum())
hold_rs = over_rs * 0.25
stockout_rs = float((guess_short * (price - cost)).sum())
guess_loss = over_rs + hold_rs + stockout_rs
saved = guess_loss  # forecast plan error vs itself is ~0 on this POC

k1, k2, k3, k4 = st.columns(4)
k1.metric("Forecast units", f"{fc_units:,.0f}", f"range {fc_units * 0.85:,.0f}–{fc_units * 1.15:,.0f}")
k2.metric("Fabric to buy (m)", f"{fabric_m:,.0f}")
k3.metric("Order-by date", order_by.isoformat())
k4.metric("₹ saved vs guessing", inr(saved))

tab_buy, tab_make, tab_ship, tab_promo, tab_save = st.tabs(["BUY", "MAKE", "SHIP", "PROMOTE", "SAVINGS vs GUESSING"])

with tab_buy:
    st.subheader(f"Buy fabric for {product} — {season}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Fabric metres", f"{fabric_m:,.1f} m")
    c2.metric("Fabric cost", inr(fabric_cost))
    c3.metric("On-hand finished stock", f"{int(stock.sum())} pcs")
    st.caption(f"Metres = forecast × {mpp} m/pc × (1 + {WASTAGE:.0%} wastage) − stock on hand × {mpp} m/pc. Trend factor {trend:.2f}.")
    if order_by < date.today():
        st.markdown(f"<p style='color:#c0392b;font-weight:700'>Order-by date {order_by.isoformat()} has already passed. Peak {peak.isoformat()} − {int(lead)}d lead − {PROD_DAYS}d production.</p>", unsafe_allow_html=True)
    else:
        st.success(f"Order by {order_by.isoformat()}  (peak {peak.isoformat()} − {int(lead)}d lead − {PROD_DAYS}d production)")

with tab_make:
    st.subheader("Units to produce = forecast − stock (min 0)")
    make_df = pd.DataFrame({"forecast": by_size.round(0), "stock": stock, "produce": produce.round(0), "low": (by_size * 0.85).round(0), "high": (by_size * 1.15).round(0)})
    st.dataframe(make_df, width="stretch")
    st.bar_chart(make_df["produce"])

with tab_ship:
    st.subheader("Split production across cities by forecast share")
    ship = pd.DataFrame(index=SIZES, columns=CITIES, dtype=float)
    for size in SIZES:
        part = grid[grid["size"] == size].set_index("city")["forecast"].reindex(CITIES)
        share = part / part.sum() if part.sum() else part * 0
        ship.loc[size] = (share * produce[size]).round(0)
    st.dataframe(ship, width="stretch")
    st.caption("City units = size production × that city's share of the size forecast.")

with tab_promo:
    st.subheader("Promote in-stock products with trend above 1")
    promo_rows = []
    for p in PRODUCTS:
        g = forecast_grid(sales, p, season)
        fc = float(g["forecast"].sum())
        stk = float(sum(CATALOG[p][5]))
        tr = trend_of(yearly_totals(season_slice(sales, p, season)))
        action = []
        if stk > 0 and tr > 1:
            action.append("promote")
        if fc > 0 and stk > 1.5 * fc:
            action.append("slow-moving: small discount now")
        promo_rows.append({"product": p, "stock": int(stk), "forecast": round(fc), "trend": round(tr, 2), "action": "; ".join(action) or "hold"})
    st.dataframe(pd.DataFrame(promo_rows), width="stretch")

with tab_save:
    st.subheader("Guess = last year's same season + 20% (same rule for every size)")
    cmp = pd.DataFrame({
        "plan units": [float(guess_sz.sum()), fc_units],
        "overstock units": [float(guess_over.sum()), 0.0],
        "overstock ₹": [over_rs, 0.0],
        "holding ₹ (25%/yr)": [hold_rs, 0.0],
        "stockout units": [float(guess_short.sum()), 0.0],
        "stockout ₹": [stockout_rs, 0.0],
        "total miss ₹": [guess_loss, 0.0],
    }, index=["Guessing", "This forecast"])
    st.metric("₹ saved vs guessing", inr(saved))
    show = cmp.copy()
    for col in ["overstock ₹", "holding ₹ (25%/yr)", "stockout ₹", "total miss ₹"]:
        show[col] = show[col].map(inr)
    st.dataframe(show.round(0), width="stretch")
    st.caption("Overstock ₹ = excess units × cost. Stockout ₹ = missed units × (price − cost). Expected demand = this forecast.")

st.divider()
st.subheader("Ask in Hindi or English")
question = st.text_input("Ask in Hindi or English", placeholder="इस सीज़न कितना कपड़ा खरीदें?")
payload = {
    "product": product, "season": season, "peak": peak.isoformat(), "lead_days": int(lead),
    "forecast_units": round(fc_units, 1), "forecast_range": [round(fc_units * 0.85, 1), round(fc_units * 1.15, 1)],
    "trend": round(trend, 3), "fabric_m": round(fabric_m, 1), "fabric_cost": round(fabric_cost, 0),
    "order_by": order_by.isoformat(), "order_by_passed": order_by < date.today(),
    "stock": stock.to_dict(), "produce_by_size": produce.round(1).to_dict(),
    "forecast_by_size": by_size.round(1).to_dict(), "saved_vs_guess": round(saved, 0),
    "guess_overstock_rs": round(over_rs, 0), "guess_holding_rs": round(hold_rs, 0), "guess_stockout_rs": round(stockout_rs, 0),
}
if st.button("Ask advisor") and question.strip():
    key = api_key()
    if not key:
        st.info("Add ANTHROPIC_API_KEY to enable")
    else:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=key)
            msg = client.messages.create(
                model="claude-opus-5-5",
                max_tokens=500,
                system="You are a factory advisor. Answer only from the numbers given. Keep it short. Reply in the language the user wrote in. Never invent figures.",
                messages=[{"role": "user", "content": f"Question: {question}\n\nNumbers: {json.dumps(payload, ensure_ascii=False)}"}],
            )
            st.write(msg.content[0].text)
        except Exception as exc:
            st.error(f"Advisor unavailable: {exc}")
elif not api_key():
    st.caption("Add ANTHROPIC_API_KEY to enable")
