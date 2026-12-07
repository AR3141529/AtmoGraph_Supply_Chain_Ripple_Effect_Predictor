# %% [markdown]
# # AtmoGraph – Risk Analysis (Part 2 of Disruption Detection & Risk Analysis)
# **Module:** Risk Analysis  |  **Builds on:** `01_AtmoGraph_Disruption_Detection_Complete.ipynb`
#
# Disruption detection (NLP + delay/severity/permanent-change baselines) is already done.
# This notebook turns those outputs into a **risk analysis**:
#
# | Part | Question answered | Data |
# |---|---|---|
# | A | How bad is a disruption? (impact score, risk tiers) | `recovery_cleaned.csv` (100,000 past disruptions) |
# | B | Which disruption scenarios carry the most risk? Does a backup supplier help? | same |
# | C | Can risk be predicted at detection time? (baseline vs ML, hold-out evaluation) | same, 6 detection-time features |
# | D | Which companies are most critical / most exposed in the supply network? | `sectivia-relations.xml` (556 supplier->customer links) |
# | E | What happens if a given company is disrupted? (scenario simulator, NLP hook) | graph + Part C scores |
#
# **Honesty rules (same as the detection notebook):** only detection-time features are used for prediction (no leakage);
# all metrics come from a 20 % hold-out test set; assumptions are listed explicitly.

# %%
import os, re, json, warnings, random
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
import networkx as nx, joblib
from scipy import stats
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.calibration import calibration_curve
from sklearn.metrics import (roc_auc_score, average_precision_score, roc_curve, precision_recall_curve, accuracy_score,
                             precision_score, recall_score, f1_score, brier_score_loss, confusion_matrix,
                             mean_absolute_error, mean_squared_error, r2_score)
warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", context="notebook")
RS = 42; random.seed(RS); np.random.seed(RS)

try:    ROOT = Path(__file__).resolve().parent.parent
except NameError: ROOT = Path.cwd().parent if Path.cwd().name == "code" else Path.cwd()
DATA, FIG, RES, MOD = ROOT/"data", ROOT/"figures", ROOT/"results", ROOT/"models"
for d in (FIG, RES, MOD): d.mkdir(exist_ok=True, parents=True)
def savefig(name):
    plt.tight_layout(); plt.savefig(FIG/f"{name}.png", dpi=150, bbox_inches="tight"); plt.show(); plt.close()
PAL = {"Low":"#4C9F70","Moderate":"#F2C14E","High":"#F08A4B","Critical":"#C0392B"}
print("Project root:", ROOT)

# %% [markdown]
# ## 1. Load data
# * `recovery_cleaned.csv` – 100,000 past disruptions (output of the detection notebook's cleaning step).
# * `sectivia-relations.xml` – the supply-chain relations (a flat OpenDocument spreadsheet, 14 columns x 556 rows); parsed directly.
# * `run_config.json` – settings of the detection run (seed 42, 80/20 split, 6 detection-time features) re-used here.

# %%
cfg = json.load(open(DATA/"run_config.json"))
FEATURES = cfg["features"]; TEST_SIZE = cfg["test_size"]; RS = cfg["random_state"]
rec = pd.read_csv(DATA/"recovery_cleaned.csv")

def read_flat_ods(path):
    ns = {"t":"urn:oasis:names:tc:opendocument:xmlns:table:1.0","x":"urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
    T = "{%s}" % ns["t"]; rows = []
    for r in ET.parse(path).iter(T+"table-row"):
        rep = int(r.get(T+"number-rows-repeated","1")); vals = []
        for c in r:
            if c.tag not in (T+"table-cell", T+"covered-table-cell"): continue
            rc = int(c.get(T+"number-columns-repeated","1"))
            vals += [" ".join("".join(p.itertext()) for p in c.findall("x:p", ns))] * min(rc, 50)
        if any(vals) and rep < 100: rows += [vals]*rep
    return pd.DataFrame(rows[1:], columns=rows[0])
edges = read_flat_ods(DATA/"sectivia-relations.xml")
print("recovery:", rec.shape, "| edges:", edges.shape, "| missing values in recovery:", int(rec.isna().sum().sum()))
edges.head(3)

# %% [markdown]
# ## 2. Part A – Quantifying disruption impact (risk score)
# A single **Impact Score (0-1)** combines the four outcome measures already in the data, using fixed, documented weights
# (so the score does not depend on any fitted model):
#
# `Impact = 0.30*severity + 0.25*production impact + 0.20*revenue loss + 0.25*recovery time`
#
# Each term is scaled to 0-1 (severity (s-1)/4; production impact %/100; revenue loss on a log10 scale between $10k and $400M; recovery days capped at 300 / 300).
# **Risk tiers** use thresholds learned on the *training* split only: Low (< P50), Moderate (P50-P75), High (P75-P90), Critical (>= P90).
# A disruption is labelled **high-risk** when it is High or Critical (top 25 %).

# %%
W = dict(sev=0.30, prod=0.25, rev=0.20, rec=0.25)
def impact_score(d):
    sev = (d.disruption_severity-1)/4
    prod = d.production_impact_pct/100
    rev = ((np.log10(d.revenue_loss_usd)-4)/(np.log10(4e8)-4)).clip(0,1)
    rcv = (d.full_recovery_days.clip(upper=300))/300
    return W["sev"]*sev + W["prod"]*prod + W["rev"]*rev + W["rec"]*rcv
rec["impact_score"] = impact_score(rec)

idx_tr, idx_te = train_test_split(rec.index, test_size=TEST_SIZE, random_state=RS)   # same split as detection notebook
q50, q75, q90 = rec.loc[idx_tr,"impact_score"].quantile([.5,.75,.9])
def tier(s): return np.select([s>=q90, s>=q75, s>=q50], ["Critical","High","Moderate"], "Low")
rec["risk_tier"] = tier(rec.impact_score.values)
rec["high_risk"] = (rec.impact_score >= q75).astype(int)
print(f"thresholds (train): P50={q50:.3f} P75={q75:.3f} P90={q90:.3f}")
print(rec.risk_tier.value_counts(normalize=True).round(3).to_dict())
print("component correlation with impact:\n", rec[["disruption_severity","production_impact_pct","revenue_loss_usd","full_recovery_days","impact_score"]].corr(method="spearman")["impact_score"].round(2))

fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
sns.histplot(rec.impact_score, bins=60, color="#34607f", ax=ax[0])
for v, l, c in [(q50,"P50","#4C9F70"),(q75,"P75","#F08A4B"),(q90,"P90","#C0392B")]:
    ax[0].axvline(v, color=c, ls="--"); ax[0].text(v, ax[0].get_ylim()[1]*0.95, l, color=c, ha="left")
ax[0].set(title="Impact score distribution with risk-tier thresholds", xlabel="Impact score (0-1)", ylabel="Disruptions")
vc = rec.risk_tier.value_counts().reindex(["Low","Moderate","High","Critical"])
ax[1].bar(vc.index, vc.values, color=[PAL[k] for k in vc.index])
for i, v in enumerate(vc.values): ax[1].text(i, v, f"{v:,}\n({v/len(rec):.0%})", ha="center", va="bottom")
ax[1].set(title="Disruptions per risk tier", ylabel="Disruptions"); ax[1].set_ylim(0, vc.max()*1.2)
savefig("01_impact_score_and_tiers")

# %% [markdown]
# ## 3. Part B – Risk register: which scenarios are riskiest?
# * **Likelihood** = share of all recorded disruptions that fall in the scenario.
# * **Impact** = mean impact score.
# * **Risk index** = likelihood x impact, rescaled so the top scenario = 100 (frequent *and* damaging scenarios rank first).

# %%
def register(by):
    g = rec.groupby(by).agg(events=("impact_score","size"), mean_impact=("impact_score","mean"),
                            pct_high_risk=("high_risk","mean"), mean_severity=("disruption_severity","mean"),
                            mean_recovery_days=("full_recovery_days","mean"), mean_revenue_loss_usd=("revenue_loss_usd","mean"),
                            total_revenue_loss_usd=("revenue_loss_usd","sum")).reset_index()
    g["likelihood"] = g.events/len(rec)
    g["risk_index"] = 100*(g.likelihood*g.mean_impact)/(g.likelihood*g.mean_impact).max()
    return g.sort_values("risk_index", ascending=False).reset_index(drop=True)
reg_type = register("disruption_type_std"); reg_ind = register("industry"); reg_reg = register("supplier_region")
reg_ti = register(["disruption_type_std","industry"])
reg_type.to_csv(RES/"risk_register_by_disruption_type.csv", index=False)
reg_ind.to_csv(RES/"risk_register_by_industry.csv", index=False)
reg_reg.to_csv(RES/"risk_register_by_region.csv", index=False)
reg_ti.to_csv(RES/"risk_register_type_x_industry.csv", index=False)
print(reg_type.round(3).to_string()); print(reg_ti.head(8).round(3).to_string())

# heatmaps
fig, ax = plt.subplots(1, 2, figsize=(14, 4.8))
pv = rec.pivot_table(index="disruption_type_std", columns="industry", values="impact_score", aggfunc="mean")
sns.heatmap(pv, annot=True, fmt=".3f", cmap="YlOrRd", ax=ax[0], cbar_kws={"label":"mean impact"}); ax[0].set(title="Mean impact score: disruption type x industry", xlabel="", ylabel="")
pv2 = rec.pivot_table(index="disruption_type_std", columns="industry", values="high_risk", aggfunc="mean")
sns.heatmap(pv2, annot=True, fmt=".0%", cmap="YlOrRd", ax=ax[1], cbar_kws={"label":"share high-risk"}); ax[1].set(title="Share of high-risk events: type x industry", xlabel="", ylabel="")
savefig("02_risk_heatmap_type_x_industry")

# risk matrix (likelihood vs impact)
fig, ax = plt.subplots(figsize=(8.5, 6))
sc = ax.scatter(reg_type.likelihood*100, reg_type.mean_impact, s=reg_type.total_revenue_loss_usd/reg_type.total_revenue_loss_usd.max()*2500+100,
                c=reg_type.risk_index, cmap="YlOrRd", edgecolor="k", alpha=.85)
for _, r in reg_type.iterrows(): ax.annotate(r.disruption_type_std, (r.likelihood*100, r.mean_impact), xytext=(8, 8), textcoords="offset points", fontsize=9)
ax.axhline(rec.impact_score.mean(), color="grey", ls=":"); ax.axvline(100/6, color="grey", ls=":")
ax.set(title="Risk matrix by disruption type (bubble = total revenue loss)", xlabel="Likelihood: share of all disruptions (%)", ylabel="Impact: mean impact score")
plt.colorbar(sc, label="Risk index (top = 100)"); ax.margins(.15)
savefig("03_risk_matrix_disruption_type")

# %% [markdown]
# ### 3.1 Does a backup supplier reduce risk? (mitigation analysis)
# Welch t-test + Cohen's d on outcomes, and a 95 % bootstrap interval for the difference. The backup flag is known **before** a disruption, so it is a genuine mitigation lever.

# %%
def cohen_d(a, b): 
    s = np.sqrt(((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2)); return (a.mean()-b.mean())/s
rows = []
rng = np.random.default_rng(RS)
for col, lab in [("full_recovery_days","Full recovery (days)"),("impact_score","Impact score"),("production_impact_pct","Production impact (%)"),
                 ("revenue_loss_usd","Revenue loss (USD)"),("disruption_severity","Severity (1-5)"),("high_risk","P(high-risk)"),("permanent_supplier_change","P(permanent supplier change)")]:
    a = rec.loc[rec.has_backup_supplier==1, col].astype(float); b = rec.loc[rec.has_backup_supplier==0, col].astype(float)
    t, p = stats.ttest_ind(a, b, equal_var=False)
    boots = [rng.choice(a.values, 2000).mean()-rng.choice(b.values, 2000).mean() for _ in range(300)]
    rows.append(dict(metric=lab, with_backup=a.mean(), without_backup=b.mean(), diff=a.mean()-b.mean(),
                     pct_change=100*(a.mean()/b.mean()-1), ci95_low=np.percentile(boots,2.5), ci95_high=np.percentile(boots,97.5),
                     cohens_d=cohen_d(a,b), p_value=p))
mit = pd.DataFrame(rows); mit.to_csv(RES/"mitigation_backup_supplier.csv", index=False); print(mit.round(4).to_string())

fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
sns.boxplot(data=rec, x="has_backup_supplier", y="full_recovery_days", showfliers=False, palette=["#C0392B","#4C9F70"], ax=ax[0]); ax[0].set(title="Recovery time", xlabel="Has backup supplier (0/1)", ylabel="Days")
sns.barplot(data=rec, x="disruption_type_std", y="full_recovery_days", hue="has_backup_supplier", palette=["#C0392B","#4C9F70"], errorbar=("ci",95), ax=ax[1])
ax[1].set(title="Mean recovery days by disruption type", xlabel="", ylabel="Days"); ax[1].tick_params(axis="x", rotation=30); ax[1].legend(title="Backup")
sns.barplot(data=rec, x="disruption_type_std", y="high_risk", hue="has_backup_supplier", palette=["#C0392B","#4C9F70"], errorbar=("ci",95), ax=ax[2])
ax[2].set(title="Share of high-risk events", xlabel="", ylabel="P(high-risk)"); ax[2].tick_params(axis="x", rotation=30); ax[2].legend(title="Backup")
savefig("04_backup_supplier_mitigation")

# other drivers
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
for a, c, ttl in zip(ax, ["supplier_region","supplier_tier","supplier_size"], ["Region","Supplier tier","Supplier size"]):
    g = rec.groupby(c).high_risk.mean().sort_values(ascending=False); sns.barplot(x=g.index.astype(str), y=g.values, color="#34607f", ax=a)
    a.axhline(rec.high_risk.mean(), color="red", ls="--", lw=1); a.set(title=f"High-risk share by {ttl.lower()}", xlabel="", ylabel="P(high-risk)"); a.tick_params(axis="x", rotation=25)
savefig("05_risk_by_region_tier_size")

# %% [markdown]
# ## 4. Part C – Risk prediction (baseline vs ML)
# **Model 4 – High-risk classifier** (binary, top-25 % impact) and **Model 5 – Impact-score regressor**.
# Inputs = the six detection-time features from `run_config.json` (no outcome columns, no `response_type`). Same 80/20 split and seed as the detection notebook.
# Models are fitted without class re-weighting so predicted probabilities stay calibrated; the decision threshold is the training base rate (25 %). Baselines: most-frequent class / training mean. Models: Logistic Regression, Random Forest, Gradient Boosting.

# %%
CAT = ["disruption_type_std","industry","supplier_region","supplier_size","supplier_tier"]; BIN = ["has_backup_supplier"]
Xall = rec[FEATURES].copy(); Xall["supplier_tier"] = Xall.supplier_tier.astype(str)
Xtr, Xte = Xall.loc[idx_tr], Xall.loc[idx_te]
ytr_c, yte_c = rec.loc[idx_tr,"high_risk"], rec.loc[idx_te,"high_risk"]
ytr_r, yte_r = rec.loc[idx_tr,"impact_score"], rec.loc[idx_te,"impact_score"]
def prep(): return ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT), ("b","passthrough",BIN)])
clf_models = {"Baseline (most frequent)": DummyClassifier(strategy="most_frequent"),
              "Logistic Regression": LogisticRegression(max_iter=1000, random_state=RS),
              "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=50, n_jobs=-1, random_state=RS),
              "Gradient Boosting": HistGradientBoostingClassifier(max_depth=4, learning_rate=0.08, max_iter=200, random_state=RS)}
clf_fit, rows = {}, []
for n, m in clf_models.items():
    p = Pipeline([("prep", prep()), ("m", m)]).fit(Xtr, ytr_c); clf_fit[n] = p
    if n.startswith("Baseline"): pr, pb = np.zeros(len(yte_c)), np.full(len(yte_c), ytr_c.mean())
    else: pb = p.predict_proba(Xte)[:,1]; pr = (pb >= ytr_c.mean()).astype(int)
    rows.append(dict(model=n, accuracy=accuracy_score(yte_c,pr), precision=precision_score(yte_c,pr,zero_division=0), recall=recall_score(yte_c,pr,zero_division=0),
                     f1=f1_score(yte_c,pr,zero_division=0), roc_auc=roc_auc_score(yte_c,pb) if not n.startswith("Baseline") else 0.5,
                     pr_auc=average_precision_score(yte_c,pb) if not n.startswith("Baseline") else yte_c.mean(), brier=brier_score_loss(yte_c,pb)))
clf_res = pd.DataFrame(rows); print(clf_res.round(4).to_string())

reg_models = {"Baseline (mean)": DummyRegressor(strategy="mean"), "Ridge": Ridge(alpha=1.0),
              "Random Forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=50, n_jobs=-1, random_state=RS),
              "Gradient Boosting": HistGradientBoostingRegressor(max_depth=4, learning_rate=0.08, max_iter=200, random_state=RS)}
reg_fit, rows = {}, []
for n, m in reg_models.items():
    p = Pipeline([("prep", prep()), ("m", m)]).fit(Xtr, ytr_r); reg_fit[n] = p; pr = p.predict(Xte)
    rows.append(dict(model=n, MAE=mean_absolute_error(yte_r,pr), RMSE=np.sqrt(mean_squared_error(yte_r,pr)), R2=r2_score(yte_r,pr)))
reg_res = pd.DataFrame(rows); print(reg_res.round(4).to_string())

best_clf = clf_res[~clf_res.model.str.startswith("Baseline")].sort_values("roc_auc", ascending=False).iloc[0].model
best_reg = reg_res[~reg_res.model.str.startswith("Baseline")].sort_values("RMSE").iloc[0].model
print("Best classifier (ROC-AUC):", best_clf, "| best regressor (RMSE):", best_reg)

# 5-fold cross-validated stability of the best classifier on the training split
from sklearn.model_selection import cross_val_score, StratifiedKFold
cv = cross_val_score(Pipeline([("prep", prep()), ("m", clf_models[best_clf])]), Xtr, ytr_c, cv=StratifiedKFold(5, shuffle=True, random_state=RS), scoring="roc_auc", n_jobs=-1)
print(f"5-fold CV ROC-AUC ({best_clf}): {cv.mean():.4f} +/- {cv.std():.4f}")

# combined evaluation table (new risk models + the three detection baselines)
prev = pd.read_csv(DATA/"model_evaluation_all.csv")
c1 = clf_res.assign(task="Model 4: High-risk disruption (binary)", macro_f1=np.nan)
c2 = reg_res.assign(task="Model 5: Impact score (regression)")
risk_eval = pd.concat([c1, c2], ignore_index=True)[["task","model","MAE","RMSE","R2","accuracy","precision","recall","f1","roc_auc","pr_auc","brier"]]
risk_eval.round(4).to_csv(RES/"model_evaluation_risk.csv", index=False)
pd.concat([prev, risk_eval], ignore_index=True).round(4).to_csv(RES/"model_evaluation_all_with_risk.csv", index=False)
pd.DataFrame([dict(model=best_clf, cv_roc_auc_mean=cv.mean(), cv_roc_auc_std=cv.std())]).to_csv(RES/"cross_validation_best_classifier.csv", index=False)
joblib.dump(clf_fit[best_clf], MOD/"model4_high_risk_classifier.joblib"); joblib.dump(reg_fit[best_reg], MOD/"model5_impact_score_regressor.joblib")

# %%
# --- evaluation figures
fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
cr = clf_res.set_index("model")[["roc_auc","pr_auc","f1"]]; cr.plot(kind="bar", ax=ax[0], rot=20, color=["#34607f","#F08A4B","#4C9F70"]); ax[0].set(title="Model 4 (high-risk): test-set scores", ylabel="score (higher = better)", xlabel=""); ax[0].set_ylim(0,1)
rr = reg_res.set_index("model"); rr[["MAE","RMSE"]].plot(kind="bar", ax=ax[1], rot=20, color=["#34607f","#F08A4B"]); ax[1].set(title="Model 5 (impact score): error (lower = better)", xlabel="")
rr["R2"].plot(kind="bar", ax=ax[2], rot=20, color="#4C9F70"); ax[2].set(title="Model 5: R² on test set", xlabel="", ylabel="R²"); ax[2].axhline(0, color="k", lw=.8)
savefig("06_model_comparison_risk")

pb_best = clf_fit[best_clf].predict_proba(Xte)[:,1]
fig, ax = plt.subplots(1, 2, figsize=(12, 5))
for n, p in clf_fit.items():
    if n.startswith("Baseline"): continue
    pp = p.predict_proba(Xte)[:,1]; fpr, tpr, _ = roc_curve(yte_c, pp); ax[0].plot(fpr, tpr, label=f"{n} (AUC {roc_auc_score(yte_c,pp):.3f})")
    pr_, rc_, _ = precision_recall_curve(yte_c, pp); ax[1].plot(rc_, pr_, label=f"{n} (AP {average_precision_score(yte_c,pp):.3f})")
ax[0].plot([0,1],[0,1],"k--",label="Baseline (0.5)"); ax[0].set(title="ROC curve – high-risk classifier", xlabel="False positive rate", ylabel="True positive rate"); ax[0].legend()
ax[1].axhline(yte_c.mean(), color="k", ls="--", label=f"Baseline ({yte_c.mean():.2f})"); ax[1].set(title="Precision-recall curve", xlabel="Recall", ylabel="Precision"); ax[1].legend()
savefig("07_roc_pr_curves")

fig, ax = plt.subplots(1, 2, figsize=(12, 4.8))
fp, mp = calibration_curve(yte_c, pb_best, n_bins=10, strategy="quantile"); ax[0].plot(mp, fp, "o-", label=best_clf); ax[0].plot([0,1],[0,1],"k--", label="Perfect")
ax[0].set(title="Calibration of predicted risk", xlabel="Mean predicted probability", ylabel="Observed high-risk rate"); ax[0].legend()
dec = pd.DataFrame({"p":pb_best, "y":yte_c.values}); dec["decile"] = pd.qcut(dec.p.rank(method="first"), 10, labels=False)+1
lift = dec.groupby("decile").y.mean()/dec.y.mean()
ax[1].bar(lift.index, lift.values, color="#34607f"); ax[1].axhline(1, color="red", ls="--"); ax[1].set(title="Lift by predicted-risk decile (10 = riskiest)", xlabel="Decile", ylabel="Observed rate / overall rate")
savefig("08_calibration_and_lift")
lift.rename("lift").reset_index().to_csv(RES/"lift_by_decile.csv", index=False)

thr = ytr_c.mean()
cm = confusion_matrix(yte_c, (pb_best >= thr).astype(int))
fig, ax = plt.subplots(figsize=(5, 4.3)); sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=["Pred normal","Pred high-risk"], yticklabels=["Actual normal","Actual high-risk"], ax=ax)
ax.set_title(f"Confusion matrix – {best_clf}"); savefig("09_confusion_matrix_high_risk")
pd.DataFrame(cm, index=["true 0","true 1"], columns=["pred 0","pred 1"]).to_csv(RES/"confusion_matrix_high_risk.csv")

# permutation importance on the ORIGINAL input columns
sub = Xte.sample(5000, random_state=RS)
pi_c = permutation_importance(clf_fit[best_clf], sub, yte_c.loc[sub.index], scoring="roc_auc", n_repeats=8, random_state=RS)
pi_r = permutation_importance(reg_fit[best_reg], sub, yte_r.loc[sub.index], scoring="neg_root_mean_squared_error", n_repeats=8, random_state=RS)
imp = pd.DataFrame({"feature":FEATURES, "high_risk_AUC_drop":pi_c.importances_mean, "impact_RMSE_increase":pi_r.importances_mean}).sort_values("high_risk_AUC_drop", ascending=False)
imp.to_csv(RES/"feature_importance_risk.csv", index=False); print(imp.round(4).to_string())
fig, ax = plt.subplots(1, 2, figsize=(12, 4)); 
sns.barplot(data=imp, y="feature", x="high_risk_AUC_drop", color="#34607f", ax=ax[0]); ax[0].set(title="What drives high-risk prediction?", xlabel="Drop in ROC-AUC when shuffled", ylabel="")
imp2 = imp.sort_values("impact_RMSE_increase", ascending=False); sns.barplot(data=imp2, y="feature", x="impact_RMSE_increase", color="#F08A4B", ax=ax[1]); ax[1].set(title="What drives impact score?", xlabel="Increase in RMSE when shuffled", ylabel="")
savefig("10_feature_importance_risk")

# %% [markdown]
# ### 4.1 Scenario risk scores (all 3,600 combinations of the six features)
# The best classifier scores every possible detection-time scenario; this gives a ready-to-use **risk lookup table** and shows what a backup supplier is worth under the model.

# %%
levels = {c: sorted(rec[c].unique()) for c in FEATURES}
grid = pd.MultiIndex.from_product([levels[c] for c in FEATURES], names=FEATURES).to_frame(index=False)
Xg = grid.copy(); Xg["supplier_tier"] = Xg.supplier_tier.astype(str)
grid["p_high_risk"] = clf_fit[best_clf].predict_proba(Xg)[:,1]; grid["predicted_impact"] = reg_fit[best_reg].predict(Xg)
grid["scenario_tier"] = pd.cut(grid.p_high_risk, [0, grid.p_high_risk.quantile(.5), grid.p_high_risk.quantile(.75), grid.p_high_risk.quantile(.9), 1.0001], labels=["Low","Moderate","High","Critical"], include_lowest=True)
grid = grid.sort_values("p_high_risk", ascending=False).reset_index(drop=True); grid.to_csv(RES/"scenario_risk_scores.csv", index=False)
a = grid[grid.has_backup_supplier==1].set_index([c for c in FEATURES if c!="has_backup_supplier"]).p_high_risk
b = grid[grid.has_backup_supplier==0].set_index([c for c in FEATURES if c!="has_backup_supplier"]).p_high_risk
uplift = (b-a).rename("risk_reduction_with_backup").reset_index()
uplift.groupby("disruption_type_std").risk_reduction_with_backup.mean().rename("mean_reduction").to_csv(RES/"backup_value_by_disruption_type.csv")
print(grid.head(8).round(3).to_string()); print("\nMean model risk reduction with a backup, by type:\n", uplift.groupby("disruption_type_std").risk_reduction_with_backup.mean().round(3).to_string())

fig, ax = plt.subplots(1, 2, figsize=(15, 5.2))
top = grid.head(12).copy(); top["label"] = top.disruption_type_std+" | "+top.industry+" | T"+top.supplier_tier.astype(str)+" | "+top.supplier_region+" | "+top.supplier_size+" | backup="+top.has_backup_supplier.astype(str)
sns.barplot(data=top, y="label", x="p_high_risk", color="#C0392B", ax=ax[0]); ax[0].set(title="12 highest-risk scenarios (model P(high-risk))", xlabel="P(high-risk)", ylabel=""); ax[0].tick_params(axis="y", labelsize=7)
g = rec.groupby(["disruption_type_std","has_backup_supplier"]).high_risk.mean().unstack()
x = np.arange(len(g)); ax[1].bar(x-.2, g[0], .4, label="No backup", color="#C0392B"); ax[1].bar(x+.2, g[1], .4, label="Backup", color="#4C9F70")
ax[1].set_xticks(x); ax[1].set_xticklabels(g.index, rotation=30); ax[1].set(title="Observed high-risk share with / without backup supplier", ylabel="P(high-risk)"); ax[1].legend()
savefig("11_scenario_risk_and_backup_value")

# %% [markdown]
# ## 5. Part D – Network (ripple) risk of companies
# **Graph:** directed edge *supplier -> customer* from `sectivia-relations.xml`. A disruption at a company can propagate **downstream** to its customers.
#
# **Cascade model (Independent Cascade Monte-Carlo, 1,000 runs per seed company).**
# Every edge transmits a disruption with probability `p = BASE_P x evidence_weight`; `BASE_P = 0.30`; edges documented in an SEC primary filing get weight 1.0, other evidence 0.8.
# *Assumption:* the transmission probability is a modelling choice (the data contain no observed propagation), so a sensitivity analysis over BASE_P in {0.15, 0.30, 0.45} is reported.
#
# Per company we compute:
# * **Systemic criticality** – expected number of companies hit if *it* is disrupted.
# * **Exposure** – expected number of upstream disruptions that reach it (average over all other seeds): how vulnerable it is to others.
# * **Sector disruption risk** – average model P(high-risk) of the matching disruption-data industry (mapping below).
# * **Company risk score (0-100)** = 0.45 x criticality-rank + 0.35 x exposure-rank + 0.20 x sector-risk-rank (rank = percentile). Tiers: Low / Moderate / High / Critical by score quartile-and-top-10 %.
#
# *Sector mapping (assumption):* Electronics -> AI & Tech, Automotive -> EV & Mobility, Pharmaceuticals -> Healthcare, Aerospace -> Defense & Space, Consumer Goods -> Industrials. Energy, Finance and Raw Materials have no counterpart in the disruption data and receive the overall average.

# %%
def build_graph(e):
    G = nx.DiGraph()
    nm = {}
    for _, r in e.iterrows():
        nm[r.supplier_id] = r.supplier_name; nm[r.customer_id] = r.customer_name
        prim = 1.0 if ("sec.gov" in r.url.lower()) else 0.8
        G.add_edge(r.supplier_id, r.customer_id, weight=prim, what=r["what"])
    sect = {}
    for _, r in e.iterrows(): sect[r.supplier_id] = r.supplier_sector; sect[r.customer_id] = r.customer_sector
    nx.set_node_attributes(G, nm, "name"); nx.set_node_attributes(G, sect, "sector"); return G
G = build_graph(edges)
SECT_LABEL = {"ai":"AI & Tech","ev":"EV & Mobility","energy":"Energy","finance":"Finance","defense":"Defense & Space","industr":"Industrials","medicin":"Healthcare","raw":"Raw Materials"}
raw_sects = sorted(set(nx.get_node_attributes(G,"sector").values())); print("raw sector codes:", raw_sects)
nodes_ref = pd.read_csv(DATA/"nodes_cleaned_for_matching.csv")[["node_id","sector","sector_en"]].drop_duplicates("sector")
SECT_LABEL = dict(zip(nodes_ref.sector, nodes_ref.sector_en))
for n in G: G.nodes[n]["sector_en"] = SECT_LABEL.get(G.nodes[n]["sector"], G.nodes[n]["sector"])
print(f"graph: {G.number_of_nodes()} companies, {G.number_of_edges()} links, weakly-connected components: {nx.number_weakly_connected_components(G)}, "
      f"largest: {max(len(c) for c in nx.weakly_connected_components(G))}, is DAG: {nx.is_directed_acyclic_graph(G)}")

IND2SECT = {"Electronics":"AI & Tech","Automotive":"EV & Mobility","Pharmaceuticals":"Healthcare","Aerospace":"Defense & Space","Consumer Goods":"Industrials"}
ind_risk = grid.groupby("industry").p_high_risk.mean()
overall = grid.p_high_risk.mean()
sector_risk = {s: overall for s in SECT_LABEL.values()}
for i, s in IND2SECT.items(): sector_risk[s] = ind_risk[i]
sec_tbl = pd.DataFrame({"sector":list(sector_risk), "mean_p_high_risk":list(sector_risk.values()),
                        "source":["mapped from "+[k for k,v in IND2SECT.items() if v==s][0] if s in IND2SECT.values() else "overall average (no mapped industry)" for s in sector_risk]})
sec_tbl.to_csv(RES/"sector_disruption_risk_mapping.csv", index=False); print(sec_tbl.round(4).to_string())

# %%
def cascade(G, seed, base_p, rng, sev_mult=1.0):
    hit = {seed}; frontier = [seed]
    while frontier:
        nxt = []
        for u in frontier:
            for v in G.successors(u):
                if v in hit: continue
                if rng.random() < min(1.0, base_p*sev_mult*G[u][v]["weight"]): hit.add(v); nxt.append(v)
        frontier = nxt
    return hit

def run_all(G, base_p, n_sims=1000, seed=RS):
    rng = np.random.default_rng(seed); nodes = list(G.nodes); size = {}; hits = {n: 0.0 for n in nodes}; dist = {}
    for s in nodes:
        sz = []
        for _ in range(n_sims):
            h = cascade(G, s, base_p, rng); sz.append(len(h)-1)
            for v in h:
                if v != s: hits[v] += 1
        size[s] = np.array(sz)
    exposure = {n: hits[n]/(n_sims*(len(nodes)-1)) * (len(nodes)-1) for n in nodes}   # expected # of other seeds whose cascade reaches n
    return size, exposure

import time; t0 = time.time()
BASE_P = 0.30; NSIM = 1000
size, expo = run_all(G, BASE_P, NSIM); print(f"cascade simulation done in {time.time()-t0:.1f}s")
comp = pd.DataFrame({"node_id":list(G.nodes)})
comp["company"] = comp.node_id.map(nx.get_node_attributes(G,"name")); comp["sector"] = comp.node_id.map(nx.get_node_attributes(G,"sector_en"))
comp["n_suppliers"] = comp.node_id.map(dict(G.in_degree())); comp["n_customers"] = comp.node_id.map(dict(G.out_degree()))
comp["downstream_reach"] = comp.node_id.map({n: len(nx.descendants(G,n)) for n in G}); comp["upstream_reach"] = comp.node_id.map({n: len(nx.ancestors(G,n)) for n in G})
comp["pagerank"] = comp.node_id.map(nx.pagerank(G.reverse(), alpha=.85))    # importance as a supplier (rank flows from customers to suppliers)
comp["betweenness"] = comp.node_id.map(nx.betweenness_centrality(G))
comp["criticality_expected_hits"] = comp.node_id.map({n: size[n].mean() for n in G})
comp["p_cascade_ge5"] = comp.node_id.map({n: (size[n] >= 5).mean() for n in G}); comp["cascade_p95"] = comp.node_id.map({n: np.percentile(size[n],95) for n in G})
comp["exposure_expected_upstream_hits"] = comp.node_id.map(expo)
comp["sector_disruption_risk"] = comp.sector.map(sector_risk)
r = lambda s: s.rank(pct=True)
comp["risk_score"] = 100*(0.45*r(comp.criticality_expected_hits) + 0.35*r(comp.exposure_expected_upstream_hits) + 0.20*r(comp.sector_disruption_risk))
c90, c75, c50 = comp.risk_score.quantile([.9,.75,.5])
comp["risk_tier"] = np.select([comp.risk_score>=c90, comp.risk_score>=c75, comp.risk_score>=c50], ["Critical","High","Moderate"], "Low")
comp = comp.sort_values("risk_score", ascending=False).reset_index(drop=True); comp.insert(0, "rank", comp.index+1)
comp.round(5).to_csv(RES/"company_risk_scores.csv", index=False)
comp.head(25).round(4).to_csv(RES/"top25_risky_companies.csv", index=False)
print(comp.head(12)[["rank","company","sector","n_customers","downstream_reach","criticality_expected_hits","exposure_expected_upstream_hits","risk_score","risk_tier"]].round(2).to_string())
print("\ntier counts:", comp.risk_tier.value_counts().to_dict())

# validation vs. the repository's earlier closed-form baseline (nodes_clean.sim_expected_cascade)
ref = pd.read_csv(DATA/"nodes_cleaned_for_matching.csv").set_index("node_id")
cmp_ = comp.set_index("node_id").join(ref[["sim_expected_cascade","downstream_reach"]].rename(columns={"downstream_reach":"downstream_reach_repo"}))
rho = stats.spearmanr(cmp_.criticality_expected_hits, cmp_.sim_expected_cascade).statistic
print(f"Spearman(criticality, repo sim_expected_cascade) = {rho:.3f}; downstream reach identical to repo: {(cmp_.downstream_reach==cmp_.downstream_reach_repo).mean():.1%}")

# %%
# sensitivity to the transmission probability
sens = []
for bp in (0.15, 0.30, 0.45):
    s_, e_ = run_all(G, bp, 300, seed=RS+1)
    sens.append(pd.DataFrame({"node_id":list(G.nodes), "base_p":bp, "criticality":[s_[n].mean() for n in G.nodes]}))
sens = pd.concat(sens); sp = sens.pivot(index="node_id", columns="base_p", values="criticality")
sens_tbl = pd.DataFrame({"base_p":[0.15,0.30,0.45], "mean_cascade_size":[sp[c].mean() for c in sp], "max_cascade_size":[sp[c].max() for c in sp],
                         "spearman_rank_vs_0.30":[stats.spearmanr(sp[c], sp[0.30]).statistic for c in sp],
                         "top10_overlap_vs_0.30":[len(set(sp[c].nlargest(10).index)&set(sp[0.30].nlargest(10).index)) for c in sp]})
sens_tbl.round(3).to_csv(RES/"sensitivity_transmission_probability.csv", index=False); print(sens_tbl.round(3).to_string())

# %%
# --- network figures
top20 = comp.head(20).iloc[::-1]
fig, ax = plt.subplots(figsize=(9.5, 7))
ax.barh(top20.company, top20.risk_score, color=[PAL[t] for t in top20.risk_tier]); ax.set(title="Top 20 companies by network risk score", xlabel="Risk score (0-100)")
for i,(v,t) in enumerate(zip(top20.risk_score, top20.sector)): ax.text(v+.5, i, t, va="center", fontsize=7, color="#444")
ax.set_xlim(0, 118); savefig("12_top20_company_risk")

fig, ax = plt.subplots(figsize=(8.5, 6.2))
for t, d in comp.groupby("risk_tier"): ax.scatter(d.criticality_expected_hits, d.exposure_expected_upstream_hits, s=25+d.n_customers*12, color=PAL[t], alpha=.7, label=t, edgecolor="k", lw=.3)
for _, rr_ in comp.head(8).iterrows(): ax.annotate(rr_.company, (rr_.criticality_expected_hits, rr_.exposure_expected_upstream_hits), fontsize=8, xytext=(5,5), textcoords="offset points")
ax.set(title="Systemic criticality vs exposure (bubble = # customers)", xlabel="Criticality: expected companies hit if it is disrupted", ylabel="Exposure: expected # of upstream shocks reaching it"); ax.legend(title="Risk tier")
savefig("13_criticality_vs_exposure")

# sector -> sector expected spread
secs = sorted(set(comp.sector)); rng = np.random.default_rng(RS+7); M = pd.DataFrame(0.0, index=secs, columns=secs); cnt = comp.sector.value_counts()
sec_of = nx.get_node_attributes(G, "sector_en")
for s in G.nodes:
    for _ in range(200):
        for v in cascade(G, s, BASE_P, rng):
            if v != s: M.loc[sec_of[s], sec_of[v]] += 1
M = M.div(cnt.reindex(M.index).values*200, axis=0); M.to_csv(RES/"sector_ripple_matrix.csv")
fig, ax = plt.subplots(figsize=(8.5, 6.5)); sns.heatmap(M, annot=True, fmt=".2f", cmap="OrRd", ax=ax, cbar_kws={"label":"avg # companies hit per seed"})
ax.set(title="Sector ripple matrix: avg companies hit in sector (column)\nper disrupted company in sector (row)", xlabel="Affected sector", ylabel="Origin sector"); savefig("14_sector_ripple_matrix")

fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
allsz = np.concatenate([size[n] for n in G.nodes]); ax[0].hist(allsz, bins=np.arange(0, allsz.max()+2)-0.5, color="#34607f", log=True); ax[0].set(title="Cascade size distribution (all seeds x 1,000 runs)", xlabel="Companies hit downstream", ylabel="Simulations (log)")
tr = comp.groupby("sector").agg(mean_risk=("risk_score","mean"), n=("company","size"), n_critical=("risk_tier", lambda s: (s=="Critical").sum())).sort_values("mean_risk")
ax[1].barh(tr.index, tr.mean_risk, color="#34607f"); [ax[1].text(v+.3, i, f"{n} cos., {c} critical", va="center", fontsize=8) for i,(v,n,c) in enumerate(zip(tr.mean_risk,tr.n,tr.n_critical))]
ax[1].set(title="Mean company risk score by sector", xlabel="Mean risk score"); ax[1].set_xlim(0, tr.mean_risk.max()*1.45)
savefig("15_cascade_sizes_and_sector_risk"); tr.reset_index().to_csv(RES/"sector_risk_summary.csv", index=False)

# network map (largest weak component)
big = max(nx.weakly_connected_components(G), key=len); H = G.subgraph(big)
pos = nx.spring_layout(H.to_undirected(), seed=RS, k=0.22, iterations=120)
fig, ax = plt.subplots(figsize=(13, 10)); nx.draw_networkx_edges(H, pos, alpha=.18, arrows=False, width=.5, ax=ax)
cm_ = comp.set_index("node_id")
nx.draw_networkx_nodes(H, pos, node_color=[PAL[cm_.loc[n,"risk_tier"]] for n in H], node_size=[18+cm_.loc[n,"criticality_expected_hits"]*28 for n in H], edgecolors="k", linewidths=.2, ax=ax)
nx.draw_networkx_labels(H, pos, {n: cm_.loc[n,"company"] for n in comp.head(15).node_id if n in H}, font_size=8, ax=ax)
ax.legend(handles=[plt.Line2D([],[],marker="o",ls="",color=PAL[t],label=t) for t in PAL], title="Company risk tier", loc="lower left"); ax.set_title(f"Supply-network risk map – largest component ({len(H)} companies); node size = criticality"); ax.axis("off")
savefig("16_network_risk_map")

# resilience: targeted removal vs random removal
und = G.to_undirected(); order_t = list(comp.node_id); rng = np.random.default_rng(RS)
def lcc(Gu, removed): 
    g = Gu.copy(); g.remove_nodes_from(removed); return max((len(c) for c in nx.connected_components(g)), default=0)
ks = list(range(0, 61, 3)); targ = [lcc(und, order_t[:k]) for k in ks]
rand = np.mean([[lcc(und, list(rng.permutation(list(G.nodes))[:k])) for k in ks] for _ in range(15)], axis=0)
btw = [lcc(und, list(comp.sort_values("betweenness", ascending=False).node_id[:k])) for k in ks]
res_df = pd.DataFrame({"removed_companies":ks, "largest_component_targeted_by_risk":targ, "largest_component_targeted_by_betweenness":btw, "largest_component_random_mean":rand}); res_df.to_csv(RES/"resilience_removal_curve.csv", index=False)
fig, ax = plt.subplots(figsize=(8.5, 5)); ax.plot(ks, targ, "o-", color="#C0392B", label="Remove highest risk-score first"); ax.plot(ks, btw, "s--", color="#F08A4B", label="Remove highest betweenness first"); ax.plot(ks, rand, "^-", color="#4C9F70", label="Remove random companies (mean of 15)")
ax.set(title="Network resilience: size of largest connected component", xlabel="Companies removed", ylabel="Companies in largest component"); ax.legend(); savefig("17_resilience_removal_curve")
spof = [n for n in nx.articulation_points(und)]; print("articulation points (single points of failure):", len(spof))
pd.DataFrame({"node_id":spof, "company":[G.nodes[n]["name"] for n in spof], "sector":[G.nodes[n]["sector_en"] for n in spof]}).to_csv(RES/"single_points_of_failure.csv", index=False)

# %% [markdown]
# ## 6. Part E – Scenario simulator and link to the NLP detection output
# `simulate_disruption(company, disruption_type, ...)` answers: *"If company X is hit by disruption type T, who is affected, how likely, and how bad?"*
# * Transmission probability is scaled by the **relative severity** of the disruption type observed in the data (`mean severity of type / overall mean`).
# * Output: probability each downstream company is affected, expected cascade size, and a scenario impact estimate using the model-based `predicted_impact` for the downstream sector.
#
# `risk_from_nlp_links(links_df)` takes the detection notebook's `nlp_disruption_graph_links.csv` (columns `report_id, disruption_type, node_id, ...`) and scores every report automatically.
# The supplied links file is empty (no real reports were processed – `nlp_reports_processed = 0` in `run_config.json`), so the function is demonstrated on **simulation scenarios** only; no reports are invented.

# %%
sev_mult = (rec.groupby("disruption_type_std").disruption_severity.mean()/rec.disruption_severity.mean()).to_dict()
name2id = {v:k for k,v in nx.get_node_attributes(G,"name").items()}
sect_impact = {s: grid[grid.industry==i].predicted_impact.mean() for i, s in IND2SECT.items()}; [sect_impact.setdefault(s, grid.predicted_impact.mean()) for s in SECT_LABEL.values()]

def simulate_disruption(company, disruption_type="Natural Disaster", n_sims=2000, base_p=BASE_P, seed=RS):
    nid = company if company in G else name2id[company]; rng = np.random.default_rng(seed); m = sev_mult[disruption_type]
    counts = {}; sizes = []
    for _ in range(n_sims):
        h = cascade(G, nid, base_p, rng, m); sizes.append(len(h)-1)
        for v in h:
            if v != nid: counts[v] = counts.get(v, 0)+1
    out = pd.DataFrame([dict(node_id=v, company=G.nodes[v]["name"], sector=G.nodes[v]["sector_en"], p_affected=c/n_sims) for v, c in counts.items()])
    if len(out): out["expected_sector_impact"] = out.sector.map(sect_impact)*out.p_affected; out = out.sort_values("p_affected", ascending=False).reset_index(drop=True)
    summ = dict(origin=G.nodes[nid]["name"], disruption_type=disruption_type, severity_multiplier=round(m,3), expected_companies_hit=float(np.mean(sizes)),
                p_hit_5_or_more=float(np.mean(np.array(sizes)>=5)), p95_companies_hit=float(np.percentile(sizes,95)),
                sectors_reached=int(out.sector.nunique()) if len(out) else 0, scenario_impact_index=float(out.expected_sector_impact.sum()) if len(out) else 0.0)
    return summ, out

def risk_from_nlp_links(links_df, n_sims=1000):
    cols = ["report_id","disruption_type","node_id","origin","expected_companies_hit","p_hit_5_or_more","scenario_impact_index"]
    rows = []
    for _, l in links_df.iterrows():
        if l.node_id not in G or l.disruption_type not in sev_mult: continue
        s, _ = simulate_disruption(l.node_id, l.disruption_type, n_sims); rows.append(dict(report_id=l.report_id, node_id=l.node_id, origin=s["origin"], disruption_type=s["disruption_type"],
              expected_companies_hit=s["expected_companies_hit"], p_hit_5_or_more=s["p_hit_5_or_more"], scenario_impact_index=s["scenario_impact_index"]))
    return pd.DataFrame(rows, columns=cols)

nlp_links = pd.read_csv(DATA/"nlp_disruption_graph_links.csv"); nlp_scored = risk_from_nlp_links(nlp_links)
nlp_scored.to_csv(RES/"nlp_report_risk_scores.csv", index=False); print("NLP-linked reports scored:", len(nlp_scored), "(links file rows:", len(nlp_links), ")")

demo = []; top3 = list(comp.company.head(3)); 
for co in top3:
    for dt in ["Natural Disaster","Cyber Attack","Port Congestion"]:
        s, o = simulate_disruption(co, dt, 1000); demo.append(s)
        if dt == "Natural Disaster": o.head(25).round(4).to_csv(RES/f"scenario_affected_companies_{re.sub(r'[^A-Za-z0-9]+','_',co)}.csv", index=False)
demo = pd.DataFrame(demo); demo.round(3).to_csv(RES/"scenario_simulation_examples.csv", index=False); print(demo.round(3).to_string())
fig, ax = plt.subplots(figsize=(10, 4.8)); pv = demo.pivot(index="origin", columns="disruption_type", values="expected_companies_hit").loc[top3]
pv.plot(kind="bar", ax=ax, rot=15, color=["#C0392B","#F08A4B","#34607f"]); ax.set(title="Scenario simulation: expected companies hit by origin company and disruption type", xlabel="", ylabel="Expected companies hit"); ax.legend(title="Disruption type")
savefig("18_scenario_simulation_examples")
joblib.dump(dict(graph=G, sev_mult=sev_mult, base_p=BASE_P), MOD/"network_risk_model.joblib")

# %% [markdown]
# ## 7. Final summary and limitations

# %%
bc = clf_res.set_index("model").loc[best_clf]; br = reg_res.set_index("model").loc[best_reg]
mb = mit.set_index("metric")
summary = dict(
  n_disruptions=int(len(rec)), n_train=int(len(idx_tr)), n_test=int(len(idx_te)), impact_weights=W, tier_thresholds=dict(P50=float(q50), P75=float(q75), P90=float(q90)),
  riskiest_disruption_type=reg_type.iloc[0].disruption_type_std, riskiest_industry=reg_ind.iloc[0].industry, riskiest_region=reg_reg.iloc[0].supplier_region,
  best_classifier=best_clf, best_classifier_roc_auc=float(bc.roc_auc), best_classifier_pr_auc=float(bc.pr_auc), high_risk_base_rate=float(yte_c.mean()),
  best_regressor=best_reg, best_regressor_r2=float(br.R2), best_regressor_mae=float(br.MAE), cv_roc_auc=[float(cv.mean()), float(cv.std())],
  backup_recovery_days_pct_change=float(mb.loc["Full recovery (days)","pct_change"]), backup_high_risk_pct_change=float(mb.loc["P(high-risk)","pct_change"]),
  network=dict(companies=int(G.number_of_nodes()), links=int(G.number_of_edges()), base_p=BASE_P, sims_per_seed=NSIM, top_company=comp.company.iloc[0], top_company_expected_hits=float(comp.criticality_expected_hits.iloc[0]),
               n_critical=int((comp.risk_tier=="Critical").sum()), spearman_vs_repo_baseline=float(rho), articulation_points=len(spof)),
  nlp_reports_scored=int(len(nlp_scored)))
json.dump(summary, open(RES/"risk_analysis_summary.json","w"), indent=2, default=str)
json.dump(dict(random_state=RS, features=FEATURES, test_size=TEST_SIZE, impact_weights=W, base_p=BASE_P, sims_per_seed=NSIM, ind2sect=IND2SECT, risk_score_weights=dict(criticality=.45, exposure=.35, sector=.20)), open(RES/"risk_run_config.json","w"), indent=2)
print(json.dumps(summary, indent=2, default=str))
