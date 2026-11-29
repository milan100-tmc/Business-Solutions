"""Revenue management analytics (ASSUMED data). Pickup forecast, BAR rules, group displacement, overbooking, indices."""
import numpy as np
import pandas as pd

TODAY = pd.Timestamp("2026-11-29")


def load(path="data.xlsx"):
    x = pd.read_excel(path, sheet_name=None)
    for k, c in [("Booking detail", "stay_date"), ("Daily actuals", "stay_date"), ("Forward pace", "stay_date"), ("Rate shop", "stay_date"), ("Group requests", "arrival")]:
        x[k][c] = pd.to_datetime(x[k][c])
    x["Booking detail"]["month"] = x["Booking detail"].stay_date.dt.strftime("%Y-%m")
    x["Daily actuals"]["month"] = x["Daily actuals"].stay_date.dt.strftime("%Y-%m")
    return x


def hotel_kpis(d, by):
    d = d.copy(); d["comp_sold"] = d.comp_occupancy * d.rooms_available; d["comp_rev"] = d.comp_sold * d.comp_adr
    g = d.groupby(by)[["rooms_available", "rooms_sold", "room_revenue", "comp_sold", "comp_rev"]].sum().reset_index()
    g["occ"] = g.rooms_sold / g.rooms_available; g["adr"] = g.room_revenue / g.rooms_sold; g["revpar"] = g.room_revenue / g.rooms_available
    g["mpi"] = g.occ / (g.comp_sold / g.rooms_available) * 100; g["ari"] = g.adr / (g.comp_rev / g.comp_sold) * 100
    g["comp_revpar"] = g.comp_rev / g.rooms_available; g["rgi"] = g.revpar / g.comp_revpar * 100
    g["fair_share_gap"] = (g.revpar - g.comp_revpar) * g.rooms_available  # QAR vs fair share (RGI 100)
    return g


def total_kpis(d):
    return hotel_kpis(d.assign(k="all"), "k").iloc[0]


def net_metrics(o, by):
    g = o.groupby(by, dropna=False)[["room_nights", "room_revenue", "distribution_cost", "cancelled_rn", "late_cancel_rn", "noshow_rn"]].sum().reset_index()
    g["net_revenue"] = g.room_revenue - g.distribution_cost; g["adr"] = g.room_revenue / g.room_nights; g["net_adr"] = g.net_revenue / g.room_nights
    g["realization"] = g.net_revenue / g.room_revenue; g["rn_share"] = g.room_nights / g.room_nights.sum()
    g["cxl_rate"] = g.cancelled_rn / (g.room_nights + g.cancelled_rn); g["ns_rate"] = g.noshow_rn / (g.room_nights + g.noshow_rn)
    return g


def variance(d, b, by="month"):
    a = d.groupby([by, "property"])[["rooms_available", "rooms_sold", "room_revenue"]].sum().reset_index()
    m = a.merge(b.rename(columns={"rooms_available": "b_avail"}), on=["month", "property"], how="inner") if by == "month" else a
    m["act_adr"] = m.room_revenue / m.rooms_sold
    m["var_rev"] = m.room_revenue - m.budget_revenue
    m["volume_effect"] = (m.rooms_sold - m.budget_rn) * m.budget_adr
    m["rate_effect"] = (m.act_adr - m.budget_adr) * m.rooms_sold
    m["var_pct"] = m.var_rev / m.budget_revenue
    return m


def forecast(p):
    p = p.copy()
    mult = p.otb_rn * p.stly_final_rn / p.stly_otb_rn.clip(lower=1)
    add = p.otb_rn + (p.stly_final_rn - p.stly_otb_rn)
    p["fc_rn"] = ((mult + add) / 2).clip(lower=p.otb_rn, upper=p.rooms_available * 0.98)
    p["fc_occ"] = p.fc_rn / p.rooms_available
    p["fc_adr"] = 0.5 * p.otb_adr + 0.5 * p.stly_final_adr
    p["fc_rev"] = p.fc_rn * p.fc_adr
    p["pace"] = p.otb_rn / p.stly_otb_rn.clip(lower=1) - 1
    p["pickup_vs_stly"] = p.pickup_7d - p.stly_pickup_7d
    p["month"] = p.stay_date.dt.strftime("%Y-%m")
    return p


def pace_flag(pace, soft, hot):
    return np.where(pace <= -soft, "Behind pace", np.where(pace >= hot, "Ahead of pace", "On pace"))


def pricing(fc, shop, max_chg=0.20, floor_pct=0.60):
    m = fc.merge(shop, on=["stay_date", "property"])
    comps = m[["comp_a", "comp_b", "comp_c", "comp_d", "comp_e"]]
    m["comp_median"] = comps.median(axis=1); m["position"] = m.our_bar / m.comp_median
    out = []
    for _, r in m.iterrows():
        occ, pct, why = r.fc_occ, 0.0, "Hold"
        if occ >= .92: pct, why = .15, "Compression: raise and close discounts"
        elif occ >= .85: pct, why = .08, "Strong demand: raise"
        elif occ >= .75: pct, why = .03, "Firm demand: small raise"
        elif occ < .60: pct, why = -.05, "Soft demand: promote"
        if r.comps_sold_out >= 3 and occ >= .8: pct += .04; why += "; comps selling out"
        if r.position < .95 and occ >= .75:
            up = r.comp_median * .98 / r.our_bar - 1
            if up > pct: pct, why = up, "Under-priced vs comp median"
        if r.position > 1.08 and r.pace < -.08 and occ < .80: pct, why = min(pct, -.05), "Over-priced and behind pace"
        pct = float(np.clip(pct, -max_chg, max_chg)); out.append((pct, why))
    m["chg"] = [o[0] for o in out]; m["why"] = [o[1] for o in out]
    floor = m.groupby("property").our_bar.transform("median") * floor_pct
    m["rec_bar"] = np.minimum(np.maximum(m.our_bar * (1 + m.chg), floor), m.comp_median * 1.35)
    m["chg"] = m.rec_bar / m.our_bar - 1
    return m


def group_eval(req, fc, margin, up=0.05):
    rows = []
    for _, g in req.iterrows():
        nights = pd.date_range(g.arrival, periods=int(g.nights)); f = fc[fc.property == g.property].set_index("stay_date")
        disp_cost = 0.0; disp_rooms = 0.0; known = 0; ancillary = g.rooms_per_night * g.fb_spend_per_room_night * margin
        for n in nights:
            if n in f.index:
                r = f.loc[n]; risk = float(np.clip((r.fc_occ + g.rooms_per_night / r.rooms_available - .80) / .20, 0, 1))
                disp_rooms += g.rooms_per_night * risk; disp_cost += g.rooms_per_night * risk * r.fc_adr; known += 1
        rev = g.rooms_per_night * g.offered_rate * g.nights; anc = ancillary * g.nights
        net = rev + anc - disp_cost
        be = (disp_cost - anc) / (g.rooms_per_night * g.nights) if g.nights else np.nan
        counter = max(be, g.offered_rate)
        if net >= 0 and be <= g.offered_rate: dec = "Accept"
        elif counter <= g.offered_rate * 1.30: dec = "Counter"
        else: dec = "Decline"
        rows.append({"request_id": g.request_id, "account": g.account, "property": g.property, "arrival": g.arrival, "nights": g.nights, "rooms": g.rooms_per_night,
                     "offered_rate": g.offered_rate, "group_room_rev": rev, "ancillary_margin": anc, "displaced_rooms": disp_rooms, "displaced_rev": disp_cost,
                     "net_value": net, "min_rate": max(be, 0), "counter_rate": counter * (1 + up) if dec == "Counter" else g.offered_rate, "decision": dec, "dates_in_forecast": f"{known}/{int(g.nights)}"})
    return pd.DataFrame(rows)


def overbook(rooms, adr, r, walk_cost, sims=20000, seed=1):
    rng = np.random.default_rng(seed); cap = int(rooms * .98); res = []
    for k in range(0, 31):
        arr = rng.binomial(cap + k, 1 - r, sims); occ = np.minimum(arr, cap); walks = np.maximum(arr - cap, 0)
        res.append({"overbook": k, "expected_profit": float((occ * adr - walks * walk_cost).mean()), "expected_walks": float(walks.mean())})
    return pd.DataFrame(res)


def diagnose(k):
    if k.rgi >= 100: return "At or above fair share"
    if k.mpi < 100 and k.ari >= 100: return "Volume problem: rate too high for demand"
    if k.ari < 100 and k.mpi >= 100: return "Rate problem: filling at a discount"
    return "Position problem: behind on both"


def overflow(fc):
    a = fc[fc.property.str.contains("Marquis")][["stay_date", "fc_occ", "rooms_available"]].rename(columns={"fc_occ": "m_occ", "rooms_available": "m_rooms"})
    sis = fc[~fc.property.str.contains("Marquis")][["stay_date", "property", "fc_occ", "rooms_available", "fc_rn", "fc_adr"]]
    x = sis.merge(a, on="stay_date"); x = x[(x.m_occ >= .88) & (x.fc_occ <= .82)].copy()
    x["sis_unsold"] = x.rooms_available * .98 - x.fc_rn
    x["turnaway_est"] = (x.m_rooms * (x.m_occ - .85)).clip(lower=0) * 1.5
    x["transfer_rn"] = np.minimum(x.sis_unsold * .5, x.turnaway_est); x["value"] = x.transfer_rn * x.fc_adr * .9
    return x.sort_values("value", ascending=False)
