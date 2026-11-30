"""SYNTHETIC cashback-app dataset (assumed, illustrative). Not Joko data. Fixed seed."""
import numpy as np, pandas as pd
rng = np.random.default_rng(11)
TODAY = pd.Timestamp("2026-11-29")
MONTHS = pd.period_range("2025-01", "2026-11", freq="M"); NM = len(MONTHS); N = 40000
sig = lambda x: 1 / (1 + np.exp(-x))
# ---------------- users
w = np.linspace(.6, 1.5, NM); w /= w.sum(); cnt = rng.multinomial(N, w)
sm = np.repeat(np.arange(NM), cnt)
us_share = 0.06 + 0.26 * sm / (NM - 1)
u = rng.random(N)
country = np.where(u < us_share, "US", np.where(rng.random(N) < .62, "FR", "ES"))
CH = ["organic", "referral", "app_store_search", "paid_social", "influencer"]
CHP = {"FR": [.30, .18, .22, .18, .12], "ES": [.30, .16, .22, .20, .12], "US": [.15, .10, .20, .35, .20]}
channel = np.empty(N, object)
for c in CHP:
    m = country == c; channel[m] = rng.choice(CH, m.sum(), p=CHP[c])
CAC = {"organic": 0, "referral": 3.0, "app_store_search": 2.2, "paid_social": 3.6, "influencer": 4.5}; CM = {"FR": 1, "ES": .85, "US": 1.7}
cac = np.array([CAC[c] * CM[k] for c, k in zip(channel, country)]) * rng.lognormal(0, .15, N); cac[channel == "referral"] = 3.0 * np.array([CM[k] for k in country[channel == "referral"]])
day = np.array([rng.integers(0, MONTHS[i].days_in_month) for i in sm])
sdate = np.array([MONTHS[i].start_time + pd.Timedelta(days=int(d)) for i, d in zip(sm, day)], dtype="datetime64[ns]")
sdate = np.minimum(sdate, np.datetime64("2026-11-28"))
ios = rng.random(N) < np.where(country == "US", .62, np.where(country == "FR", .55, .50))
adj = np.select([np.isin(channel, ["referral", "app_store_search"]), channel == "paid_social"], [.06, -.06], 0)
onb = rng.random(N) < np.clip(.74 + adj, .5, .9)
push = onb & (rng.random(N) < np.where(ios, .48, .72)); ext = onb & (rng.random(N) < np.where(country == "US", .30, .22))
CE = {"organic": .15, "referral": .40, "app_store_search": .10, "paid_social": -.25, "influencer": -.05}
e = np.array([CE[c] for c in channel]) + np.where(country == "US", -.15, 0) + .5 * onb + .25 * push + .35 * ext + rng.normal(0, .8, N)
users = pd.DataFrame({"user_id": np.arange(1, N + 1), "signup_date": pd.to_datetime(sdate), "country": country, "channel": channel, "platform": np.where(ios, "iOS", "Android"),
                      "onboarded": onb.astype(int), "push_opt_in": push.astype(int), "extension_installed": ext.astype(int), "acquisition_cost": cac.round(2)})
# ---------------- merchants
CAT = {"Fashion": (12, .08, 85, .12), "Beauty": (7, .09, 45, .14), "Electronics": (9, .025, 220, .07), "Travel": (6, .035, 380, .04), "Home": (8, .06, 110, .09), "Grocery": (6, .02, 55, .15), "Sports": (7, .07, 90, .10), "Food Delivery": (9, .05, 28, .20)}
mr = []
for cat, (n, cm, aov, cv) in CAT.items():
    for i in range(n): mr.append([cat, cm * 1.3 * rng.lognormal(0, .15), aov * rng.lognormal(0, .2), cv * rng.lognormal(0, .15)])
M = pd.DataFrame(mr, columns=["category", "commission_rate", "aov", "base_conv"]); M.insert(0, "merchant_id", np.arange(1, len(M) + 1))
M["merchant_name"] = [f"{c} Merchant {i:02d}" for c, i in zip(M.category, M.groupby("category").cumcount() + 1)]
M["country_focus"] = rng.choice(["ALL", "FR", "ES", "US"], len(M), p=[.55, .15, .12, .18]); M["pop"] = rng.lognormal(0, .8, len(M))
M["cashback_share"] = rng.uniform(.35, .60, len(M)); ll = rng.choice(len(M), 7, replace=False); M.loc[ll, "cashback_share"] = rng.uniform(1.05, 1.5, 7)
# ---------------- boosts
bm = rng.choice(M.merchant_id, 40, p=M["pop"] / M["pop"].sum()); bs = pd.to_datetime("2025-03-01") + pd.to_timedelta(rng.integers(0, 600, 40), unit="D")
bl = rng.choice([7, 10, 14], 40); bmult = rng.choice([1.5, 2.0, 2.5, 3.0], 40)
B = pd.DataFrame({"boost_id": np.arange(1, 41), "merchant_id": bm, "start_date": bs, "end_date": bs + pd.to_timedelta(bl - 1, unit="D"), "cashback_multiplier": bmult})
B["_uplift"] = 1 + (B.cashback_multiplier - 1) * rng.uniform(.1, .55, 40); B["_traffic"] = rng.uniform(.05, .14, 40)
B = B[B.end_date < TODAY].reset_index(drop=True); B["boost_id"] = np.arange(1, len(B) + 1)
# ---------------- activity loop
DEC = {"FR": .80, "ES": .78, "US": .66}; decay = np.array([DEC[c] for c in country]); first_cb = np.zeros(N, bool); first_done = np.zeros(N, bool)
CIDX = {c: np.where((M.country_focus == "ALL") | (M.country_focus == c))[0] for c in ["FR", "ES", "US"]}
cl, od = [], []; cid = oid = 0; sdt = pd.to_datetime(sdate)
for mi, per in enumerate(MONTHS):
    mend = min(per.end_time.normalize(), TODAY - pd.Timedelta(days=1)); mstart = per.start_time
    el = np.where(sdt <= mend)[0]
    if not len(el): continue
    age = mi - sm[el]; p = sig(-.1 + .9 * e[el]) * decay[el] ** age * np.where(age == 0, 1.25, 1) * (1 + .25 * first_cb[el])
    act = rng.random(len(el)) < np.clip(p, 0, .95); uu = el[act]
    if not len(uu): continue
    k = 1 + rng.poisson(1.8 * np.exp(.35 * e[uu])); ur = np.repeat(uu, k); nr = len(ur)
    lo = np.maximum(mstart.value, sdt[ur].values.astype("int64")); hi = np.full(nr, mend.value + 1)
    cd = pd.to_datetime((lo + (rng.random(nr) * (hi - lo)).astype("int64") // 86400000000000 * 86400000000000)).normalize()
    mer = np.empty(nr, int)
    for c in CIDX:
        mk = country[ur] == c; pw = M["pop"].values[CIDX[c]]; mer[mk] = CIDX[c][rng.choice(len(CIDX[c]), mk.sum(), p=pw / pw.sum())]
    uplift = np.ones(nr); bid = np.zeros(nr, int); bmu = np.ones(nr)
    for _, b in B.iterrows():
        inw = (cd >= b.start_date) & (cd <= b.end_date)
        if not inw.any(): continue
        mv = inw & (rng.random(nr) < b._traffic) & np.isin(country[ur], list(set(["FR", "ES", "US"]) if M.country_focus[b.merchant_id - 1] == "ALL" else [M.country_focus[b.merchant_id - 1]]))
        mer[mv] = b.merchant_id - 1
        bw = inw & (mer == b.merchant_id - 1); uplift[bw] = b._uplift; bid[bw] = b.boost_id; bmu[bw] = b.cashback_multiplier
    pc = np.clip(M.base_conv.values[mer] * np.exp(.3 * e[ur]) * uplift, 0, .6); conv = rng.random(nr) < pc
    ids = cid + 1 + np.arange(nr); cid += nr
    cl.append(pd.DataFrame({"click_id": ids, "user_id": ur + 1, "merchant_id": mer + 1, "click_date": cd, "converted": conv.astype(int)}))
    ci = np.where(conv)[0]
    if len(ci):
        mm = mer[ci]; us = ur[ci]; val = M.aov.values[mm] * np.where(country[us] == "US", 1.25, 1) * rng.lognormal(0, .5, len(ci)) * rng.lognormal(-.125, .0, len(ci))
        rej = rng.random(len(ci)) < np.where(M.category.values[mm] == "Travel", .13, .07)
        com = val * M.commission_rate.values[mm] * np.clip(rng.normal(1, .04, len(ci)), .8, 1.2); cb = com * M.cashback_share.values[mm] * bmu[ci]
        com = np.where(rej, 0, com); cb = np.where(rej, 0, cb)
        od.append(pd.DataFrame({"order_id": oid + 1 + np.arange(len(ci)), "click_id": ids[ci], "user_id": us + 1, "merchant_id": mm + 1, "order_date": cd[ci], "order_value": val.round(2),
                                "commission": com.round(2), "cashback_paid": cb.round(2), "status": np.where(rej, "rejected", "confirmed"), "is_boosted": (bid[ci] > 0).astype(int), "boost_id": bid[ci]}))
        oid += len(ci)
        o = od[-1]; ok = o[o.status == "confirmed"]; new = ~first_done[ok.user_id.values - 1]
        if new.any():
            iu = ok.user_id.values[new] - 1; f = ok[new].drop_duplicates("user_id"); ix = f.user_id.values - 1
            pct = (f.cashback_paid / f.order_value).values; first_cb[ix] = pct >= .04; first_done[ix] = True
C = pd.concat(cl, ignore_index=True); O = pd.concat(od, ignore_index=True)
M_out = M.drop(columns=["pop", "base_conv", "aov"]); M_out["cashback_rate"] = (M.commission_rate * M.cashback_share).round(4); M_out["commission_rate"] = M_out.commission_rate.round(4); M_out["cashback_share"] = M_out.cashback_share.round(3)
for n, d in [("users", users), ("merchants", M_out), ("clicks", C), ("orders", O), ("boosts", B[["boost_id", "merchant_id", "start_date", "end_date", "cashback_multiplier"]])]:
    d.to_csv(f"data/{n}.csv.gz", index=False)
print(len(users), len(M_out), len(C), len(O), len(B), O.status.value_counts().to_dict(), round(C.converted.mean(), 3))
