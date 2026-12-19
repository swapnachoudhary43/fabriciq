# LATER: login, database, dye-lot tracking, Tally/Excel column mapping, supplier bill reading, WhatsApp bot, AI images
import json
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="FabricIQ", page_icon="🧵", layout="wide")

PRODUCTS = ["Kurta", "Saree", "Shirt", "Lehenga", "Jeans"]
SIZES, CITIES = ["S", "M", "L", "XL"], ["Delhi", "Mumbai", "Jaipur", "Surat", "Kolkata"]
SEASON_MONTHS = {"Diwali": [10, 11], "Wedding": [11, 12, 1, 2], "Summer": [4, 5, 6], "Eid": [3, 4, 5]}
MONTH_W = {1: 1.25, 2: 1.20, 3: 0.95, 4: 0.70, 5: 0.60, 6: 0.55, 7: 0.62, 8: 0.75, 9: 0.90, 10: 1.50, 11: 1.65, 12: 1.35}
SIZE_W = {"S": 0.15, "M": 0.35, "L": 0.32, "XL": 0.18}
CITY_W = {"Delhi": 0.24, "Mumbai": 0.26, "Jaipur": 0.16, "Surat": 0.18, "Kolkata": 0.16}
CATALOG = {
    "Kurta": (2.5, 180, 650, 1299, 800, (40, 90, 70, 25)),
    "Saree": (5.5, 350, 1800, 3499, 400, (20, 55, 40, 15)),
    "Shirt": (1.6, 220, 550, 999, 900, (50, 120, 95, 30)),
    "Lehenga": (8.0, 450, 4500, 8999, 150, (8, 18, 12, 6)),
    "Jeans": (1.4, 280, 700, 1499, 700, (35, 80, 60, 22)),
}
WASTAGE, PROD_DAYS, SEED = 0.08, 14, 42
SUGGESTED = [
    "How much fabric should we buy?",
    "Which size needs the most production?",
    "Which city should get the most units?",
    "How much do we save versus last year + 20%?",
    "इस सीज़न कितना कपड़ा खरीदें?",
]

st.markdown(
    """
    <style>
      #MainMenu, footer {visibility: hidden;}
      .stApp {background: #f3f6f7;}
      .block-container {padding-top: 1rem; padding-bottom: 2.4rem; max-width: 1240px;}
      h1, h2, h3 {letter-spacing: -0.03em;}
      .hero {
        background: linear-gradient(135deg, #0d2f3a 0%, #1b5363 58%, #c4a15a 160%);
        color: white; border-radius: 18px; padding: 1.35rem 1.5rem 1.2rem; margin-bottom: 1rem;
      }
      .hero .kicker {letter-spacing: 0.12em; text-transform: uppercase; font-size: 0.74rem; opacity: 0.78;}
      .hero h1 {color: white; margin: 0.2rem 0 0.35rem 0; font-size: 2.15rem;}
      .hero p {margin: 0; color: #e7eef0; font-size: 1.02rem;}
      .chip {display:inline-block; background: rgba(255,255,255,0.12); color: white; border: 1px solid rgba(255,255,255,0.18);
             border-radius: 999px; padding: 0.16rem 0.7rem; margin: 0.75rem 0.35rem 0 0; font-size: 0.84rem;}
      .decision {background: white; border: 1px solid #e1e8ea; border-left: 5px solid #c4a15a; border-radius: 12px;
                 padding: 0.85rem 1rem; margin: 0.2rem 0 1rem 0;}
      .decision strong {color: #0d2f3a;}
      .answer {background: white; border: 1px solid #d9e3e6; border-radius: 14px; padding: 1rem 1.1rem; margin-top: 0.6rem;}
      .muted {color: #5c6b73; font-size: 0.88rem;}
      div[data-testid="stMetric"] {background: white; border: 1px solid #e1e8ea; border-radius: 14px; padding: 0.8rem 0.95rem;
                                  box-shadow: 0 8px 20px rgba(13,47,58,0.04);}
      section[data-testid="stSidebar"] {background: #0d2f3a;}
      section[data-testid="stSidebar"] h3, section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] label,
      section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"], section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {color: #eef4f5 !important;}
      section[data-testid="stSidebar"] input, section[data-testid="stSidebar"] textarea,
      section[data-testid="stSidebar"] [data-baseweb="select"] span, section[data-testid="stSidebar"] [data-baseweb="select"] div {color: #1b2428 !important;}
      section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {background: #ffffff;}
    </style>
    """,
    unsafe_allow_html=True,
)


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
            yearly = yearly_totals(df[(df["size"] == size) & (df["city"] == city)])
            avg = float(yearly.mean()) if len(yearly) else 0.0
            fc = avg * trend_of(yearly)
            rows.append({"size": size, "city": city, "forecast": fc})
    return pd.DataFrame(rows)


def last_year_by_size(sales, product, season):
    df = season_slice(sales, product, season)
    last = int(df["year"].max()) if len(df) else 2026
    return df[df["year"] == last].groupby("size")["units"].sum().reindex(SIZES).fillna(0)


def gemini_key():
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
        if key:
            return str(key)
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "")


def ask_gemini(question, payload):
    from google import genai
    client = genai.Client(api_key=gemini_key())
    prompt = (
        "You are the FabricIQ factory advisor for a clothing manufacturer in India. "
        "Answer only from the plan numbers given. Keep it short and specific. "
        "Reply in the language the user wrote in. Never invent figures. "
        "If a number is not in the plan, say it is not in the current plan.\n\n"
        f"Question: {question}\n\nPlan: {json.dumps(payload, ensure_ascii=False)}"
    )
    last_error = None
    for model in ("gemini-2.5-flash", "gemini-flash-latest"):
        try:
            response = client.models.generate_content(model=model, contents=prompt)
            text = (response.text or "").strip()
            if text:
                return text
        except Exception as exc:
            last_error = exc
    raise RuntimeError(last_error or "No answer returned")


sales = make_sales()
with st.sidebar:
    st.markdown("### FabricIQ")
    st.caption("Season planning for apparel")
    st.markdown("**Planning inputs**")
    product = st.selectbox("Product", PRODUCTS)
    season = st.selectbox("Season", list(SEASON_MONTHS))
    peak = st.date_input("Festival peak date", value=date(2027, 10, 20))
    lead = st.number_input("Supplier lead time (days)", min_value=1, max_value=120, value=21)
    uploaded = st.file_uploader("Sales history CSV", type=["csv"])
    st.caption("year, month, product, size, city, units")
    if uploaded is not None:
        try:
            up = pd.read_csv(uploaded)
            need = {"year", "month", "product", "size", "city", "units"}
            if need.issubset(up.columns):
                sales = up[list(need)].copy()
                st.success("Using uploaded sales history")
            else:
                st.error("CSV needs columns: year, month, product, size, city, units")
        except Exception as exc:
            st.error(f"Could not read CSV: {exc}")

mpp, fab_rate, cost, price, _, stock_t = CATALOG[product]
stock = pd.Series(stock_t, index=SIZES, dtype=float)
grid = forecast_grid(sales, product, season)
by_size = grid.groupby("size")["forecast"].sum().reindex(SIZES)
by_city = grid.groupby("city")["forecast"].sum().reindex(CITIES)
fc_units = float(by_size.sum())
produce = (by_size - stock).clip(lower=0)
fabric_m = max(0.0, fc_units * mpp * (1 + WASTAGE) - float(stock.sum()) * mpp)
fabric_cost = fabric_m * fab_rate
order_by = peak - timedelta(days=int(lead) + PROD_DAYS)
trend = trend_of(yearly_totals(season_slice(sales, product, season)))
late = order_by < date.today()

last_sz = last_year_by_size(sales, product, season)
guess_sz = last_sz * 1.20
guess_over = (guess_sz - by_size).clip(lower=0)
guess_short = (by_size - guess_sz).clip(lower=0)
over_rs = float((guess_over * cost).sum())
hold_rs = over_rs * 0.25
stockout_rs = float((guess_short * (price - cost)).sum())
saved = over_rs + hold_rs + stockout_rs

history = sales[sales["product"] == product].groupby(["year", "month"], as_index=False)["units"].sum()
history["period"] = pd.to_datetime(dict(year=history["year"], month=history["month"], day=1))
history = history.set_index("period")["units"]

ship = pd.DataFrame(index=SIZES, columns=CITIES, dtype=float)
for size in SIZES:
    part = grid[grid["size"] == size].set_index("city")["forecast"].reindex(CITIES)
    share = part / part.sum() if part.sum() else part * 0
    ship.loc[size] = (share * produce[size]).round(0)

with st.sidebar:
    st.divider()
    st.markdown("**Selected style**")
    st.caption(f"{mpp} m per piece · {inr(fab_rate)} / m")
    st.caption(f"Cost {inr(cost)} · Price {inr(price)}")
    st.caption(f"Stock on hand {int(stock.sum())} pcs")
    st.caption("One forecast updates every department.")

st.markdown(
    f"""
    <div class="hero">
      <div class="kicker">Apparel manufacturing · India</div>
      <h1>FabricIQ</h1>
      <p>One season forecast for buying, production, dispatch, and promotions.</p>
      <span class="chip">{product}</span>
      <span class="chip">{season}</span>
      <span class="chip">Peak {peak.strftime("%d %b %Y")}</span>
      <span class="chip">Lead time {int(lead)} days</span>
      <span class="chip">Trend {trend:.2f}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

decision = (
    f"Order {fabric_m:,.0f} m of fabric by {order_by.strftime('%d %b %Y')}, "
    f"cut {int(produce.sum()):,} pieces, and dispatch by city share. "
    f"This plan saves {inr(saved)} against last year + 20%."
)
if late:
    decision = (
        f"The order-by date {order_by.strftime('%d %b %Y')} has already passed. "
        f"Buy {fabric_m:,.0f} m now and protect the {peak.strftime('%d %b %Y')} peak."
    )
st.markdown(f'<div class="decision"><strong>Decision for this plan.</strong> {decision}</div>', unsafe_allow_html=True)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Forecast units", f"{fc_units:,.0f}", f"Range {fc_units * 0.85:,.0f}–{fc_units * 1.15:,.0f}")
k2.metric("Fabric to buy", f"{fabric_m:,.0f} m", inr(fabric_cost))
k3.metric("Order-by date", order_by.strftime("%d %b %Y"), "Late" if late else "On schedule", delta_color="inverse" if late else "normal")
k4.metric("Saved vs last-year plan", inr(saved))

tab_over, tab_buy, tab_make, tab_ship, tab_promo, tab_save, tab_ask = st.tabs(
    ["Overview", "Buying", "Production", "Dispatch", "Promotions", "Savings", "Ask FabricIQ"]
)

with tab_over:
    left, right = st.columns((1.35, 1))
    with left:
        st.subheader("Monthly sales history")
        st.line_chart(history, height=260)
        st.caption(f"{product} units across all sizes and cities, 2024–2026.")
    with right:
        st.subheader("Forecast by size")
        st.bar_chart(by_size.round(0), height=260)
        st.caption("Season forecast after the clipped year-on-year trend.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Cut after stock", f"{int(produce.sum()):,} pcs")
    c2.metric("Top city", by_city.idxmax(), f"{by_city.max() / max(fc_units, 1):.0%} of forecast")
    c3.metric("Stock on hand", f"{int(stock.sum())} pcs")
    st.subheader("Forecast by city")
    st.bar_chart(by_city.round(0), height=220)

with tab_buy:
    st.subheader(f"Fabric requirement · {product} · {season}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Fabric metres", f"{fabric_m:,.1f} m")
    c2.metric("Fabric cost", inr(fabric_cost))
    c3.metric("Finished stock on hand", f"{int(stock.sum())} pcs")
    st.dataframe(pd.DataFrame({
        "Item": ["Forecast units", "Metres per piece", "Wastage", "Stock on hand", "Fabric to buy", "Fabric rate", "Fabric cost"],
        "Value": [f"{fc_units:,.0f}", f"{mpp} m", "8%", f"{int(stock.sum())} pcs", f"{fabric_m:,.1f} m", f"{inr(fab_rate)} / m", inr(fabric_cost)],
    }), width="stretch", hide_index=True)
    if late:
        st.error(f"Order-by date {order_by.strftime('%d %b %Y')} has already passed.")
    else:
        st.success(f"Place the fabric order by {order_by.strftime('%d %b %Y')}.")

with tab_make:
    st.subheader("Production by size")
    st.caption("Units to produce = forecast − stock, never below zero.")
    make_df = pd.DataFrame({
        "Forecast": by_size.round(0), "Stock": stock, "Produce": produce.round(0),
        "Low": (by_size * 0.85).round(0), "High": (by_size * 1.15).round(0),
    })
    st.dataframe(make_df, width="stretch")
    st.bar_chart(make_df["Produce"])

with tab_ship:
    st.subheader("Dispatch by city")
    st.dataframe(ship, width="stretch")
    st.bar_chart(ship.sum().rename("Units"))
    st.caption("Each city receives production in proportion to its share of the size forecast.")

with tab_promo:
    st.subheader("Promotion review")
    promo_rows = []
    for name in PRODUCTS:
        units = float(forecast_grid(sales, name, season)["forecast"].sum())
        on_hand = float(sum(CATALOG[name][5]))
        tr = trend_of(yearly_totals(season_slice(sales, name, season)))
        action = []
        if on_hand > 0 and tr > 1:
            action.append("Promote")
        if units > 0 and on_hand > 1.5 * units:
            action.append("Slow-moving: small discount now")
        promo_rows.append({"Product": name, "Stock": int(on_hand), "Forecast": round(units), "Trend": round(tr, 2), "Action": "; ".join(action) or "Hold"})
    st.dataframe(pd.DataFrame(promo_rows), width="stretch", hide_index=True)

with tab_save:
    st.subheader("Forecast versus last year + 20%")
    cmp = pd.DataFrame({
        "Plan units": [float(guess_sz.sum()), fc_units],
        "Overstock units": [float(guess_over.sum()), 0.0],
        "Overstock": [over_rs, 0.0],
        "Holding cost": [hold_rs, 0.0],
        "Stockout units": [float(guess_short.sum()), 0.0],
        "Stockout": [stockout_rs, 0.0],
        "Total miss": [saved, 0.0],
    }, index=["Last year + 20%", "This forecast"])
    st.metric("Saved versus last-year plan", inr(saved))
    show = cmp.copy()
    for col in ["Overstock", "Holding cost", "Stockout", "Total miss"]:
        show[col] = show[col].map(inr)
    st.dataframe(show.round(0), width="stretch")

payload = {
    "product": product, "season": season, "peak": peak.isoformat(), "lead_days": int(lead),
    "forecast_units": round(fc_units, 1), "forecast_range": [round(fc_units * 0.85, 1), round(fc_units * 1.15, 1)],
    "trend": round(trend, 3), "fabric_m": round(fabric_m, 1), "fabric_cost": round(fabric_cost, 0),
    "order_by": order_by.isoformat(), "order_by_passed": late,
    "stock": {k: int(v) for k, v in stock.to_dict().items()},
    "produce_by_size": {k: round(float(v), 1) for k, v in produce.to_dict().items()},
    "forecast_by_size": {k: round(float(v), 1) for k, v in by_size.to_dict().items()},
    "forecast_by_city": {k: round(float(v), 1) for k, v in by_city.to_dict().items()},
    "dispatch": ship.fillna(0).astype(int).to_dict(),
    "saved_vs_last_year_plan": round(saved, 0),
    "overstock_rupees": round(over_rs, 0), "holding_rupees": round(hold_rs, 0), "stockout_rupees": round(stockout_rs, 0),
}

if "qa_log" not in st.session_state:
    st.session_state.qa_log = []
if "draft_q" not in st.session_state:
    st.session_state.draft_q = ""

with tab_ask:
    st.subheader("Ask FabricIQ")
    st.caption("Ask in Hindi or English. Answers use only the numbers on this plan.")
    row1, row2 = st.columns(3), st.columns(2)
    for i, prompt in enumerate(SUGGESTED):
        target = row1[i] if i < 3 else row2[i - 3]
        if target.button(prompt, key=f"suggest_{i}"):
            st.session_state.draft_q = prompt
    question = st.text_input("Question", value=st.session_state.draft_q, placeholder="How much fabric should we buy for this season?")
    ask = st.button("Get answer", type="primary")
    if ask and question.strip():
        if not gemini_key():
            st.info("Add GEMINI_API_KEY to enable answers.")
        else:
            try:
                with st.spinner("Reading the current plan..."):
                    answer = ask_gemini(question.strip(), payload)
                st.session_state.qa_log.insert(0, {"q": question.strip(), "a": answer})
                st.session_state.draft_q = ""
            except Exception as exc:
                st.error(f"Advisor unavailable: {exc}")
    for item in st.session_state.qa_log[:5]:
        st.markdown(f'<div class="answer"><div class="muted">Question</div><strong>{item["q"]}</strong><div class="muted" style="margin-top:0.7rem;">Answer</div>{item["a"]}</div>', unsafe_allow_html=True)
