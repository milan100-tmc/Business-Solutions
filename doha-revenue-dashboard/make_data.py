"""ASSUMED, illustrative data for a 3-hotel Doha cluster, built around a Revenue Management Analyst's work.
History 1 Nov 2025 - 28 Nov 2026; forward 90 days from 29 Nov 2026. Not Marriott data. Seed fixed."""
import numpy as np, pandas as pd
rng = np.random.default_rng(7)
T = pd.Timestamp
H = pd.date_range("2025-11-01", "2026-11-28"); F = pd.date_range("2026-11-29", "2027-02-26")
PROPS = {"Marriott Marquis City Center Doha": (400, 720, 1.00, 1.04, 1.02), "Cluster Hotel B": (250, 520, .98, .99, 1.00), "Cluster Hotel C": (180, 430, .94, .95, .98)}
OCC = {12: .85, 1: .82, 2: .80, 3: .74, 4: .72, 5: .62, 6: .50, 7: .46, 8: .50, 9: .62, 10: .78, 11: .86}
ADRF = {12: 1.10, 1: 1.08, 2: 1.05, 3: 1.00, 4: .98, 5: .88, 6: .78, 7: .76, 8: .78, 9: .88, 10: 1.0, 11: 1.08}
EV = [("2025-12-05", "2025-12-07", "Major sports weekend", .10, 1.25), ("2026-11-20", "2026-11-23", "Major sports weekend", .10, 1.25),
      ("2025-12-17", "2025-12-20", "National Day", .08, 1.10), ("2026-12-17", "2026-12-20", "National Day", .08, 1.10),
      ("2025-12-31", "2026-01-02", "New Year", .10, 1.20), ("2026-12-31", "2027-01-02", "New Year", .10, 1.20),
      ("2026-01-26", "2026-01-29", "Conference week", .08, 1.12), ("2027-01-25", "2027-01-28", "Conference week", .08, 1.12),
      ("2026-02-18", "2026-03-19", "Ramadan", -.06, .92), ("2027-02-08", "2027-03-09", "Ramadan", -.06, .92),
      ("2026-03-20", "2026-03-23", "Eid al-Fitr", .12, 1.18), ("2026-05-26", "2026-05-30", "Eid al-Adha", .10, 1.15)]
def event(d):
    for s, e, n, o, a in EV:
        if T(s) <= d <= T(e): return o, a, n
    return 0, 1, ""
def expected(d, p):
    rooms, adr0, osc, mpi, ari = PROPS[p]; eo, ea, ev = event(d); m, dow = d.month, d.dayofweek
    occ = OCC[m] * osc + {6: .03, 0: .03, 1: .03, 2: .02, 3: 0, 4: -.05, 5: -.02}[dow] + eo
    adr = adr0 * ADRF[m] * ea * (1.04 if dow in (3, 4, 5) else 1)
    return occ, adr, ev
SEG = ["Corporate", "Leisure", "Groups & MICE", "Wholesale", "Airline Crew"]; SEGM = dict(zip(SEG, [1.0, 1.08, .88, .70, .52]))
PLANS = {"Corporate": {"Corporate Negotiated": .95, "Corporate Last Room Avail": 1.05, "BAR Flexible": 1.0, "Long Stay 7+": .82},
         "Leisure": {"BAR Flexible": 1.0, "Advance Purchase 14d": .9, "Non-refundable Saver": .85, "Package B&B": 1.15, "Package Half Board": 1.22, "Staycation Weekend": 1.08, "Member Rate": .95, "Early Bird": .88},
         "Groups & MICE": {"Group Block": .9, "MICE Package": 1.05}, "Wholesale": {"Wholesale Net": .72}, "Airline Crew": {"Crew Rate": .55}}
CH = ["Brand.com", "OTA", "GDS", "Direct / Sales", "Wholesaler"]; COMM = dict(zip(CH, [.03, .17, .09, .05, .12])); CHM = dict(zip(CH, [1.03, .98, 1, 1, 1]))
CHP = {"Corporate": [.2, .1, .3, .4, 0], "Leisure": [.3, .5, .02, .13, .05], "Groups & MICE": [.05, 0, .1, .85, 0], "Wholesale": [0, 0, 0, 0, 1], "Airline Crew": [0, 0, 0, 1, 0]}
MK = ["Qatar", "Saudi Arabia", "Other GCC", "United Kingdom", "Germany", "India", "USA", "Rest of world"]; MKM = dict(zip(MK, [.98, 1.02, 1.05, 1.12, 1.06, .80, 1.15, .95]))
MKP = {"Corporate": [.25, .10, .10, .15, .10, .12, .10, .08], "Leisure": [.20, .15, .15, .15, .08, .10, .07, .10], "Groups & MICE": [.10, .10, .10, .10, .10, .30, .10, .10], "Wholesale": [0, 0, 0, .2, .2, .3, 0, .3], "Airline Crew": [0, 0, 0, 0, 0, .2, 0, .8]}
LEAD = ["0-3d", "4-14d", "15-30d", "31-60d", "60d+"]
LP = {"Corporate": [.15, .40, .30, .12, .03], "Leisure": [.05, .20, .30, .30, .15], "Groups & MICE": [0, .02, .08, .30, .60], "Wholesale": [0, .05, .15, .40, .40], "Airline Crew": [0, .05, .15, .30, .50]}
LOS = {"Corporate": (["1", "2-3", "4-7"], [.45, .45, .10]), "Leisure": (["2-3", "4-7", "8+"], [.55, .35, .10]), "Groups & MICE": (["2-3", "4-7"], [.7, .3]),
       "Wholesale": (["4-7", "8+"], [.7, .3]), "Airline Crew": (["1", "2-3"], [.8, .2])}
CXL = dict(zip(CH, [.10, .22, .12, .06, .15])); NSH = dict(zip(CH, [.010, .025, .010, .008, .030]))
PLX = {"Non-refundable Saver": .1, "Advance Purchase 14d": .3, "Early Bird": .3, "BAR Flexible": 1.15, "Group Block": .5, "Wholesale Net": .8}
daily, det = [], []
for p, (rooms, adr0, osc, mpi, ari) in PROPS.items():
    for d in H:
        oe, ae, ev = expected(d, p); dow, m = d.dayofweek, d.month
        occ = float(np.clip(oe + rng.normal(0, .035), .25, .98)); adr = ae * (1 + rng.normal(0, .025))
        sold = int(round(rooms * occ)); rev = sold * adr; pen = .90 if (p == "Cluster Hotel C" and m in (6, 7, 8)) else 1
        c_occ = float(np.clip(oe / (mpi * pen) * (1 + rng.normal(0, .03)), .2, .98)); c_adr = ae / (ari * pen) * (1 + rng.normal(0, .03))
        daily.append([d, p, rooms, sold, round(rev, 2), round(c_occ, 4), round(c_adr, 2), ev])
        w = np.array([.32, .30, .14, .14, .10])
        if dow in (6, 0, 1, 2): w = w * [1.25, .85, 1, 1, 1]
        if dow in (3, 4, 5): w = w * [.7, 1.3, 1, 1, 1]
        if m in (6, 7, 8): w = w * [1, .8, 1, 1.3, 1]
        if ev: w = w * [1, 1, 1.5, 1, 1]
        w /= w.sum(); cells = {}
        for _ in range(12):
            s = SEG[rng.choice(5, p=w)]; ch = CH[rng.choice(5, p=CHP[s])]; mk = MK[rng.choice(8, p=MKP[s])]
            pl = list(PLANS[s])[rng.integers(len(PLANS[s]))]; lb = LEAD[rng.choice(5, p=LP[s])]; lo, lpp = LOS[s]; ls = lo[rng.choice(len(lo), p=lpp)]
            k = (s, ch, mk, pl, lb, ls); cells[k] = cells.get(k, 0) + rng.gamma(2, 1)
        keys = list(cells); ws = np.array([cells[k] for k in keys]); rn = rng.multinomial(sold, ws / ws.sum())
        raw = np.array([rn[i] * adr * SEGM[k[0]] * PLANS[k[0]][k[3]] * MKM[k[2]] * CHM[k[1]] * rng.lognormal(0, .05) for i, k in enumerate(keys)])
        raw = raw * (rev / raw.sum())
        for i, k in enumerate(keys):
            if rn[i] == 0: continue
            cr = min(CXL[k[1]] * PLX.get(k[3], 1) * (1.2 if dow in (3, 4, 5) and k[0] == "Leisure" else 1), .45)
            cx = int(rng.poisson(rn[i] * cr / (1 - cr))); lc = int(rng.binomial(cx, .25)); ns = int(rng.poisson(rn[i] * NSH[k[1]]))
            det.append([d, p, *k, int(rn[i]), round(raw[i], 2), round(raw[i] * COMM[k[1]], 2), cx, lc, ns])
D = pd.DataFrame(daily, columns=["stay_date", "property", "rooms_available", "rooms_sold", "room_revenue", "comp_occupancy", "comp_adr", "event"])
O = pd.DataFrame(det, columns=["stay_date", "property", "segment", "channel", "market", "rate_plan", "lead_bucket", "los_bucket", "room_nights", "room_revenue", "distribution_cost", "cancelled_rn", "late_cancel_rn", "noshow_rn"])
# ---- forward pace + rate shop
hist = D.set_index(["property", "stay_date"])
fp = lambda x: 0.92 * np.exp(-x / 55)
GAPS = [(None, "2026-12-07", "2026-12-14", .82, .94), (None, "2027-02-08", "2027-02-15", .80, .95), ("Cluster Hotel C", "2027-01-10", "2027-01-20", .85, .96),
        ("Marriott Marquis City Center Doha", "2026-12-31", "2027-01-02", 1.12, 1.03)]
pace, shop = [], []
for p, (rooms, adr0, osc, mpi, ari) in PROPS.items():
    for d in F:
        do = (d - T("2026-11-29")).days; oe, ae, ev = expected(d, p)
        gap, ga = 1.0, 1.0
        for gp, s, e, g, a in GAPS:
            if (gp is None or gp == p) and T(s) <= d <= T(e): gap, ga = g, a
        tf = rooms * float(np.clip(oe + rng.normal(0, .035), .25, .98))
        sd = d - pd.Timedelta(days=364); sf = int(hist.loc[(p, sd), "rooms_sold"]); sadr = hist.loc[(p, sd), "room_revenue"] / sf
        otb = int(round(tf * fp(do) * gap * rng.normal(1, .03))); sotb = int(round(sf * fp(do) * rng.normal(1, .03)))
        pu = int(round(tf * gap * (fp(do) - fp(do + 7)) * rng.normal(1, .1))); spu = int(round(sf * (fp(do) - fp(do + 7)) * rng.normal(1, .1)))
        gs = .12 * (2.2 if ev == "Conference week" else 1) * rng.uniform(.7, 1.3)
        pace.append([d, p, do, rooms, otb, sotb, sf, pu, spu, round(ae * ga * (1 + rng.normal(0, .02)), 2), round(sadr, 2), int(round(otb * min(gs, .5))), ev])
        bar = ae * (1 + rng.normal(0, .04)) * (.88 if (p == "Cluster Hotel B" and T("2027-01-05") <= d <= T("2027-01-20")) else 1)
        comps = ae / ari * np.exp(rng.normal(0, .08, 5)) * (1.10 if ev else 1)
        so = int(rng.binomial(5, float(np.clip((oe - .7) / .3, 0, .9))))
        shop.append([d, p, round(bar, 2), *[round(c, 2) for c in comps], so])
P = pd.DataFrame(pace, columns=["stay_date", "property", "days_out", "rooms_available", "otb_rn", "stly_otb_rn", "stly_final_rn", "pickup_7d", "stly_pickup_7d", "otb_adr", "stly_final_adr", "group_rn", "event"])
S = pd.DataFrame(shop, columns=["stay_date", "property", "our_bar", "comp_a", "comp_b", "comp_c", "comp_d", "comp_e", "comps_sold_out"])
rows = []
for p, (rooms, adr0, osc, mpi, ari) in PROPS.items():
    for m in pd.period_range("2025-11", "2027-02", freq="M"):
        days = m.days_in_month; adj = 1.04 if p == "Cluster Hotel C" else 1.01
        ob, ab = OCC[m.month] * osc * 1.02, adr0 * ADRF[m.month] * adj
        rows.append([str(m), p, rooms * days, round(rooms * days * ob), round(ab, 2), round(rooms * days * ob * ab)])
B = pd.DataFrame(rows, columns=["month", "property", "rooms_available", "budget_rn", "budget_adr", "budget_revenue"])
G = pd.DataFrame([[1, "Gulf Pharma Summit", "Marriott Marquis City Center Doha", "2026-12-08", 3, 120, 520, 260], [2, "Al Dar Annual Meeting", "Marriott Marquis City Center Doha", "2027-01-26", 2, 150, 610, 300],
    [3, "UK Tour Operator Group", "Marriott Marquis City Center Doha", "2026-12-18", 4, 60, 430, 40], [4, "Wedding Block", "Cluster Hotel B", "2027-01-14", 2, 80, 380, 220],
    [5, "Sports Federation Camp", "Cluster Hotel C", "2027-01-12", 10, 50, 340, 90], [6, "Tech Congress", "Marriott Marquis City Center Doha", "2027-02-09", 4, 200, 540, 320],
    [7, "Corporate Training", "Cluster Hotel B", "2026-12-09", 3, 70, 420, 150], [8, "Incentive Trip", "Marriott Marquis City Center Doha", "2026-12-31", 3, 90, 700, 350]],
    columns=["request_id", "account", "property", "arrival", "nights", "rooms_per_night", "offered_rate", "fb_spend_per_room_night"])
EVT = pd.DataFrame([[s, e, n, o, a] for s, e, n, o, a in EV], columns=["start", "end", "event", "occ_impact_assumed", "rate_multiplier_assumed"])
BR = [["Role: Cluster Revenue Management Analyst, Marriott Marquis City Center Doha (cluster scope). ALL DATA ASSUMED."], [""],
 ["1. Budget vs actual: where are we ahead or behind by month and hotel, and how much of the variance is volume (occupancy) versus rate?"],
 ["2. Forward pace: for the next 90 days, how do rooms on the books compare with last year, what is the forecast, and which dates need action?"],
 ["3. Pricing: what BAR should we load for the next 30 days given forecast occupancy, events and the competitor rate shop?"],
 ["4. Groups: for each pending request, accept, counter or decline after displacement of transient demand. What minimum rate do we counter with?"],
 ["5. Distribution: which channels and lead times deliver the best net revenue, and what is the saving from shifting OTA volume to direct?"],
 ["6. Cancellations: what are cancellation and no-show patterns, and how many rooms should we overbook on full nights?"],
 ["7. Market position: where do we under-index to the competitive set (MPI, ARI, RGI), is it a rate or an occupancy problem, and what is it worth in QAR?"],
 ["8. Cluster: on dates where Marquis is nearly full, can sister hotels take the overflow?"]]
GU = [["Occ = sold/available. ADR = revenue/sold. RevPAR = revenue/available. MPI/ARI/RGI = hotel / comp set x 100."], ["OTB = on the books. STLY = same time last year (same days out, same weekday). Pace = OTB / STLY OTB - 1."],
      ["Forecast = average of the multiplicative and additive pickup methods. Net ADR = (revenue - distribution cost) / room nights."], ["ALL DATA IS ASSUMED FOR PRACTICE, not Marriott figures."]]
with pd.ExcelWriter("data.xlsx", engine="openpyxl") as w:
    for n, df in [("Booking detail", O), ("Daily actuals", D), ("Forward pace", P), ("Rate shop", S), ("Budget", B), ("Group requests", G), ("Events", EVT)]: df.to_excel(w, sheet_name=n, index=False)
    pd.DataFrame(BR, columns=["Brief"]).to_excel(w, sheet_name="Brief", index=False); pd.DataFrame(GU, columns=["Guide"]).to_excel(w, sheet_name="Guide", index=False)
print(len(O), len(D), len(P), len(S), len(B))
