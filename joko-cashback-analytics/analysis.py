"""Analytics for a synthetic cashback app (assumed data). All money in EUR."""
import re
from pathlib import Path
import numpy as np
import pandas as pd

TODAY = pd.Timestamp("2026-11-29")


def load(path):
    p = Path(path)
    U = pd.read_csv(p / "users.csv.gz", parse_dates=["signup_date"]); M = pd.read_csv(p / "merchants.csv.gz")
    C = pd.read_csv(p / "clicks.csv.gz", parse_dates=["click_date"]); O = pd.read_csv(p / "orders.csv.gz", parse_dates=["order_date"])
    B = pd.read_csv(p / "boosts.csv.gz", parse_dates=["start_date", "end_date"])
    O["net"] = np.where(O.status == "confirmed", O.commission - O.cashback_paid, 0.0)
    return U, M, C, O, B


def user_table(U, O, M):
    c = O[O.status == "confirmed"].sort_values(["user_id", "order_date", "order_id"])
    first = c.groupby("user_id").head(1).set_index("user_id")
    t = U.set_index("user_id").copy()
    t["first_order_date"] = first.order_date; t["first_order_value"] = first.order_value; t["first_boosted"] = first.is_boosted
    t["first_cb_pct"] = first.cashback_paid / first.order_value
    t["first_category"] = first.merchant_id.map(M.set_index("merchant_id").category)
    t["orders"] = c.groupby("user_id").size(); t["net_total"] = c.groupby("user_id").net.sum()
    t[["orders", "net_total"]] = t[["orders", "net_total"]].fillna(0)
    cc = c.merge(first.order_date.rename("fd"), left_on="user_id", right_index=True)
    cc["d"] = (cc.order_date - cc.fd).dt.days
    rep = cc[(cc.d > 0) & (cc.d <= 30)].user_id.unique()
    t["repeat_30d"] = t.index.isin(rep).astype(float)
    t.loc[t.first_order_date.isna() | (t.first_order_date > TODAY - pd.Timedelta(days=30)), "repeat_30d"] = np.nan
    t["days_to_first"] = (t.first_order_date - t.signup_date).dt.days
    return t.reset_index()


def funnel(T, C, by=None):
    clicked = set(C.user_id.unique()); T = T.assign(clicked=T.user_id.isin(clicked).astype(int), ordered=T.first_order_date.notna().astype(int))
    T["eligible_rep"] = T.repeat_30d.notna().astype(int); T["repeated"] = (T.repeat_30d == 1).astype(int)
    g = T.groupby(by) if by else T.assign(all="All users").groupby("all")
    r = g.agg(signups=("user_id", "size"), onboarded=("onboarded", "sum"), clicked=("clicked", "sum"), ordered=("ordered", "sum"), eligible=("eligible_rep", "sum"), repeated=("repeated", "sum")).reset_index()
    return r


def cohort_retention(T, O, kmax=9):
    c = O[O.status == "confirmed"][["user_id", "order_date"]].copy(); c["om"] = c.order_date.dt.to_period("M")
    T = T.assign(sm=T.signup_date.dt.to_period("M")); x = c.merge(T[["user_id", "sm"]], on="user_id"); x["k"] = (x.om - x.sm).apply(lambda z: z.n)
    act = x[(x.k >= 0) & (x.k <= kmax)].groupby(["sm", "k"]).user_id.nunique().unstack().reindex(columns=range(kmax + 1))
    size = T.groupby("sm").size(); last_full = pd.Period("2026-10", "M")
    ret = act.div(size, axis=0)
    for k in range(kmax + 1):
        ret.loc[[i for i in ret.index if i + k > last_full], k] = np.nan
    ret.index = ret.index.astype(str); return ret


def payback(T, O, horizon=6):
    cut = TODAY - pd.Timedelta(days=30 * horizon); el = T[T.signup_date <= cut]
    c = O[(O.status == "confirmed") & O.user_id.isin(el.user_id)].merge(el[["user_id", "signup_date"]], on="user_id")
    c["b"] = ((c.order_date - c.signup_date).dt.days // 30).clip(upper=horizon - 1)
    rows = []
    for (co, ch), g in el.groupby(["country", "channel"]):
        ids = set(g.user_id); cc = c[c.user_id.isin(ids)]; per = cc.groupby("b").net.sum().reindex(range(horizon), fill_value=0) / len(g)
        cum = per.cumsum(); cac = g.acquisition_cost.mean(); pb = next((k + 1 for k in range(horizon) if cum.iloc[k] >= cac), None)
        rows.append({"country": co, "channel": ch, "users": len(g), "cac": cac, "net_90d": cum.iloc[2], "net_180d": cum.iloc[horizon - 1], "payback_month": pb if pb else np.nan,
                     **{f"m{k+1}": cum.iloc[k] for k in range(horizon)}})
    r = pd.DataFrame(rows); r["status"] = np.where(r.payback_month.isna(), f"Not within {horizon} months", np.where(r.payback_month <= 3, "Pays back in 3 months", "Pays back later")); return r


def merchant_econ(M, C, O):
    cl = C.groupby("merchant_id").size().rename("clicks"); od = O.groupby("merchant_id").agg(orders=("order_id", "size"), rejected=("status", lambda s: (s == "rejected").sum()), commission=("commission", "sum"), cashback=("cashback_paid", "sum"), net=("net", "sum"), gmv=("order_value", "sum"))
    m = M.set_index("merchant_id").join(cl).join(od).fillna(0).reset_index()
    m["conversion"] = m.orders / m.clicks.replace(0, np.nan); m["epc"] = m.net / m.clicks.replace(0, np.nan); m["reject_rate"] = m.rejected / m.orders.replace(0, np.nan)
    m["take_rate"] = m.commission / m.gmv.replace(0, np.nan); m["cashback_pct_of_commission"] = m.cashback / m.commission.replace(0, np.nan); return m


def boost_eval(B, O, M):
    c = O[O.status == "confirmed"].merge(M[["merchant_id", "category"]], on="merchant_id"); rows = []
    for _, b in B.iterrows():
        L = (b.end_date - b.start_date).days + 1; s0, e0 = b.start_date - pd.Timedelta(days=L), b.start_date - pd.Timedelta(days=1)
        cat = M.loc[M.merchant_id == b.merchant_id, "category"].iloc[0]; mine = c[c.merchant_id == b.merchant_id]; peers = c[(c.category == cat) & (c.merchant_id != b.merchant_id)]
        w = lambda d, a, z: d[(d.order_date >= a) & (d.order_date <= z)]
        mb, mp = w(mine, b.start_date, b.end_date), w(mine, s0, e0); pb, pp = w(peers, b.start_date, b.end_date), w(peers, s0, e0)
        trend = pb.net.sum() / pp.net.sum() if pp.net.sum() > 0 else 1.0; ot = len(pb) / len(pp) if len(pp) else 1.0
        exp_net, exp_ord = mp.net.sum() * trend, len(mp) * ot
        rows.append({"boost_id": b.boost_id, "merchant_id": b.merchant_id, "category": cat, "start": b.start_date, "days": L, "cashback_multiplier": b.cashback_multiplier,
                     "orders_boost": len(mb), "orders_expected": exp_ord, "net_boost": mb.net.sum(), "net_expected": exp_net, "cashback_boost": mb.cashback_paid.sum(),
                     "incremental_orders": len(mb) - exp_ord, "incremental_net": mb.net.sum() - exp_net, "baseline_orders": len(mp)})
    r = pd.DataFrame(rows); r["verdict"] = np.where(r.baseline_orders < 5, "Too few orders to judge", np.where(r.incremental_net > 0, "Paid for itself", "Lost money")); return r


FEATS_CAT = ["country", "channel", "platform", "first_category"]; FEATS_NUM = ["onboarded", "push_opt_in", "extension_installed", "first_cb_pct", "first_boosted", "days_to_first", "log_value"]


def model_data(T):
    d = T[T.repeat_30d.notna()].copy(); d["log_value"] = np.log1p(d.first_order_value); d["y"] = d.repeat_30d.astype(int)
    X = pd.get_dummies(d[FEATS_CAT + FEATS_NUM], columns=FEATS_CAT, drop_first=False).astype(float); return d, X


def fit_models(T, split="2026-04-01"):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.preprocessing import StandardScaler
    d, X = model_data(T); tr = d.first_order_date < pd.Timestamp(split); te = ~tr
    sc = StandardScaler().fit(X[tr]); lr = LogisticRegression(max_iter=2000, C=.5).fit(sc.transform(X[tr]), d.y[tr])
    hgb = HistGradientBoostingClassifier(max_depth=3, learning_rate=.06, max_iter=250, random_state=0).fit(X[tr], d.y[tr])
    p_lr = lr.predict_proba(sc.transform(X[te]))[:, 1]; p_h = hgb.predict_proba(X[te])[:, 1]
    res = {"auc_lr": roc_auc_score(d.y[te], p_lr), "auc_hgb": roc_auc_score(d.y[te], p_h), "n_train": int(tr.sum()), "n_test": int(te.sum()), "base_rate": float(d.y.mean()), "split": split}
    coef = pd.DataFrame({"feature": X.columns, "coef": lr.coef_[0]}); coef["odds_ratio"] = np.exp(coef.coef); res["drivers"] = coef.reindex(coef.coef.abs().sort_values(ascending=False).index)
    best = p_lr if res["auc_lr"] >= res["auc_hgb"] else p_h; t = d[te].assign(score=best); t["decile"] = pd.qcut(t.score.rank(method="first"), 10, labels=False) + 1
    res["deciles"] = t.groupby("decile").agg(users=("y", "size"), avg_score=("score", "mean"), repeat_rate=("y", "mean")).reset_index(); res["test"] = t; res["best"] = "Logistic regression" if res["auc_lr"] >= res["auc_hgb"] else "Gradient boosting"
    return res


def readable(name):
    return re.sub(r"_", " ", name).replace("first category ", "first order in ").replace("channel ", "channel: ").replace("country ", "country: ").replace("platform ", "platform: ")


BLOCK = re.compile(r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|pragma|install|load|export|import|call|set|read_csv|read_parquet|read_json|glob|httpfs)\b", re.I)


def safe_sql(q):
    q = q.strip().rstrip(";").strip()
    if ";" in q: return None, "Only one statement is allowed."
    if not re.match(r"^(select|with)\b", q, re.I): return None, "Only SELECT queries are allowed."
    if BLOCK.search(q): return None, "That statement type is not allowed (read-only)."
    return q, None


def connect(U, M, C, O, B):
    import duckdb
    con = duckdb.connect(); [con.register(n, d) for n, d in [("users", U), ("merchants", M), ("clicks", C), ("orders", O), ("boosts", B)]]
    return con
