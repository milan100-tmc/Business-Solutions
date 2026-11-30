import io
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import analysis as A

HERE = Path(__file__).parent
st.set_page_config(page_title="Cashback Analytics Case Study", layout="wide")
INK, GREEN, CORAL, SAND, GREY, GOLD = "#14213D", "#0B6E4F", "#E4572E", "#F4F1EA", "#9AA7B0", "#D9A441"
st.markdown(f"""<style>
.block-container{{padding-top:1.2rem;max-width:1240px}}
.hero{{background:linear-gradient(120deg,{INK},{GREEN});border-radius:10px;padding:22px 26px;color:#fff;margin-bottom:14px}}
.hero h1{{color:#fff;margin:0;font-size:1.8rem}}.hero p{{margin:4px 0 0;color:#dfe9e4;font-size:.95rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:6px 0 14px}}
.kpi{{border:1px solid #E1E4E8;border-radius:10px;padding:12px 14px;background:#fff}}.kpi small{{color:#5b6670;display:block}}
.kpi b{{display:block;font-size:1.5rem;color:{INK};line-height:1.3}}.kpi i{{font-style:normal;font-size:.85rem;color:#5b6670}}
</style>
<div class="hero"><h1>Cashback Analytics Case Study</h1>
<p>Growth, unit economics and retention for a cashback and coupon app | synthetic data built for this exercise</p></div>""", unsafe_allow_html=True)


@st.cache_data
def raw():
    return A.load(HERE / "data")


U0, M, C0, O0, B = raw()
ALL = "All markets"
with st.sidebar:
    st.markdown("### View")
    scope = st.selectbox("Market", [ALL, "FR", "ES", "US"], help="Filters users, clicks and orders on every page except the cashback boost analysis.")
U = U0 if scope == ALL else U0[U0.country == scope]
C = C0[C0.user_id.isin(U.user_id)] if scope != ALL else C0
O = O0[O0.user_id.isin(U.user_id)] if scope != ALL else O0
T = A.user_table(U, O, M); conf = O[O.status == "confirmed"]
E = lambda x: f"EUR {x:,.0f}"


def kpis(items):
    st.markdown('<div class="grid">' + "".join(f'<div class="kpi"><small>{a}</small><b>{b}</b><i>{c}</i></div>' for a, b, c in items) + "</div>", unsafe_allow_html=True)


def show(df, pct=(), money=(), dec=(), height="content"):
    d = df.copy(); cfg = {}
    for c in pct: d[c] = d[c] * 100; cfg[c] = st.column_config.NumberColumn(c, format="%.1f%%")
    for c in money: cfg[c] = st.column_config.NumberColumn(c, format="%.0f")
    for c in dec: cfg[c] = st.column_config.NumberColumn(c, format="%.2f")
    st.dataframe(d, hide_index=True, width="stretch", column_config=cfg, height=height)


def lay(fig, h=340):
    fig.update_layout(height=h, plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=70), legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None), title=None); return fig


def head(title, question, answer):
    st.title(title)
    with st.container(border=True):
        st.markdown(f"**Question.** {question}"); st.markdown(f"**Answer.** {answer}")
    st.caption("Synthetic data created for this case study. It is not Joko data.")


def ct(t): st.markdown(f"**{t}**")


@st.cache_data
def results(scope_key):
    return None


@st.cache_data
def model_res(scope_key):
    return A.fit_models(A.user_table(U, O, M))


# ---------------- computed facts used on several pages ----------------
PB = A.payback(T, O); ME = A.merchant_econ(M, C, O); BE = A.boost_eval(B, O0, M)
def us_share(a, b): s = U0[(U0.signup_date >= a) & (U0.signup_date < b)]; return (s.country == "US").mean()
us_first, us_last = us_share(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-04-01")), us_share(pd.Timestamp("2026-09-01"), pd.Timestamp("2026-12-01"))


def home():
    nopay = PB[PB.payback_month.isna() & (PB.cac > 0)]; unrec = (nopay.users * (nopay.cac - nopay.net_180d)).clip(lower=0).sum()
    neg = ME[ME.net < 0]; judged = BE[BE.verdict != "Too few orders to judge"]; lost = (judged.verdict == "Lost money").sum()
    MR = model_res(scope); fn = A.funnel(T, C).iloc[0]; rate = fn.repeated / fn.eligible
    d = MR["deciles"]; low, high = d[d.decile <= 3].repeat_rate.mean(), d[d.decile >= 8].repeat_rate.mean()
    st.info("**Synthetic data.** Every number here comes from data I generated for this case study, with patterns an analyst would investigate. It is not Joko data. Use the menu on the left for the detail pages.")
    c1, c2, c3 = st.columns(3)
    with c1.container(border=True):
        st.subheader("1 | The problem")
        st.markdown(f"""- Growth is moving to the US: US users went from **{us_first:.0%}** of signups in early 2025 to **{us_last:.0%}** now.
- **{len(nopay)}** of {len(PB)} country and channel groups do not earn back their acquisition cost within 6 months.
- **{len(neg)}** merchants lose money on every order, and **{lost}** of {len(judged)} measurable cashback boosts lost money.
- Only **{rate:.0%}** of first-time buyers buy again within 30 days.""")
    with c2.container(border=True):
        st.subheader("2 | What we did")
        st.markdown("""- Built the funnel from signup to repeat purchase, and cohort retention by month.
- Measured **payback**: net revenue per user against acquisition cost, by channel and country.
- Ranked merchants by **net revenue per click** (commission minus cashback).
- Tested each **cashback boost** against its own prior period and peer merchants.
- Trained a **repeat-purchase model** on a time-based split, and added a read-only **SQL explorer**.""")
    with c3.container(border=True):
        st.subheader("3 | The result")
        st.markdown(f"""- **Acquisition:** the groups that do not pay back leave about **{E(unrec)}** unrecovered after 6 months. US paid social and US influencer are the weakest, recovering under a third of their cost.
- **Merchants:** the loss-making merchants cost **{E(-neg.net.sum())}**; renegotiate cashback or stop promoting them.
- **Boosts:** no multiplier pays back on average, and 3x boosts lose the most. Cap boosts at 1.5x and test them against a holdout group.
- **Retention:** the model separates users well enough to prioritise: {low:.0%} repeat in the lowest 3 deciles against {high:.0%} in the top 3.""")
    st.markdown("#### Overview")
    net = conf.net.sum(); kpis([("Users", f"{len(U):,}", f"{(T.first_order_date.notna()).mean():.0%} made a purchase"), ("Confirmed orders", f"{len(conf):,}", f"GMV {E(conf.order_value.sum())}"),
          ("Net revenue", E(net), "commission minus cashback"), ("Net revenue per order", f"EUR {net/len(conf):.2f}", f"cashback is {conf.cashback_paid.sum()/conf.commission.sum():.0%} of commission"), ("30-day repeat rate", f"{rate:.0%}", "of first-time buyers")])
    a, b = st.columns(2)
    with a:
        ct("Net revenue by month and market (EUR)")
        m = conf.assign(month=conf.order_date.dt.to_period("M").astype(str)).merge(U0[["user_id", "country"]], on="user_id").groupby(["month", "country"]).net.sum().reset_index()
        st.plotly_chart(lay(px.bar(m, x="month", y="net", color="country", color_discrete_map={"FR": INK, "ES": GOLD, "US": CORAL}, labels={"net": "EUR", "month": "", "country": ""}), 300), width="stretch")
    with b:
        ct("New users by month and market")
        s = U0.assign(month=U0.signup_date.dt.to_period("M").astype(str)).groupby(["month", "country"]).size().reset_index(name="users")
        st.plotly_chart(lay(px.bar(s, x="month", y="users", color="country", color_discrete_map={"FR": INK, "ES": GOLD, "US": CORAL}, labels={"month": "", "country": ""}), 300), width="stretch")
    st.markdown("#### Where to look next")
    show(pd.DataFrame([["Funnel", "Where do users drop between signup and repeat purchase?"], ["Retention", "How fast do cohorts fade?"], ["Acquisition payback", "Which channels earn back their cost, and when?"],
                       ["Merchant economics", "Which merchants make or lose money?"], ["Cashback boosts", "Did each boost pay for itself?"], ["Repeat-purchase model", "Who is likely to buy again, and what drives it?"],
                       ["Ask the data", "Query the data with SQL or a plain-English question"], ["Definitions", "How every metric is calculated"]], columns=["Page (left menu)", "Question it answers"]))


def p_funnel():
    by = st.radio("Split by", ["country", "channel", "platform"], horizontal=True)
    f = A.funnel(T, C, by); tot = A.funnel(T, C).iloc[0]
    head("Funnel", "Where do users drop out between signup and a second purchase?",
         f"Of {tot.signups:,.0f} signups, {tot.onboarded/tot.signups:.0%} finish onboarding, {tot.clicked/tot.signups:.0%} click out to a merchant, {tot.ordered/tot.signups:.0%} make a confirmed purchase, and {tot.repeated/tot.eligible:.0%} of eligible buyers buy again within 30 days. The biggest loss is between click-out and purchase.")
    for c in ["onboarded", "clicked", "ordered"]: f[c + "_rate"] = f[c] / f.signups
    f["repeat_rate"] = f.repeated / f.eligible
    ct("Share of signups reaching each step"); l = f.melt(by, ["onboarded_rate", "clicked_rate", "ordered_rate", "repeat_rate"], "step", "rate"); l["step"] = l.step.map({"onboarded_rate": "Onboarded", "clicked_rate": "Clicked out", "ordered_rate": "Purchased", "repeat_rate": "Bought again (of buyers)"})
    st.plotly_chart(lay(px.bar(l, x=by, y="rate", color="step", barmode="group", color_discrete_sequence=[GREY, GOLD, GREEN, INK], labels={"rate": "", by: ""}).update_yaxes(tickformat=".0%")), width="stretch")
    show(f.rename(columns={by: by.title(), "signups": "Signups", "onboarded_rate": "Onboarded", "clicked_rate": "Clicked out", "ordered_rate": "Purchased", "repeat_rate": "Repeat (30 days)"})[[by.title(), "Signups", "Onboarded", "Clicked out", "Purchased", "Repeat (30 days)"]], pct=["Onboarded", "Clicked out", "Purchased", "Repeat (30 days)"], money=["Signups"])
    with st.expander("Definitions"):
        st.markdown("Repeat (30 days) = share of first-time buyers who place another confirmed order within 30 days of the first. Only buyers whose first order is at least 30 days old are counted.")


def p_ret():
    r = A.cohort_retention(T, O)
    head("Retention", "How quickly do signup cohorts stop purchasing?", f"About {r[0].mean():.0%} of a cohort buys in its signup month and {r[3].mean():.0%} still buys in month 3. The shape is similar across cohorts, so retention is not improving over time." + (" US cohorts fade faster; compare by switching the market filter." if scope == ALL else ""))
    ct("Share of each signup cohort with a confirmed purchase, by months since signup")
    st.plotly_chart(lay(px.imshow(r.mul(100), color_continuous_scale=["#F4F1EA", GREEN], aspect="auto", text_auto=".0f", labels=dict(x="Months since signup", y="Signup month", color="%")).update_layout(margin=dict(l=10, r=10, t=10, b=10)), 520), width="stretch")
    if scope == ALL:
        ct("Average purchase retention by market")
        rows = []
        for c in ["FR", "ES", "US"]:
            rr = A.cohort_retention(A.user_table(U0[U0.country == c], O0, M), O0); rows += [{"market": c, "month": k, "retention": rr[k].mean()} for k in range(10)]
        st.plotly_chart(lay(px.line(pd.DataFrame(rows), x="month", y="retention", color="market", markers=True, color_discrete_map={"FR": INK, "ES": GOLD, "US": CORAL}, labels={"month": "Months since signup", "retention": ""}).update_yaxes(tickformat=".0%"), 300), width="stretch")


def p_pay():
    h = PB.sort_values("net_180d"); nopay = PB[PB.payback_month.isna() & (PB.cac > 0)]
    head("Acquisition payback", "Which channels earn back their acquisition cost, and how long does it take?",
         f"{len(nopay)} of {len(PB)} groups do not earn back their cost within 6 months. Paid social and influencer do not pay back in any market. In the US, only organic pays back, because US acquisition costs are higher while net revenue per user is lower.")
    PB["group"] = PB.country + " | " + PB.channel; d = PB.sort_values("group")
    ct("Acquisition cost against cumulative net revenue per user after 6 months (EUR)")
    st.plotly_chart(lay(go.Figure([go.Bar(x=d.group, y=d.cac, name="Acquisition cost", marker_color=CORAL), go.Bar(x=d.group, y=d.net_180d, name="Net revenue after 6 months", marker_color=GREEN)]).update_layout(barmode="group").update_xaxes(tickangle=-40), 420), width="stretch")
    show(PB.sort_values(["country", "channel"])[["country", "channel", "users", "cac", "net_90d", "net_180d", "payback_month", "status"]].rename(columns={"country": "Market", "channel": "Channel", "users": "Users", "cac": "Cost per user", "net_90d": "Net per user, 90 days", "net_180d": "Net per user, 180 days", "payback_month": "Payback month", "status": "Status"}), money=["Users"], dec=["Cost per user", "Net per user, 90 days", "Net per user, 180 days"])
    with st.expander("How to read this"):
        st.markdown("Only users who signed up at least 180 days ago are included. Net revenue per user is commission minus cashback on confirmed orders, summed in 30-day steps from signup. Payback month is the first month where the cumulative figure reaches the average acquisition cost. Referral cost is a flat reward.")


def p_mer():
    d = ME.sort_values("net"); neg = d[d.net < 0]; cat = ME.groupby("category").agg(clicks=("clicks", "sum"), orders=("orders", "sum"), commission=("commission", "sum"), cashback=("cashback", "sum"), net=("net", "sum")).reset_index(); cat["epc"] = cat.net / cat.clicks
    head("Merchant economics", "Which merchants and categories make money after paying cashback?",
         f"Total net revenue is {E(ME.net.sum())}. {len(neg)} merchants lose money, {E(-neg.net.sum())} in total, because cashback exceeds commission. Net revenue per click is highest in {cat.sort_values('epc').iloc[-1].category} and lowest in {cat.sort_values('epc').iloc[0].category}.")
    a, b = st.columns(2)
    with a:
        ct("Net revenue per click by category (EUR)"); st.plotly_chart(lay(px.bar(cat.sort_values("epc"), x="epc", y="category", orientation="h", color_discrete_sequence=[GREEN], labels={"epc": "EUR per click", "category": ""}), 340), width="stretch")
    with b:
        ct("Conversion against net per order, by merchant"); mm = ME[ME.orders > 0].assign(net_per_order=lambda x: x.net / x.orders)
        st.plotly_chart(lay(px.scatter(mm, x="conversion", y="net_per_order", color="category", size="clicks", hover_name="merchant_name", labels={"conversion": "Click to order conversion", "net_per_order": "Net per order (EUR)", "category": ""}).update_xaxes(tickformat=".0%").add_hline(y=0, line_dash="dash", line_color=CORAL), 340), width="stretch")
    ct("Loss-making merchants")
    show(neg[["merchant_name", "category", "commission_rate", "cashback_rate", "orders", "commission", "cashback", "net"]].rename(columns={"merchant_name": "Merchant", "category": "Category", "commission_rate": "Commission rate", "cashback_rate": "Cashback rate", "orders": "Orders", "commission": "Commission", "cashback": "Cashback paid", "net": "Net revenue"}), pct=["Commission rate", "Cashback rate"], money=["Orders", "Commission", "Cashback paid", "Net revenue"])
    ct("All merchants")
    show(ME.sort_values("net", ascending=False)[["merchant_name", "category", "country_focus", "clicks", "orders", "conversion", "reject_rate", "net", "epc"]].rename(columns={"merchant_name": "Merchant", "category": "Category", "country_focus": "Focus", "clicks": "Clicks", "orders": "Orders", "conversion": "Conversion", "reject_rate": "Rejected", "net": "Net revenue", "epc": "Net per click"}), pct=["Conversion", "Rejected"], money=["Clicks", "Orders", "Net revenue"], dec=["Net per click"], height=340)


def p_boost():
    j = BE[BE.verdict != "Too few orders to judge"].copy(); j["mult"] = j.cashback_multiplier.map(lambda x: f"{x:g}x"); g = j.groupby("mult").agg(boosts=("boost_id", "size"), incremental_net=("incremental_net", "sum"), avg=("incremental_net", "mean")).reset_index()
    head("Cashback boosts", "Did temporary cashback boosts earn more than they cost?",
         f"Of {len(j)} boosts with enough orders to judge, {int((j.verdict=='Paid for itself').sum())} paid for themselves and {int((j.verdict=='Lost money').sum())} lost money. Total incremental net revenue is {E(j.incremental_net.sum())}. Every multiplier loses money on average: {g.loc[g.avg.idxmax()].mult} loses least ({E(g.avg.max())} per boost) and {g.loc[g.avg.idxmin()].mult} loses most ({E(g.avg.min())} per boost).")
    st.caption("This page covers all markets because boosts apply to the whole merchant.")
    ct("Average incremental net revenue per boost, by cashback multiplier (EUR)")
    st.plotly_chart(lay(px.bar(g, x="mult", y="avg", color_discrete_sequence=[GREEN], labels={"mult": "Cashback multiplier", "avg": "EUR per boost"}).add_hline(y=0, line_color=CORAL), 300), width="stretch")
    show(BE[["boost_id", "category", "start", "days", "cashback_multiplier", "orders_boost", "orders_expected", "net_boost", "net_expected", "incremental_net", "verdict"]].rename(columns={"boost_id": "Boost", "category": "Category", "start": "Start", "days": "Days", "cashback_multiplier": "Multiplier", "orders_boost": "Orders during boost", "orders_expected": "Orders expected", "net_boost": "Net during boost", "net_expected": "Net expected", "incremental_net": "Incremental net", "verdict": "Verdict"}).sort_values("Incremental net"), money=["Orders during boost", "Orders expected", "Net during boost", "Net expected", "Incremental net"], height=380)
    with st.expander("Method and limits"):
        st.markdown("Expected net = the merchant's net revenue in the equal-length period before the boost, scaled by how peer merchants in the same category moved between the same two periods. Incremental net = actual net during the boost minus that expectation. This is a before-and-after comparison with a peer adjustment, not a randomised test, so treat small boosts with caution. Boosts with fewer than 5 orders in the baseline period are not judged.")


def p_model():
    MR = model_res(scope); d = MR["deciles"]; dr = MR["drivers"].head(12).copy(); dr["Driver"] = dr.feature.map(A.readable)
    head("Repeat-purchase model", "Who is likely to buy again within 30 days of a first purchase, and what drives it?",
         f"{MR['best']} separates users with an AUC of {max(MR['auc_lr'], MR['auc_hgb']):.2f} on later users it never saw. That is a moderate signal: useful to prioritise outreach, not to predict individuals. Users who take longer to make a first purchase are less likely to return.")
    kpis([("Base repeat rate", f"{MR['base_rate']:.0%}", "all eligible buyers"), ("Logistic regression AUC", f"{MR['auc_lr']:.3f}", "time-based test set"), ("Gradient boosting AUC", f"{MR['auc_hgb']:.3f}", "time-based test set"), ("Train | test users", f"{MR['n_train']:,} | {MR['n_test']:,}", f"split at {MR['split']}")])
    a, b = st.columns(2)
    with a:
        ct("Actual repeat rate by predicted-score decile (test set)"); st.plotly_chart(lay(px.bar(d, x="decile", y="repeat_rate", color_discrete_sequence=[GREEN], labels={"decile": "Score decile (1 = lowest)", "repeat_rate": ""}).update_yaxes(tickformat=".0%").add_hline(y=MR["base_rate"], line_dash="dash", line_color=CORAL), 320), width="stretch")
    with b:
        ct("Strongest drivers (logistic regression, odds ratio per standard deviation)"); dd = dr.sort_values("odds_ratio"); st.plotly_chart(lay(px.bar(dd, x="odds_ratio", y="Driver", orientation="h", color_discrete_sequence=[INK], labels={"odds_ratio": "Odds ratio (1 = no effect)", "Driver": ""}).add_vline(x=1, line_dash="dash", line_color=CORAL), 320), width="stretch")
    ct("What if we nudge the lowest-scoring users?")
    c1, c2 = st.columns(2); share = c1.slider("Share of new buyers targeted (lowest scores)", .1, .5, .3, .05); up = c2.slider("Assumed lift in repeat rate (points)", 0.0, 10.0, 3.0, .5) / 100
    t = MR["test"]; k = int(len(t) * share); months = (t.first_order_date.max() - t.first_order_date.min()).days / 30.4; rep_net = conf.merge(T[["user_id", "first_order_date"]], on="user_id"); n_per = conf.net.mean()
    extra = k / months * up; st.markdown(f"Targeting the lowest {share:.0%} of scores reaches about **{k/months:,.0f} buyers a month**. With a {up*100:.1f} point lift, that is about **{extra:,.0f} extra repeat buyers a month**, worth roughly **{E(extra*n_per)}** a month in net revenue per first repeat order. The lift is an assumption to be tested with a holdout group, not a model output.")
    with st.expander("Method"):
        st.markdown("Features are known at the time of the first order: country, channel, platform, onboarding, push and extension status, first merchant category, first order value, first cashback rate, whether the first order was boosted, and days from signup to first order. Training uses first orders before the split date and testing uses later ones, to avoid leakage. Odds ratios show association, not cause: for example push opt-in users repeat more, but we cannot say push causes it.")


EXAMPLES = {"Net revenue by month": "select date_trunc('month', order_date) as month, round(sum(commission - cashback_paid), 0) as net_revenue\nfrom orders where status = 'confirmed' group by 1 order by 1",
            "Top 10 merchants by net revenue": "select m.merchant_name, round(sum(o.commission - o.cashback_paid), 0) as net_revenue\nfrom orders o join merchants m using (merchant_id) where o.status = 'confirmed' group by 1 order by 2 desc limit 10",
            "Repeat buyers by channel": "with f as (select user_id, min(order_date) fd from orders where status = 'confirmed' group by 1)\nselect u.channel, count(*) buyers, round(avg(case when exists (select 1 from orders o where o.user_id = f.user_id and o.status = 'confirmed' and o.order_date > f.fd and o.order_date <= f.fd + interval 30 day) then 1 else 0 end), 3) as repeat_rate\nfrom f join users u using (user_id) where f.fd <= date '2026-10-29' group by 1 order by 3 desc",
            "Average order value by country": "select u.country, round(avg(o.order_value), 1) as avg_order_value, count(*) as orders\nfrom orders o join users u using (user_id) where o.status = 'confirmed' group by 1 order by 2 desc"}
KEYWORDS = [(("net revenue", "month"), "Net revenue by month"), (("top", "merchant"), "Top 10 merchants by net revenue"), (("repeat", "channel"), "Repeat buyers by channel"), (("order value", "country"), "Average order value by country"), (("aov",), "Average order value by country")]


def p_sql():
    st.title("Ask the data")
    st.caption("Read-only SQL on the synthetic tables: users, merchants, clicks, orders, boosts. Synthetic data, not Joko data.")
    q = st.text_input("Ask in plain English (matches a prepared query)", placeholder="for example: top merchants by net revenue")
    pick = st.selectbox("Or choose an example", list(EXAMPLES)); sql = EXAMPLES[pick]
    if q:
        low = q.lower(); hit = next((n for ks, n in KEYWORDS if all(k in low for k in ks)), None)
        if hit: sql = EXAMPLES[hit]; st.success(f"Matched: {hit}")
        else: st.warning("No prepared query matches that question. Edit the SQL below, or add an Anthropic key in the app secrets to generate SQL from any question.")
        try:
            key = st.secrets.get("ANTHROPIC_API_KEY") if not hit else None
        except Exception:
            key = None
        if key:
            try:
                import requests
                schema = "users(user_id, signup_date, country, channel, platform, onboarded, push_opt_in, extension_installed, acquisition_cost); merchants(merchant_id, merchant_name, category, country_focus, commission_rate, cashback_rate, cashback_share); clicks(click_id, user_id, merchant_id, click_date, converted); orders(order_id, click_id, user_id, merchant_id, order_date, order_value, commission, cashback_paid, status, is_boosted, boost_id); boosts(boost_id, merchant_id, start_date, end_date, cashback_multiplier)"
                r = requests.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}, timeout=40,
                                  json={"model": "claude-sonnet-5-5", "max_tokens": 500, "messages": [{"role": "user", "content": f"Write one DuckDB SELECT query only, no explanation, no code fences, for: {q}\nTables: {schema}\nconfirmed orders have status='confirmed'; net revenue = commission - cashback_paid."}]})
                sql = r.json()["content"][0]["text"].strip().strip("`"); st.success("SQL generated from your question; review it before running.")
            except Exception as ex:
                st.error(f"Could not generate SQL: {ex}")
    sql = st.text_area("SQL", sql, height=170)
    if st.button("Run query"):
        s, err = A.safe_sql(sql)
        if err: st.error(err); return
        try:
            df = A.connect(U0, M, C0, O0, B).execute(s).df(); st.dataframe(df, hide_index=True, width="stretch")
            if df.shape[1] >= 2 and pd.api.types.is_numeric_dtype(df.iloc[:, -1]) and len(df) <= 60: st.plotly_chart(lay(px.bar(df, x=df.columns[0], y=df.columns[-1], color_discrete_sequence=[GREEN]), 300), width="stretch")
        except Exception as ex: st.error(f"Query failed: {ex}")
    with st.expander("Table schema"):
        st.code("users(user_id, signup_date, country, channel, platform, onboarded, push_opt_in, extension_installed, acquisition_cost)\nmerchants(merchant_id, merchant_name, category, country_focus, commission_rate, cashback_rate, cashback_share)\nclicks(click_id, user_id, merchant_id, click_date, converted)\norders(order_id, click_id, user_id, merchant_id, order_date, order_value, commission, cashback_paid, status, is_boosted, boost_id, net)\nboosts(boost_id, merchant_id, start_date, end_date, cashback_multiplier)")


def p_defs():
    st.title("Definitions and data notes")
    st.info("All data is synthetic, generated by `make_data.py` with a fixed seed. Names, rates and volumes are invented for this exercise.")
    show(pd.DataFrame([["Net revenue", "Commission paid by the merchant minus cashback paid to the user, on confirmed orders"], ["Net revenue per click", "Net revenue divided by clicks out to the merchant"], ["Conversion", "Orders divided by clicks"],
                       ["Rejected rate", "Share of orders later rejected by the merchant; no commission or cashback is paid"], ["Payback month", "First 30-day period where cumulative net revenue per user reaches the average acquisition cost"],
                       ["30-day repeat rate", "Share of first-time buyers with another confirmed order within 30 days of their first"], ["Purchase retention", "Share of a signup cohort with a confirmed order in a given month after signup"],
                       ["Incremental net (boost)", "Actual net revenue during the boost minus the peer-adjusted expectation from the prior period"]], columns=["Metric", "Definition"]), height=330)
    st.markdown(f"""**Coverage.** {len(U0):,} users, {len(M)} merchants, {len(C0):,} clicks, {len(O0):,} orders, {len(B)} cashback boosts, January 2025 to 28 November 2026.

**Patterns built in so the analysis has something to find:** US growth with weaker retention and higher acquisition cost, paid social that does not pay back, a handful of merchants where cashback exceeds commission, boosts of different strengths, and repeat behaviour linked to onboarding, push opt-in and time to first purchase.

**Limits.** The boost analysis is observational. The repeat model shows association. Acquisition cost is assigned per user, with referral as a flat reward.""")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        PB.to_excel(w, sheet_name="Payback", index=False); ME.to_excel(w, sheet_name="Merchants", index=False); BE.to_excel(w, sheet_name="Boosts", index=False)
    st.download_button("Download analysis tables (Excel)", buf.getvalue(), "cashback_analysis_tables.xlsx")


pg = st.navigation({"Start here": [st.Page(home, title="Summary", default=True, url_path="summary")],
                    "Analysis": [st.Page(p_funnel, title="Funnel", url_path="funnel"), st.Page(p_ret, title="Retention", url_path="retention"), st.Page(p_pay, title="Acquisition payback", url_path="payback"),
                                 st.Page(p_mer, title="Merchant economics", url_path="merchants"), st.Page(p_boost, title="Cashback boosts", url_path="boosts"), st.Page(p_model, title="Repeat-purchase model", url_path="model"),
                                 st.Page(p_sql, title="Ask the data", url_path="ask")],
                    "About": [st.Page(p_defs, title="Definitions", url_path="definitions")]})
pg.run()
