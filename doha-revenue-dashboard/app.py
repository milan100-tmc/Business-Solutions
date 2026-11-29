import base64, io, os
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import analysis as A

HERE = Path(__file__).parent
st.set_page_config(page_title="Doha Cluster | Revenue Management", page_icon="🏨", layout="wide")
WINE, GOLD, RED, GREY, GREEN = "#7A1F3D", "#C9A24B", "#B23A48", "#9AA7B0", "#2F7D5B"
SKY = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 260' preserveAspectRatio='xMidYMax slice'><defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#1a0b2e'/><stop offset='.6' stop-color='#7A1F3D'/><stop offset='1' stop-color='#d27a4a'/></linearGradient></defs><rect width='1200' height='260' fill='url(#g)'/><circle cx='930' cy='170' r='46' fill='#f4c27a' opacity='.5'/><g fill='#12060f' opacity='.93'><path d='M0 260V200l60-8v-40h40v48l50 4V150h30v70h60V120l22-50 22 50v100h50V160h46v50h60V110h14V70l10-30 10 30v40h14v110h70V170h60v40h40V130h24l16-40 16 40v90h50v-60h40v60h60V180h60v80z'/><path d='M700 260V60h6l30 30 30-30h6v200zM500 260V110l40-80 40 80v150z'/></g></svg>"""
bn = HERE / "assets" / "banner.jpg"
uri = ("data:image/jpeg;base64," + base64.b64encode(open(bn, "rb").read()).decode()) if bn.exists() else "data:image/svg+xml;base64," + base64.b64encode(SKY.encode()).decode()
st.markdown(f"""<style>
.block-container{{padding-top:1.2rem;max-width:1240px}}
.hero{{background:linear-gradient(rgba(20,6,14,.5),rgba(20,6,14,.75)),url("{uri}") center/cover;border-radius:10px;padding:22px 26px;color:#fbf5ea;margin-bottom:14px}}
.hero h1{{color:#fbf5ea;margin:0;font-size:1.8rem;line-height:1.2}}.hero p{{margin:4px 0 0;color:#e8dccb;font-size:.95rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:6px 0 14px}}
.kpi{{border:1px solid #E6DCCB;border-radius:10px;padding:12px 14px;background:#fff}}.kpi small{{color:#6b5b53;display:block}}
.kpi b{{display:block;font-size:1.5rem;color:{WINE};line-height:1.3}}.kpi i{{font-style:normal;font-size:.85rem}}
.good{{color:{GREEN}}}.bad{{color:{RED}}}
.note{{background:#F8F3EA;border-left:4px solid {WINE};padding:10px 14px;border-radius:4px;margin:6px 0 12px}}
h3{{margin-top:.2rem}}
</style>
<div class="hero"><h1>Doha Cluster · Revenue Management Review</h1>
<p>Prepared for the Cluster Revenue Management Analyst role · Marriott Marquis City Center Doha and cluster hotels · data as of 29 Nov 2026</p></div>""", unsafe_allow_html=True)


@st.cache_data
def get():
    return A.load(HERE / "data.xlsx")


X = get(); O, D, B, G, SH = X["Booking detail"], X["Daily actuals"], X["Budget"], X["Group requests"], X["Rate shop"]
FC = A.forecast(X["Forward pace"])
ALL = "Cluster (all hotels)"
with st.sidebar:
    st.markdown("### View")
    scope = st.selectbox("Hotel", [ALL] + sorted(D.property.unique()), help="Filters every page except where noted.")
    with st.expander("Settings"):
        soft = st.slider("Behind pace if below last year by", .03, .25, .08, .01, format="%.2f")
        hot = st.slider("Ahead of pace if above last year by", .03, .25, .08, .01, format="%.2f")
        kpi = st.number_input("RGI target (100 = fair share)", 80, 120, 100, 1)
f = (lambda df: df) if scope == ALL else (lambda df: df[df.property == scope])
Of, Df, Bf, FCf, SHf = f(O), f(D), f(B), f(FC), f(SH)
FCf = FCf.assign(flag=A.pace_flag(FCf.pace, soft, hot))
K = A.total_kpis(Df); V = A.variance(Df, Bf); bud = V.budget_revenue.sum()
M = lambda x: f"QAR {x/1e6:,.2f}M"


# ---------- helpers ----------
def kpis(items):
    h = '<div class="grid">' + "".join(f'<div class="kpi"><small>{a}</small><b>{b}</b><i class="{c}">{d}</i></div>' for a, b, c, d in items) + "</div>"
    st.markdown(h, unsafe_allow_html=True)


def show(df, pct=(), money=(), dec=(), height="content"):
    d = df.copy(); cfg = {}
    for c in pct: d[c] = d[c] * 100; cfg[c] = st.column_config.NumberColumn(c, format="%.1f%%")
    for c in money: cfg[c] = st.column_config.NumberColumn(c, format="%.0f")
    for c in dec: cfg[c] = st.column_config.NumberColumn(c, format="%.1f")
    st.dataframe(d, hide_index=True, width="stretch", column_config=cfg, height=height)


def lay(fig, h=340):
    fig.update_layout(height=h, plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=70), legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, title=None), title=None)
    return fig


def head(title, question, answer):
    st.title(title)
    with st.container(border=True):
        st.markdown(f"**Question.** {question}")
        st.markdown(f"**Answer.** {answer}")
    st.caption("Assumed illustrative data built for this job role, not Marriott figures.")


def chart_title(t):
    st.markdown(f"**{t}**")


def bar_table(fc, sh, n, mx=.20, fl=.60, el=.60):
    P = A.pricing(fc[fc.days_out < n], sh, mx, fl)
    P["impact"] = np.where(P.chg > 0, P.fc_rn * (1 - el * P.chg) * P.rec_bar - P.fc_rn * P.our_bar, P.fc_rn * (1 + el * -P.chg * .5) * P.rec_bar - P.fc_rn * P.our_bar)
    return P


def ob_hotel():
    return scope if scope != ALL else "Marriott Marquis City Center Doha"


def ob_rate(hp):
    oh = O[O.property == hp]; return (oh.late_cancel_rn.sum() + oh.noshow_rn.sum()) / (oh.room_nights.sum() + oh.late_cancel_rn.sum() + oh.noshow_rn.sum())


# ---------- HOME ----------
def home():
    P = bar_table(FCf, SHf, 30); GR = A.group_eval(G if scope == ALL else f(G), FC, .35); ch = A.net_metrics(Of, "channel").set_index("channel")
    kh = A.hotel_kpis(D, "property").sort_values("rgi"); ov = A.overflow(FC); hp = ob_hotel(); ob = A.overbook(int(D[D.property == hp].rooms_available.iloc[0]), A.total_kpis(D[D.property == hp]).adr * 1.1, ob_rate(hp), 1200)
    best = ob.loc[ob.expected_profit.idxmax()]; beh = int(((FCf.days_out < 30) & (FCf.flag == "Behind pace")).sum())
    save = ch.loc["OTA", "room_nights"] * .15 * ch.loc["OTA", "adr"] * .14
    vp = V.groupby("property")[["var_rev", "volume_effect", "rate_effect"]].sum(); worst = vp.var_rev.idxmin()
    st.info("**Assumed data.** Everything here is illustrative data built for this job role (a Cluster Revenue Management Analyst in Doha). It is not Marriott data. **Use the menu on the left to open the detail pages.**")
    c1, c2, c3 = st.columns(3)
    with c1.container(border=True):
        st.subheader("1 · The problem")
        st.markdown(f"""- Revenue is **{M(K.room_revenue)}** against a budget of {M(bud)} (**{K.room_revenue/bud-1:+.1%}**).
- **{beh}** hotel-nights in the next 30 days are booking slower than last year.
- {kh.iloc[0].property} sits at an RGI of **{kh.iloc[0].rgi:.1f}**, below fair share.
- OTA bookings keep only **{ch.loc['OTA','realization']:.0%}** of revenue after commission.""")
    with c2.container(border=True):
        st.subheader("2 · What we did")
        st.markdown(f"""- Reviewed 13 months of actuals ({len(Df):,} hotel-days, {len(Of):,} booking lines) and the next 90 days on the books.
- Compared with **budget**, **last year** and the **competitor set**.
- Built a pickup **forecast**, rule-based **BAR prices**, **group displacement** checks, **channel** and **cancellation** analysis.""")
    with c3.container(border=True):
        st.subheader("3 · The result")
        st.markdown(f"""- **Pricing:** raise {int((P.chg > .005).sum())} dates, promote {int((P.chg < -.005).sum())}: about **{M(P.impact.sum())}** (30 days).
- **Groups:** {(GR.decision=='Accept').sum()} accept, {(GR.decision=='Counter').sum()} counter, {(GR.decision=='Decline').sum()} decline.
- **Distribution:** moving 15% of OTA stays to Brand.com saves about **{M(save)}** a year.
- **Overflow:** {len(ov)} dates where Marquis can send guests to sister hotels (about {M(ov.value.sum())}).""")
    st.markdown("#### Overview")
    kpis([("Room revenue vs budget", M(K.room_revenue), "good" if K.room_revenue >= bud else "bad", f"{K.room_revenue/bud-1:+.1%} vs budget"),
          ("Occupancy · ADR", f"{K.occ:.0%} · {K.adr:,.0f}", "", "QAR per room night"),
          ("RevPAR", f"QAR {K.revpar:,.0f}", "", "revenue per available room"),
          ("RGI (market share)", f"{K.rgi:.1f}", "good" if K.rgi >= kpi else "bad", f"target {kpi}"),
          ("Next 30 days forecast", f"{FCf[FCf.days_out<30].fc_occ.mean():.0%} occ", "bad" if beh > 10 else "good", f"{beh} nights behind pace")])
    a, b = st.columns(2)
    with a:
        chart_title("Room revenue vs budget by month (QAR)")
        m = V.groupby("month")[["room_revenue", "budget_revenue"]].sum().reset_index().rename(columns={"room_revenue": "Actual", "budget_revenue": "Budget"})
        st.plotly_chart(lay(px.bar(m.melt("month"), x="month", y="value", color="variable", barmode="group", color_discrete_sequence=[WINE, GOLD], labels={"value": "QAR", "month": "", "variable": ""}), 300), width="stretch")
    with b:
        chart_title("Rooms on the books vs last year, next 90 days")
        nx = FCf.groupby("month")[["otb_rn", "stly_otb_rn"]].sum().reset_index().rename(columns={"otb_rn": "On the books now", "stly_otb_rn": "Same time last year"})
        st.plotly_chart(lay(px.bar(nx.melt("month"), x="month", y="value", color="variable", barmode="group", color_discrete_sequence=[WINE, GREY], labels={"value": "Room nights", "month": "", "variable": ""}), 300), width="stretch")
    st.markdown("#### Where to look next")
    show(pd.DataFrame([["Budget variance", "Are we behind budget because of volume or rate?"], ["Pace & forecast", "Which of the next 90 days are behind last year?"], ["BAR pricing", "What rate should we load each day?"],
                       ["Group requests", "Accept, counter or decline each group?"], ["Distribution", "Which channels earn the most after commission?"], ["Cancellations & overbooking", "How many rooms can we safely overbook?"],
                       ["Market position", "Where do we under-index vs competitors, and why?"], ["Cluster overflow", "Can sister hotels take Marquis' turned-away guests?"]], columns=["Page (left menu)", "Question it answers"]))


# ---------- 1 BUDGET ----------
def p_budget():
    vm = V.groupby("month")[["room_revenue", "budget_revenue", "var_rev", "volume_effect", "rate_effect"]].sum().reset_index(); vm["var_pct"] = vm.var_rev / vm.budget_revenue
    vp = V.groupby("property")[["var_rev", "volume_effect", "rate_effect"]].sum().reset_index(); w = vp.sort_values("var_rev").iloc[0]
    drv = "both volume and rate are below budget" if (w.volume_effect < 0 and w.rate_effect < 0) else ("volume is the weak side while rate is ahead" if w.volume_effect < 0 else "rate is the weak side while volume is ahead")
    head("Budget variance", "Where are we against budget, and is the gap caused by volume (rooms sold) or rate (ADR)?",
         f"Total revenue is {M(K.room_revenue)} versus {M(bud)} budget ({K.room_revenue/bud-1:+.1%}). The biggest miss is **{w.property}** at {M(w.var_rev)}, where {drv}.")
    chart_title("Variance to budget by driver (QAR): gold = volume, wine = rate")
    st.plotly_chart(lay(go.Figure([go.Bar(x=vm.month, y=vm.volume_effect, name="Volume effect", marker_color=GOLD), go.Bar(x=vm.month, y=vm.rate_effect, name="Rate effect", marker_color=WINE)]).update_layout(barmode="relative")), width="stretch")
    st.markdown("**By month**"); show(vm.rename(columns={"month": "Month", "room_revenue": "Actual", "budget_revenue": "Budget", "var_rev": "Variance", "volume_effect": "Volume effect", "rate_effect": "Rate effect", "var_pct": "Variance %"}), pct=["Variance %"], money=["Actual", "Budget", "Variance", "Volume effect", "Rate effect"])
    st.markdown("**By hotel (13 months)**"); show(vp.rename(columns={"property": "Hotel", "var_rev": "Variance", "volume_effect": "Volume effect", "rate_effect": "Rate effect"}), money=["Variance", "Volume effect", "Rate effect"])
    with st.expander("How to read this"):
        st.markdown("Variance = actual − budget. **Volume effect** = (rooms sold − budget rooms) × budget ADR. **Rate effect** = (actual ADR − budget ADR) × rooms sold. They add up to the variance. If volume is negative and rate positive, the hotel is priced above what the market accepts.")


# ---------- 2 PACE ----------
def p_pace():
    n30 = FCf[FCf.days_out < 30]; beh = n30[n30.flag == "Behind pace"]
    head("Pace & forecast", "For the next 90 days, how do rooms on the books compare with last year, and which dates need action?",
         f"{int((FCf.flag=='Behind pace').sum())} hotel-nights over 90 days are behind last year by more than {soft:.0%}; {len(beh)} of them fall in the next 30 days. Forecast occupancy for the next 30 days is {n30.fc_occ.mean():.0%}.")
    pick = st.selectbox("Hotel for the chart", sorted(FC.property.unique()) if scope == ALL else [scope])
    c = FC[FC.property == pick]; chart_title("Rooms on the books, last year at the same point, and forecast")
    st.plotly_chart(lay(go.Figure([go.Scatter(x=c.stay_date, y=c.otb_rn, name="On the books now", line=dict(color=WINE, width=3)), go.Scatter(x=c.stay_date, y=c.stly_otb_rn, name="Same time last year", line=dict(color=GREY, dash="dot")), go.Scatter(x=c.stay_date, y=c.fc_rn, name="Forecast final", line=dict(color=GOLD))])), width="stretch")
    mm = FCf.groupby("month").agg(otb=("otb_rn", "sum"), stly=("stly_otb_rn", "sum"), fc=("fc_rn", "sum"), avail=("rooms_available", "sum"), rev=("fc_rev", "sum")).reset_index()
    mm["pace"] = mm.otb / mm.stly - 1; mm["occ"] = mm.fc / mm.avail; mm["adr"] = mm.rev / mm.fc; mm["revpar"] = mm.rev / mm.avail
    st.markdown("**Monthly forecast**")
    show(mm.rename(columns={"month": "Month", "otb": "On the books", "stly": "Last year", "pace": "Pace", "fc": "Forecast RN", "occ": "Forecast occ", "adr": "Forecast ADR", "revpar": "Forecast RevPAR", "rev": "Forecast revenue"})[["Month", "On the books", "Last year", "Pace", "Forecast RN", "Forecast occ", "Forecast ADR", "Forecast RevPAR", "Forecast revenue"]], pct=["Pace", "Forecast occ"], money=["On the books", "Last year", "Forecast RN", "Forecast ADR", "Forecast RevPAR", "Forecast revenue"])
    bp = FCf[FCf.flag == "Behind pace"].sort_values("pace")[["stay_date", "property", "event", "otb_rn", "stly_otb_rn", "pace", "pickup_vs_stly", "fc_occ"]]
    st.markdown(f"**Dates behind pace ({len(bp)}): candidates for promotions, packages or sales calls**")
    show(bp.rename(columns={"stay_date": "Date", "property": "Hotel", "event": "Event", "otb_rn": "On the books", "stly_otb_rn": "Last year", "pace": "Pace", "pickup_vs_stly": "7-day pickup vs last year", "fc_occ": "Forecast occ"}).head(25), pct=["Pace", "Forecast occ"], height=340)
    with st.expander("How to read this"):
        st.markdown("Forecast = average of two standard pickup methods: multiply today's bookings by last year's final-to-booked ratio, and add last year's remaining pickup. It is capped at 98% of rooms. Pace = bookings now ÷ bookings at the same point last year − 1. Check the events calendar and group cancellations before discounting.")


# ---------- 3 PRICING ----------
def p_bar():
    n = st.select_slider("Look ahead (days)", [14, 30, 60, 90], 30)
    with st.expander("Adjust assumptions"):
        c1, c2, c3 = st.columns(3); mx = c1.slider("Max change per date", .05, .30, .20, .01); fl = c2.slider("Floor (share of median BAR)", .4, .9, .6, .05); el = c3.slider("Demand response to price", .0, 1.5, .6, .1)
    P = bar_table(FCf, SHf, n, mx, fl, el); under = int(((P.position < .95) & (P.fc_occ >= .75)).sum())
    head("BAR pricing", "What rate should we load for each upcoming date, given forecast demand, events and what competitors charge?",
         f"Over the next {n} days: raise {int((P.chg > .005).sum())} dates, promote {int((P.chg < -.005).sum())}, hold the rest. {under} dates are priced below the competitor median while demand is firm. Indicative effect: {M(P.impact.sum())}.")
    sel = st.selectbox("Hotel for the chart", sorted(P.property.unique())); c = P[P.property == sel]
    chart_title("Current vs recommended BAR against the competitor median (QAR)")
    st.plotly_chart(lay(go.Figure([go.Scatter(x=c.stay_date, y=c.comp_median, name="Competitor median", line=dict(color=GREY)), go.Scatter(x=c.stay_date, y=c.our_bar, name="Current BAR", line=dict(color=WINE)), go.Scatter(x=c.stay_date, y=c.rec_bar, name="Recommended BAR", line=dict(color=GOLD, width=3))])), width="stretch")
    t = P[["stay_date", "property", "event", "fc_occ", "pace", "our_bar", "comp_median", "position", "comps_sold_out", "rec_bar", "chg", "why", "impact"]].rename(columns={"stay_date": "Date", "property": "Hotel", "event": "Event", "fc_occ": "Forecast occ", "pace": "Pace", "our_bar": "Current BAR", "comp_median": "Comp median", "position": "Price vs comps", "comps_sold_out": "Comps sold out", "rec_bar": "Recommended BAR", "chg": "Change", "why": "Reason", "impact": "Indicative impact"})
    show(t, pct=["Forecast occ", "Pace", "Price vs comps", "Change"], money=["Current BAR", "Comp median", "Recommended BAR", "Indicative impact"], height=420)
    with st.expander("How to read this"):
        st.markdown("Forecast occupancy sets the base move (above 92%: +15%, 85-92%: +8%, 75-85%: +3%, below 60%: −5%). Competitor sell-outs add a premium. Hotels priced under 95% of the competitor median are lifted toward it when demand is firm; over-priced hotels that are behind pace are reduced. Impact depends on the price-response assumption.")


# ---------- 4 GROUPS ----------
def p_groups():
    mg = st.slider("Ancillary (F&B and meeting room) margin", .1, .6, .35, .05)
    GRx = A.group_eval(G if scope == ALL else f(G), FC, mg); vc = GRx.decision.value_counts()
    head("Group requests", "For each pending group, should we accept, counter or decline once we count the transient rooms it displaces?",
         f"{vc.get('Accept',0)} accept, {vc.get('Counter',0)} counter, {vc.get('Decline',0)} decline. Counters use the break-even rate plus a 5% margin.")
    chart_title("Net value after displacement (QAR)")
    st.plotly_chart(lay(px.bar(GRx, x="account", y="net_value", color="decision", color_discrete_map={"Accept": GREEN, "Counter": GOLD, "Decline": RED}, labels={"net_value": "QAR", "account": "", "decision": ""})), width="stretch")
    show(GRx[["account", "property", "arrival", "nights", "rooms", "offered_rate", "displaced_rooms", "displaced_rev", "net_value", "min_rate", "counter_rate", "decision"]].rename(columns={"account": "Account", "property": "Hotel", "arrival": "Arrival", "nights": "Nights", "rooms": "Rooms/night", "offered_rate": "Offered rate", "displaced_rooms": "Displaced rooms", "displaced_rev": "Displaced revenue", "net_value": "Net value", "min_rate": "Break-even rate", "counter_rate": "Counter rate", "decision": "Decision"}), money=["Offered rate", "Displaced rooms", "Displaced revenue", "Net value", "Break-even rate", "Counter rate"])
    with st.expander("How to read this"):
        st.markdown("Each group night displaces transient rooms in proportion to expected occupancy: none below 80% total occupancy, all at 100%. Displaced rooms are valued at forecast transient ADR. **Net value** = group room revenue + ancillary margin − displaced revenue. **Break-even rate** is the lowest rate that leaves us no worse off. Decline when the counter is more than 30% above the offer.")


# ---------- 5 DISTRIBUTION ----------
def p_dist():
    ch = A.net_metrics(Of, "channel").sort_values("net_adr", ascending=False); idx = ch.set_index("channel")
    sh = st.slider("Share of OTA room nights moved to Brand.com", 0, 50, 15, 5) / 100
    moved = idx.loc["OTA", "room_nights"] * sh; save = moved * idx.loc["OTA", "adr"] * (0.17 - 0.03)
    head("Distribution", "Which channels and booking windows earn the most after commission, and what is a shift to direct worth?",
         f"**{ch.iloc[0].channel}** has the best net ADR. OTA keeps only {idx.loc['OTA','realization']:.0%} of revenue. Moving {sh:.0%} of OTA stays ({moved:,.0f} room nights) to Brand.com saves about **{M(save)}** a year in commission (17% vs 3%).")
    a, b = st.columns(2)
    with a:
        chart_title("Net ADR by channel (QAR)"); st.plotly_chart(lay(px.bar(ch, x="channel", y="net_adr", color_discrete_sequence=[WINE], labels={"channel": "", "net_adr": "QAR"}), 300), width="stretch")
    with b:
        chart_title("Share of revenue kept after commission"); st.plotly_chart(lay(px.bar(ch, x="channel", y="realization", color_discrete_sequence=[GOLD], labels={"channel": "", "realization": ""}).update_yaxes(tickformat=".0%"), 300), width="stretch")
    show(ch[["channel", "room_nights", "rn_share", "adr", "net_adr", "realization", "cxl_rate", "net_revenue"]].rename(columns={"channel": "Channel", "room_nights": "Room nights", "rn_share": "Share of nights", "adr": "ADR", "net_adr": "Net ADR", "realization": "Kept after cost", "cxl_rate": "Cancel rate", "net_revenue": "Net revenue"}), pct=["Share of nights", "Kept after cost", "Cancel rate"], money=["Room nights", "ADR", "Net ADR", "Net revenue"])
    lt = Of.groupby(["lead_bucket", "segment"]).room_nights.sum().reset_index(); lt["lead_bucket"] = pd.Categorical(lt.lead_bucket, ["0-3d", "4-14d", "15-30d", "31-60d", "60d+"], ordered=True)
    a, b = st.columns(2)
    with a:
        chart_title("Booking lead time by segment (room nights)"); st.plotly_chart(lay(px.bar(lt.sort_values("lead_bucket"), x="lead_bucket", y="room_nights", color="segment", labels={"lead_bucket": "Days before arrival", "room_nights": "Room nights", "segment": ""}), 340), width="stretch")
    with b:
        chart_title("Net ADR by length of stay (QAR)"); st.plotly_chart(lay(px.bar(A.net_metrics(Of, "los_bucket"), x="los_bucket", y="net_adr", color_discrete_sequence=[WINE], labels={"los_bucket": "Nights", "net_adr": "QAR"}), 340), width="stretch")
    with st.expander("How to read this"):
        st.markdown("Net ADR = (room revenue − distribution cost) ÷ room nights. Commission assumed: Brand.com 3%, Direct/Sales 5%, GDS 9%, Wholesaler 12%, OTA 17%. Group and wholesale book 31+ days ahead, so their pace is the early warning for busy dates.")


# ---------- 6 CANCELLATIONS ----------
def p_cxl():
    hp = st.selectbox("Hotel", sorted(D.property.unique()) if scope == ALL else [scope]); rate0 = ob_rate(hp); kh = A.total_kpis(D[D.property == hp])
    with st.expander("Adjust assumptions"):
        c1, c2, c3 = st.columns(3); walk = c1.slider("Cost of walking a guest (QAR)", 300, 3000, 1200, 100); rate = c2.slider("Late cancel + no-show rate", .0, .15, float(round(rate0, 3)), .001, format="%.3f"); adr = c3.number_input("ADR on full nights (QAR)", 200, 2000, int(kh.adr * 1.1), 10)
    sim = A.overbook(int(D[D.property == hp].rooms_available.iloc[0]), adr, rate, walk); best = sim.loc[sim.expected_profit.idxmax()]
    head("Cancellations & overbooking", "What are the cancellation and no-show patterns, and how many rooms can we overbook on full nights?",
         f"At a {rate:.1%} late-cancel and no-show rate, overbooking up to **{int(best.overbook)} rooms** maximises expected profit at {hp} (about {best.expected_walks:.1f} walks a night). Start at half that number.")
    Oc = Of.assign(weekday=Of.stay_date.dt.day_name()); a, b = st.columns(2)
    with a:
        chart_title("Cancellation rate by channel"); st.plotly_chart(lay(px.bar(A.net_metrics(Oc, "channel"), x="channel", y="cxl_rate", color_discrete_sequence=[WINE], labels={"channel": "", "cxl_rate": ""}).update_yaxes(tickformat=".0%"), 300), width="stretch")
    with b:
        wd = A.net_metrics(Oc, "weekday"); wd["weekday"] = pd.Categorical(wd.weekday, ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], ordered=True)
        chart_title("Cancellation rate by weekday"); st.plotly_chart(lay(px.bar(wd.sort_values("weekday"), x="weekday", y="cxl_rate", color_discrete_sequence=[GOLD], labels={"weekday": "", "cxl_rate": ""}).update_yaxes(tickformat=".0%"), 300), width="stretch")
    chart_title("Expected profit by number of rooms overbooked (QAR per night)")
    st.plotly_chart(lay(px.line(sim, x="overbook", y="expected_profit", labels={"overbook": "Rooms overbooked", "expected_profit": "QAR"}).update_traces(line_color=WINE).add_vline(x=best.overbook, line_dash="dash", line_color=RED), 300), width="stretch")
    cp = A.net_metrics(Oc, "rate_plan").sort_values("cxl_rate", ascending=False)
    st.markdown("**Rate plans by cancellation risk**"); show(cp[["rate_plan", "room_nights", "cxl_rate", "ns_rate"]].rename(columns={"rate_plan": "Rate plan", "room_nights": "Room nights", "cxl_rate": "Cancel rate", "ns_rate": "No-show rate"}), pct=["Cancel rate", "No-show rate"], money=["Room nights"])
    with st.expander("How to read this"):
        st.markdown("The simulator books a few rooms above capacity (98% of rooms) and draws how many guests actually arrive, then values rooms filled less the cost of guests walked. The peak of the curve is the best overbooking level; treat it as a ceiling because walking guests also hurts reviews and loyalty.")


# ---------- 7 MARKET POSITION ----------
def p_pos():
    kk = A.hotel_kpis(D, ["property", "month"]); kk["diagnosis"] = kk.apply(A.diagnose, axis=1); below = kk[kk.rgi < kpi]
    tot = below.groupby("property").fair_share_gap.sum().reset_index().sort_values("fair_share_gap"); w = tot.iloc[0] if len(tot) else None
    head("Market position", "Where do we under-index to the competitive set, is it a rate or an occupancy problem, and what is it worth?",
         (f"**{w.property}** is furthest below fair share, about {M(-w.fair_share_gap)} below what a fair share of the market would earn. {len(below)} hotel-months are under the RGI target of {kpi}." if w is not None else "All hotel-months are at or above the target."))
    chart_title("RGI by hotel and month (100 = fair share; red is below, green is above)")
    hm = kk.pivot(index="property", columns="month", values="rgi")
    st.plotly_chart(lay(px.imshow(hm, color_continuous_scale=["#B23A48", "#F8F3EA", "#2F7D5B"], zmin=85, zmax=115, aspect="auto", text_auto=".0f").update_layout(margin=dict(l=10, r=10, t=10, b=10), coloraxis_colorbar=dict(title="RGI")), 280).update_layout(margin=dict(l=10, r=10, t=10, b=10)), width="stretch")
    st.markdown("**Hotel-months below target, with diagnosis**")
    show(below.sort_values("fair_share_gap")[["property", "month", "occ", "adr", "mpi", "ari", "rgi", "fair_share_gap", "diagnosis"]].rename(columns={"property": "Hotel", "month": "Month", "occ": "Occupancy", "adr": "ADR", "mpi": "MPI", "ari": "ARI", "rgi": "RGI", "fair_share_gap": "Gap to fair share (QAR)", "diagnosis": "Diagnosis"}), pct=["Occupancy"], money=["ADR", "Gap to fair share (QAR)"], dec=["MPI", "ARI", "RGI"], height=320)
    st.markdown("**Total gap to fair share by hotel**"); show(tot.rename(columns={"property": "Hotel", "fair_share_gap": "Gap (QAR)"}), money=["Gap (QAR)"])
    with st.expander("How to read this"):
        st.markdown("MPI = our occupancy ÷ competitor occupancy. ARI = our ADR ÷ competitor ADR. RGI = our RevPAR ÷ competitor RevPAR (all × 100). If MPI is low but ARI is high, we are priced too high for demand; if ARI is low but MPI is high, we are filling rooms at a discount; if both are low, the position itself is weak.")


# ---------- 8 OVERFLOW ----------
def p_over():
    ov = A.overflow(FC)
    head("Cluster overflow", "On dates when Marriott Marquis is nearly full, can the sister hotels take the guests it would turn away?",
         f"{len(ov)} date-hotel pairs qualify, with about {M(ov.value.sum())} of indicative value. This page always covers the whole cluster." if len(ov) else "No dates qualify under the current thresholds.")
    if len(ov):
        show(ov[["stay_date", "property", "m_occ", "fc_occ", "sis_unsold", "transfer_rn", "value"]].rename(columns={"stay_date": "Date", "property": "Sister hotel", "m_occ": "Marquis forecast occ", "fc_occ": "Sister forecast occ", "sis_unsold": "Sister unsold rooms", "transfer_rn": "Room nights to transfer", "value": "Value (QAR)"}).head(20), pct=["Marquis forecast occ", "Sister forecast occ"], money=["Sister unsold rooms", "Room nights to transfer", "Value (QAR)"])
        st.markdown("**Suggested action.** Refer guests to the sister hotel through loyalty-friendly messaging, keep the same rate fences, and hand off from the sales desk on these dates.")
    with st.expander("How to read this"):
        st.markdown("A date qualifies when Marquis is forecast at 88% or more and a sister hotel at 82% or less. Turned-away demand is estimated from how far Marquis runs above 85%; half of the sister hotel's unsold rooms is treated as the practical limit, valued at 90% of its forecast ADR.")


# ---------- DATA NOTES ----------
def p_notes():
    st.title("Data notes")
    st.info("All data is **assumed** and built for this job role. It is illustrative and not Marriott data.")
    st.markdown(f"""
- **Coverage:** 1 Nov 2025 to 28 Nov 2026 ({len(D):,} hotel-days, {len(O):,} booking lines) plus the next 90 days from 29 Nov 2026 with rooms on the books, last year's equivalent, 7-day pickup, group bookings and a five-competitor rate shop.
- **Built-in stories** so the analysis has something to find: soft pace on 7-14 Dec and at the start of Ramadan, Cluster Hotel C weak in summer and mid-January, Cluster Hotel B under-priced in January, strong New Year at Marquis.
- **Assumptions:** forecast uses two pickup methods averaged; group displacement ramps from 80% to 100% occupancy; BAR tiers and price response are inputs, not estimates; commissions OTA 17%, Brand.com 3%.
- **Using real data:** replace the sheets in `data.xlsx` with PMS, STR and rate-shop exports in the same layout and the app recalculates.""")
    P = bar_table(FCf, SHf, 30); GR = A.group_eval(G if scope == ALL else f(G), FC, .35); buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        V.to_excel(w, sheet_name="Budget variance", index=False); FCf.to_excel(w, sheet_name="Forecast", index=False); P.to_excel(w, sheet_name="BAR 30d", index=False); GR.to_excel(w, sheet_name="Groups", index=False)
    st.download_button("Download analysis tables (Excel)", buf.getvalue(), "doha_revenue_management_analysis.xlsx")


pg = st.navigation({"Start here": [st.Page(home, title="Summary", icon="🏠", default=True, url_path="summary")],
                    "Details": [st.Page(p_budget, title="Budget variance", icon="📉", url_path="budget"), st.Page(p_pace, title="Pace & forecast", icon="📈", url_path="pace"),
                                st.Page(p_bar, title="BAR pricing", icon="💰", url_path="pricing"), st.Page(p_groups, title="Group requests", icon="👥", url_path="groups"),
                                st.Page(p_dist, title="Distribution", icon="🔀", url_path="distribution"), st.Page(p_cxl, title="Cancellations & overbooking", icon="🚫", url_path="cancellations"),
                                st.Page(p_pos, title="Market position", icon="🎯", url_path="position"), st.Page(p_over, title="Cluster overflow", icon="🏨", url_path="overflow")],
                    "About": [st.Page(p_notes, title="Data notes", icon="ℹ️", url_path="notes")]})
pg.run()
