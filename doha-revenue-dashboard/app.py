import base64, io, os
from pathlib import Path
HERE = Path(__file__).parent
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import analysis as A

st.set_page_config(page_title="Doha Cluster | Revenue Management", page_icon="🏨", layout="wide")
WINE, GOLD, RED, GREY, GREEN = "#7A1F3D", "#C9A24B", "#B23A48", "#9AA7B0", "#2F7D5B"
SKY = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 260' preserveAspectRatio='xMidYMax slice'><defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#1a0b2e'/><stop offset='.6' stop-color='#7A1F3D'/><stop offset='1' stop-color='#d27a4a'/></linearGradient></defs><rect width='1200' height='260' fill='url(#g)'/><circle cx='930' cy='170' r='46' fill='#f4c27a' opacity='.5'/><g fill='#12060f' opacity='.93'><path d='M0 260V200l60-8v-40h40v48l50 4V150h30v70h60V120l22-50 22 50v100h50V160h46v50h60V110h14V70l10-30 10 30v40h14v110h70V170h60v40h40V130h24l16-40 16 40v90h50v-60h40v60h60V180h60v80z'/><path d='M700 260V60h6l30 30 30-30h6v200zM500 260V110l40-80 40 80v150z'/></g></svg>"""
bn = HERE / "assets" / "banner.jpg"
uri = ("data:image/jpeg;base64," + base64.b64encode(open(bn, "rb").read()).decode()) if os.path.exists(bn) else "data:image/svg+xml;base64," + base64.b64encode(SKY.encode()).decode()
st.markdown(f"""<style>.block-container{{padding-top:1rem;max-width:1300px}}
.hero{{background:linear-gradient(rgba(20,6,14,.45),rgba(20,6,14,.7)),url("{uri}") center/cover;border-radius:10px;padding:28px;color:#fbf5ea;margin-bottom:14px}}
.hero h1{{color:#fbf5ea;margin:0;font-size:2rem}}.hero p{{margin:6px 0 0;color:#e8dccb}}
.kpi{{border:1px solid #E6DCCB;border-radius:8px;padding:12px 14px;background:#fff}}.kpi small{{color:#6b5b53}}.kpi b{{display:block;font-size:1.45rem;color:{WINE}}}
.callout{{border-left:4px solid {WINE};background:#F8F3EA;padding:12px 16px;border-radius:4px;margin:8px 0 14px}}</style>
<div class="hero"><h1>Revenue Management Command Center</h1><p>Cluster Revenue Management Analyst · Marriott Marquis City Center Doha and cluster hotels · data as of 29 Nov 2026 (ASSUMED illustrative data)</p></div>""", unsafe_allow_html=True)


@st.cache_data
def get():
    return A.load(HERE / "data.xlsx")


X = get(); O, D, B, G, SH = X["Booking detail"], X["Daily actuals"], X["Budget"], X["Group requests"], X["Rate shop"]
FC = A.forecast(X["Forward pace"])
with st.sidebar:
    st.header("Scope")
    props = ["Cluster (all hotels)"] + sorted(D.property.unique()); scope = st.selectbox("Hotel", props)
    st.header("Thresholds")
    soft = st.slider("Behind pace if below STLY by", .03, .25, .08, .01, format="%.2f")
    hot = st.slider("Ahead of pace if above STLY by", .03, .25, .08, .01, format="%.2f")
    kpi = st.number_input("RGI target", 80, 120, 100, 1)
    st.caption("STLY = same time last year. RGI = RevPAR index vs comp set.")
f = (lambda df: df) if scope == props[0] else (lambda df: df[df.property == scope])
Of, Df, Bf, FCf, SHf = f(O), f(D), f(B), f(FC), f(SH)
FCf = FCf.assign(flag=A.pace_flag(FCf.pace, soft, hot))
K = A.total_kpis(Df); V = A.variance(Df, Bf)
bud = V.budget_revenue.sum()


def show(df, pct=(), money=(), dec=(), height="content"):
    d = df.copy(); cfg = {}
    for c in pct: d[c] = d[c] * 100; cfg[c] = st.column_config.NumberColumn(c, format="%.1f%%")
    for c in money: cfg[c] = st.column_config.NumberColumn(c, format="%.0f")
    for c in dec: cfg[c] = st.column_config.NumberColumn(c, format="%.1f")
    st.dataframe(d, hide_index=True, width="stretch", column_config=cfg, height=height)


def lay(fig, h=360):
    fig.update_layout(height=h, plot_bgcolor="white", margin=dict(l=10, r=10, t=40, b=10), legend_title=None, legend=dict(orientation="h", y=1.12)); return fig


for c, (a, b) in zip(st.columns(6), [("Room revenue (13 mo)", f"QAR {K.room_revenue/1e6:,.1f}M"), ("vs budget", f"{K.room_revenue/bud-1:+.1%}" if bud else "n/a"), ("Occupancy", f"{K.occ:.1%}"),
                                     ("ADR", f"QAR {K.adr:,.0f}"), ("RevPAR", f"QAR {K.revpar:,.0f}"), ("RGI", f"{K.rgi:.1f} ({K.rgi-kpi:+.1f})")]):
    c.markdown(f'<div class="kpi"><small>{a}</small><b>{b}</b></div>', unsafe_allow_html=True)
st.write("")
T = st.tabs(["Overview", "1 Budget variance", "2 Pace & forecast", "3 BAR pricing", "4 Group displacement", "5 Distribution", "6 Cancellations & overbooking", "7 Market position & cluster", "Data notes"])
GR = A.group_eval(G if scope == props[0] else f(G), FC, .35)
PR30 = A.pricing(FCf[FCf.days_out < 30], SHf)

with T[0]:
    beh = FCf[(FCf.days_out < 30) & (FCf.flag == "Behind pace")]
    under = PR30[(PR30.position < .95) & (PR30.fc_occ >= .75)]
    kp = A.hotel_kpis(D, "property").sort_values("rgi")
    ov = A.overflow(FC)
    st.markdown(f"""<div class="callout"><b>This week's priorities.</b> {len(beh)} hotel-nights in the next 30 days are behind last year's pace; {len(under)} dates are priced below the comp median while demand is firm;
{(GR.decision=='Counter').sum()} group requests need a counter and {(GR.decision=='Decline').sum()} should be declined on displacement; {kp.iloc[0].property} has the weakest RGI ({kp.iloc[0].rgi:.1f}).</div>""", unsafe_allow_html=True)
    a, b = st.columns(2)
    m = V.groupby("month")[["room_revenue", "budget_revenue"]].sum().reset_index()
    a.plotly_chart(lay(px.bar(m.melt("month"), x="month", y="value", color="variable", barmode="group", color_discrete_sequence=[WINE, GOLD], title="Room revenue vs budget (QAR)")), width="stretch")
    nx = FCf.groupby("month")[["otb_rn", "stly_otb_rn"]].sum().reset_index()
    b.plotly_chart(lay(px.bar(nx.melt("month"), x="month", y="value", color="variable", barmode="group", color_discrete_sequence=[WINE, GREY], title="Rooms on the books vs STLY (next 90 days)")), width="stretch")
    with st.expander("The brief (8 questions this app answers)"):
        for r in X["Brief"].Brief.fillna(""): st.write(r)

with T[1]:
    st.subheader("Q1 · Where are we against budget, and is it volume or rate?")
    st.markdown("Variance = actual − budget revenue. **Volume effect** = (rooms sold − budget rooms) × budget ADR. **Rate effect** = (actual ADR − budget ADR) × rooms sold. The two add up to the total variance.")
    vm = V.groupby("month")[["room_revenue", "budget_revenue", "var_rev", "volume_effect", "rate_effect"]].sum().reset_index()
    st.plotly_chart(lay(go.Figure([go.Bar(x=vm.month, y=vm.volume_effect, name="Volume effect", marker_color=GOLD), go.Bar(x=vm.month, y=vm.rate_effect, name="Rate effect", marker_color=WINE)]).update_layout(barmode="relative", title="Variance to budget by driver (QAR)")), width="stretch")
    vm["var_pct"] = vm.var_rev / vm.budget_revenue
    show(vm.rename(columns={"month": "Month", "room_revenue": "Actual", "budget_revenue": "Budget", "var_rev": "Variance", "volume_effect": "Volume effect", "rate_effect": "Rate effect", "var_pct": "Var %"}), pct=["Var %"], money=["Actual", "Budget", "Variance", "Volume effect", "Rate effect"])
    vp = V.groupby("property")[["var_rev", "volume_effect", "rate_effect"]].sum().reset_index()
    st.markdown("**By hotel (13 months)**"); show(vp.rename(columns={"property": "Hotel", "var_rev": "Variance", "volume_effect": "Volume effect", "rate_effect": "Rate effect"}), money=["Variance", "Volume effect", "Rate effect"])
    w = vp.sort_values("var_rev").iloc[0]
    drv = "both volume and rate are below budget, so the fix is demand generation on soft dates and rate discipline" if (w.volume_effect < 0 and w.rate_effect < 0) else ("volume is the problem while rate is ahead, so test lower entry rates on soft dates rather than defending ADR" if w.volume_effect < 0 else "rate is the problem while volume is ahead, so tighten discounting and mix")
    st.markdown(f"""<div class="callout">{w.property} is the biggest miss at QAR {w.var_rev/1e6:,.2f}M: {drv}.</div>""", unsafe_allow_html=True)

with T[2]:
    st.subheader("Q2 · Forward pace: next 90 days vs last year")
    st.markdown("**Forecast method.** Pickup forecast = average of the multiplicative method (OTB × STLY final / STLY OTB) and the additive method (OTB + STLY pickup), capped at 98% of rooms. Forecast ADR blends current OTB ADR and last year's final ADR.")
    pick = st.selectbox("Hotel for the chart", sorted(FC.property.unique()) if scope == props[0] else [scope])
    c = FC[FC.property == pick]
    fg = go.Figure([go.Scatter(x=c.stay_date, y=c.otb_rn, name="OTB now", line=dict(color=WINE, width=3)), go.Scatter(x=c.stay_date, y=c.stly_otb_rn, name="STLY OTB", line=dict(color=GREY, dash="dot")), go.Scatter(x=c.stay_date, y=c.fc_rn, name="Forecast final", line=dict(color=GOLD))])
    st.plotly_chart(lay(fg.update_layout(title="Rooms on the books, last year at same point, and forecast")), width="stretch")
    mm = FCf.groupby("month").agg(otb=("otb_rn", "sum"), stly=("stly_otb_rn", "sum"), fc=("fc_rn", "sum"), avail=("rooms_available", "sum"), rev=("fc_rev", "sum")).reset_index()
    mm["pace"] = mm.otb / mm.stly - 1; mm["fc_occ"] = mm.fc / mm.avail; mm["fc_adr"] = mm.rev / mm.fc; mm["fc_revpar"] = mm.rev / mm.avail
    show(mm.rename(columns={"month": "Month", "otb": "OTB RN", "stly": "STLY OTB RN", "fc": "Forecast RN", "pace": "Pace vs STLY", "fc_occ": "Forecast occ", "fc_adr": "Forecast ADR", "fc_revpar": "Forecast RevPAR", "rev": "Forecast revenue"})[["Month", "OTB RN", "STLY OTB RN", "Pace vs STLY", "Forecast RN", "Forecast occ", "Forecast ADR", "Forecast RevPAR", "Forecast revenue"]],
         pct=["Pace vs STLY", "Forecast occ"], money=["OTB RN", "STLY OTB RN", "Forecast RN", "Forecast ADR", "Forecast RevPAR", "Forecast revenue"])
    bp = FCf[FCf.flag == "Behind pace"].sort_values("pace")[["stay_date", "property", "event", "otb_rn", "stly_otb_rn", "pace", "pickup_vs_stly", "fc_occ"]]
    st.markdown(f"**Dates behind pace ({len(bp)}): candidates for promotions, packages or sales outreach**")
    show(bp.rename(columns={"stay_date": "Date", "property": "Hotel", "event": "Event", "otb_rn": "OTB", "stly_otb_rn": "STLY OTB", "pace": "Pace", "pickup_vs_stly": "7d pickup vs STLY", "fc_occ": "Forecast occ"}).head(25), pct=["Pace", "Forecast occ"], height=360)
    st.caption("Why some dates are weak is not in the data; check the events calendar and group cancellations before discounting.")

with T[3]:
    st.subheader("Q3 · BAR recommendations")
    n = st.select_slider("Horizon (days)", [14, 30, 60, 90], 30)
    c1, c2, c3 = st.columns(3)
    mx = c1.slider("Max BAR change per date", .05, .30, .20, .01); fl = c2.slider("Floor as share of hotel's median BAR", .4, .9, .6, .05); el = c3.slider("Price elasticity (demand response)", .0, 1.5, .6, .1)
    P = A.pricing(FCf[FCf.days_out < n], SHf, mx, fl)
    P["impact"] = np.where(P.chg > 0, P.fc_rn * (1 - el * P.chg) * P.rec_bar - P.fc_rn * P.our_bar, P.fc_rn * (1 + el * -P.chg * .5) * P.rec_bar - P.fc_rn * P.our_bar)
    m = st.columns(4); m[0].metric("Dates to raise", int((P.chg > .005).sum())); m[1].metric("Dates to cut / promote", int((P.chg < -.005).sum())); m[2].metric("Dates under-priced vs comps", int(((P.position < .95) & (P.fc_occ >= .75)).sum())); m[3].metric("Indicative impact", f"QAR {P.impact.sum()/1e6:,.2f}M")
    sel = st.selectbox("Chart hotel", sorted(P.property.unique()))
    c = P[P.property == sel]
    fg = go.Figure([go.Scatter(x=c.stay_date, y=c.comp_median, name="Comp median", line=dict(color=GREY)), go.Scatter(x=c.stay_date, y=c.our_bar, name="Current BAR", line=dict(color=WINE)), go.Scatter(x=c.stay_date, y=c.rec_bar, name="Recommended BAR", line=dict(color=GOLD, width=3))])
    st.plotly_chart(lay(fg.update_layout(title="BAR vs competitor median (QAR)")), width="stretch")
    t = P[["stay_date", "property", "event", "fc_occ", "pace", "our_bar", "comp_median", "position", "comps_sold_out", "rec_bar", "chg", "why", "impact"]].rename(columns={"stay_date": "Date", "property": "Hotel", "event": "Event", "fc_occ": "Forecast occ", "pace": "Pace", "our_bar": "Current BAR", "comp_median": "Comp median", "position": "Rate position", "comps_sold_out": "Comps sold out", "rec_bar": "Recommended BAR", "chg": "Change", "why": "Reason", "impact": "Indicative impact"})
    show(t, pct=["Forecast occ", "Pace", "Rate position", "Change"], money=["Current BAR", "Comp median", "Recommended BAR", "Indicative impact"], height=420)
    st.caption("Rules: forecast occupancy tiers set the base move, comp sell-outs add a premium, hotels priced below 95% of the comp median are lifted toward it on firm dates, and over-priced hotels that are behind pace are reduced. Impact is indicative and depends on the elasticity assumption.")

with T[4]:
    st.subheader("Q4 · Group requests: accept, counter or decline")
    st.markdown("**Displacement logic.** Each group night displaces transient rooms in proportion to expected occupancy: no displacement below 80% total occupancy with the group, full displacement at 100%. Displaced rooms are valued at forecast transient ADR. Value = group room revenue + ancillary margin − displaced revenue.")
    mg = st.slider("Ancillary (F&B / meeting) margin", .1, .6, .35, .05)
    GRx = A.group_eval(G if scope == props[0] else f(G), FC, mg)
    st.plotly_chart(lay(px.bar(GRx, x="account", y="net_value", color="decision", color_discrete_map={"Accept": GREEN, "Counter": GOLD, "Decline": RED}, title="Net value after displacement (QAR)")), width="stretch")
    show(GRx[["account", "property", "arrival", "nights", "rooms", "offered_rate", "displaced_rooms", "displaced_rev", "net_value", "min_rate", "counter_rate", "decision"]].rename(columns={"account": "Account", "property": "Hotel", "arrival": "Arrival", "nights": "Nights", "rooms": "Rooms/night", "offered_rate": "Offered rate", "displaced_rooms": "Displaced rooms", "displaced_rev": "Displaced revenue", "net_value": "Net value", "min_rate": "Break-even rate", "counter_rate": "Counter rate", "decision": "Decision"}),
         money=["Offered rate", "Displaced rooms", "Displaced revenue", "Net value", "Break-even rate", "Counter rate"])
    st.markdown("""<div class="callout"><b>How to read it.</b> Break-even rate is the lowest rate at which the group is no worse than the transient business it displaces. A counter adds a 5% margin above break-even. Decline when the counter is more than 30% above the offer, since the client will not agree.</div>""", unsafe_allow_html=True)

with T[5]:
    st.subheader("Q5 · Distribution: net revenue and lead times")
    ch = A.net_metrics(Of, "channel").sort_values("net_adr", ascending=False)
    a, b = st.columns(2)
    a.plotly_chart(lay(px.bar(ch, x="channel", y="net_adr", color_discrete_sequence=[WINE], title="Net ADR by channel (QAR)")), width="stretch")
    b.plotly_chart(lay(px.bar(ch, x="channel", y="realization", color_discrete_sequence=[GOLD], title="Net realization (share kept after cost)").update_yaxes(tickformat=".0%")), width="stretch")
    show(ch[["channel", "room_nights", "rn_share", "adr", "net_adr", "realization", "cxl_rate", "net_revenue"]].rename(columns={"channel": "Channel", "room_nights": "Room nights", "rn_share": "RN share", "adr": "ADR", "net_adr": "Net ADR", "realization": "Realization", "cxl_rate": "Cancel rate", "net_revenue": "Net revenue"}), pct=["RN share", "Realization", "Cancel rate"], money=["Room nights", "ADR", "Net ADR", "Net revenue"])
    ota = ch.set_index("channel"); sh = st.slider("Shift this share of OTA room nights to Brand.com", 0, 50, 15, 5) / 100
    moved = ota.loc["OTA", "room_nights"] * sh; save = moved * ota.loc["OTA", "adr"] * (0.17 - 0.03)
    st.markdown(f"""<div class="callout">Moving {sh:.0%} of OTA stays ({moved:,.0f} room nights) to Brand.com at the same ADR saves about <b>QAR {save/1e6:,.2f}M</b> a year in commission (17% vs 3%). Levers: member-only rates, package bundles, and rate parity checks.</div>""", unsafe_allow_html=True)
    lt = Of.groupby(["lead_bucket", "segment"]).room_nights.sum().reset_index(); lt["lead_bucket"] = pd.Categorical(lt.lead_bucket, ["0-3d", "4-14d", "15-30d", "31-60d", "60d+"], ordered=True)
    a, b = st.columns(2)
    a.plotly_chart(lay(px.bar(lt.sort_values("lead_bucket"), x="lead_bucket", y="room_nights", color="segment", title="Lead time by segment (room nights)")), width="stretch")
    ls = A.net_metrics(Of, "los_bucket")
    b.plotly_chart(lay(px.bar(ls, x="los_bucket", y="net_adr", color_discrete_sequence=[WINE], title="Net ADR by length of stay (QAR)")), width="stretch")
    st.caption("Short lead-time bookings (0-14 days) are where forecast risk sits; group and wholesale book 31+ days out, which is why pace on those segments is the early warning for compression dates.")

with T[6]:
    st.subheader("Q6 · Cancellations, no-shows and overbooking")
    Oc = Of.assign(weekday=Of.stay_date.dt.day_name())
    a, b = st.columns(2)
    cp = A.net_metrics(Oc, "rate_plan").sort_values("cxl_rate", ascending=False)
    a.plotly_chart(lay(px.bar(A.net_metrics(Oc, "channel"), x="channel", y="cxl_rate", color_discrete_sequence=[WINE], title="Cancellation rate by channel").update_yaxes(tickformat=".0%")), width="stretch")
    wd = A.net_metrics(Oc, "weekday"); wd["weekday"] = pd.Categorical(wd.weekday, ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], ordered=True)
    b.plotly_chart(lay(px.bar(wd.sort_values("weekday"), x="weekday", y="cxl_rate", color_discrete_sequence=[GOLD], title="Cancellation rate by weekday").update_yaxes(tickformat=".0%")), width="stretch")
    show(cp[["rate_plan", "room_nights", "cxl_rate", "ns_rate"]].rename(columns={"rate_plan": "Rate plan", "room_nights": "Room nights", "cxl_rate": "Cancel rate", "ns_rate": "No-show rate"}), pct=["Cancel rate", "No-show rate"], money=["Room nights"])
    st.markdown("**Overbooking simulator (full-night scenario)**")
    hp = st.selectbox("Hotel", sorted(D.property.unique()) if scope == props[0] else [scope], key="ob")
    oh = O[O.property == hp]; kh = A.total_kpis(D[D.property == hp]); late = (oh.late_cancel_rn.sum() + oh.noshow_rn.sum()) / (oh.room_nights.sum() + oh.late_cancel_rn.sum() + oh.noshow_rn.sum())
    c1, c2, c3 = st.columns(3); walk = c1.slider("Cost of walking a guest (QAR)", 300, 3000, 1200, 100); rate = c2.slider("Late cancel + no-show rate", .0, .15, float(round(late, 3)), .001, format="%.3f"); adr = c3.number_input("ADR on full nights (QAR)", 200, 2000, int(kh.adr * 1.1), 10)
    sim = A.overbook(int(D[D.property == hp].rooms_available.iloc[0]), adr, rate, walk)
    best = sim.loc[sim.expected_profit.idxmax()]
    st.plotly_chart(lay(px.line(sim, x="overbook", y="expected_profit", title="Expected room revenue less walk cost, by rooms overbooked").add_vline(x=best.overbook, line_dash="dash", line_color=RED), 320), width="stretch")
    st.markdown(f"""<div class="callout">At a {rate:.1%} late-cancel and no-show rate, overbooking <b>{int(best.overbook)} rooms</b> on full nights maximises expected profit (about {best.expected_walks:.1f} walks per night). Treat this as a ceiling and start at half, because walk cost also hurts guest scores and loyalty.</div>""", unsafe_allow_html=True)

with T[7]:
    st.subheader("Q7 · Market position and cluster overflow")
    kk = A.hotel_kpis(D, ["property", "month"]); kk["diagnosis"] = kk.apply(A.diagnose, axis=1)
    hm = kk.pivot(index="property", columns="month", values="rgi")
    fg = px.imshow(hm, color_continuous_scale=["#B23A48", "#F8F3EA", "#2F7D5B"], zmin=85, zmax=115, aspect="auto", text_auto=".0f", title="RGI by hotel and month (100 = fair share)")
    st.plotly_chart(lay(fg, 300), width="stretch")
    show(kk[kk.rgi < kpi].sort_values("fair_share_gap")[["property", "month", "occ", "adr", "mpi", "ari", "rgi", "fair_share_gap", "diagnosis"]].rename(columns={"property": "Hotel", "month": "Month", "occ": "Occupancy", "adr": "ADR", "mpi": "MPI", "ari": "ARI", "rgi": "RGI", "fair_share_gap": "Gap to fair share (QAR)", "diagnosis": "Diagnosis"}), pct=["Occupancy"], money=["ADR", "Gap to fair share (QAR)"], dec=["MPI", "ARI", "RGI"], height=320)
    tot = kk[kk.rgi < kpi].groupby("property").fair_share_gap.sum().reset_index()
    st.markdown("**Revenue left on the table versus fair share, by hotel**"); show(tot.rename(columns={"property": "Hotel", "fair_share_gap": "Gap (QAR)"}), money=["Gap (QAR)"])
    st.subheader("Q8 · Cluster overflow")
    ov = A.overflow(FC)
    if len(ov):
        show(ov[["stay_date", "property", "m_occ", "fc_occ", "sis_unsold", "transfer_rn", "value"]].rename(columns={"stay_date": "Date", "property": "Sister hotel", "m_occ": "Marquis forecast occ", "fc_occ": "Sister forecast occ", "sis_unsold": "Sister unsold rooms", "transfer_rn": "Transferable room nights", "value": "Value (QAR)"}).head(15), pct=["Marquis forecast occ", "Sister forecast occ"], money=["Sister unsold rooms", "Transferable room nights", "Value (QAR)"])
        st.markdown(f"""<div class="callout">{len(ov)} date-hotel pairs let a nearly full Marquis send turned-away demand to a sister hotel with room. Indicative value: <b>QAR {ov.value.sum():,.0f}</b>. Action: loyalty-friendly referral, shared rate fences, and a sales-desk handoff on those dates.</div>""", unsafe_allow_html=True)
    else:
        st.info("No overflow dates under these thresholds.")

with T[8]:
    st.subheader("Data notes")
    st.markdown(f"""
- **All data is assumed**, generated by `make_data.py` with a fixed seed. Rooms, rates, comp set, events, group requests and budgets are illustrative, not Marriott figures.
- History: 1 Nov 2025 to 28 Nov 2026 ({len(D):,} hotel-days, {len(O):,} booking-detail rows). Forward: next 90 days from 29 Nov 2026 with OTB, STLY OTB, 7-day pickup, group OTB and a five-competitor rate shop.
- Built-in stories so the analysis has something to find: soft pace 7-14 Dec and at Ramadan start, Cluster Hotel C weak in summer and mid-January, Cluster Hotel B under-priced in January, strong New Year pace at Marquis.
- Assumptions: forecast = average of two pickup methods; group displacement ramps from 80% to 100% occupancy; BAR rules and elasticity are inputs, not estimates; OTA commission 17%, Brand.com 3%.
- Replace the sheets in `data.xlsx` with real PMS, STR and rate-shop exports in the same layout and the app recalculates.""")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        V.to_excel(w, sheet_name="Budget variance", index=False); FCf.to_excel(w, sheet_name="Forecast", index=False)
        PR30.to_excel(w, sheet_name="BAR 30d", index=False); GR.to_excel(w, sheet_name="Groups", index=False)
    st.download_button("Download analysis tables (Excel)", buf.getvalue(), "doha_revenue_management_analysis.xlsx")
