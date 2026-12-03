# FinSage AI — Existing & Target ML Models Audit

## 1. Inventory of Existing ML Artifacts & Pipelines

### A. `backend/ML_Models/overspending_risk_model.pkl` (PRESERVED & REUSED)
- **Training Notebook:** `backend/ML_Models/MyWealthAI.ipynb`
- **Training Dataset:** `backend/ML_Models/expenses_income_summary.csv` (1,155 raw transactions; 1,111 after dropping 44 `TRANSFER` rows; date span `2023-04-22` to `2024-08-11`; currency `INR`).
- **Aggregation:** Grouped into 17 monthly observations (`monthly_df`).
- **Algorithm:** `sklearn.ensemble.RandomForestClassifier(n_estimators=300, class_weight='balanced', random_state=42)`
- **Input Features (`backend/ML_Models/model_features.pkl`):**
  1. `total_income` (float)
  2. `total_expense` (float)
  3. `expense_ratio` (`total_expense / max(total_income, 1)`)
  4. `savings_rate` (`(total_income - total_expense) / max(total_income, 1)`)
  5. `food_pct` (fraction of expenses in Food categories)
  6. `shopping_pct` (fraction of expenses in Shopping categories)
- **Output Classes:** `0` (Low Risk / Spending Under Control), `1` (Moderate Overspending Risk), `2` (High Overspending Risk)
- **Recorded Notebook Evaluation (on 6 held-out monthly samples, 70/30 stratified split):**
  - Accuracy: `0.8333` (5/6)
  - Balanced Accuracy: `0.8333`
  - Macro F1: `0.8222`
  - Feature Importances: `savings_rate` (0.278), `expense_ratio` (0.261), `total_income` (0.206), `total_expense` (0.188), `food_pct` (0.067), `shopping_pct` (0.000 — dataset had no Shopping category rows).
- **Known Inference Issues Fixed in FinSage AI:**
  1. `scikit-learn` version mismatch warning (`1.6.1` -> `1.9.1`). We verify inference compatibility on startup and document/re-export cleanly if needed while preserving the trained estimator logic.
  2. Previous `ml_service.py` took `predict_proba(X)[0][1]` (probability of class 1 only) instead of computing the predicted class `0/1/2` and expected risk score `(0*p0 + 0.5*p1 + 1.0*p2)`.
  3. Previous `ml_service.py` filtered by `created_at` instead of `date`.

### B. Legacy Synthetic Models in `backend/models/` (Deleted in Working Tree)
- **Script:** `backend/ml_model_trainer.py` + `backend/train_models.py`
- **Artifacts (deleted before transformation):** `spending_predictor.pkl`, `anomaly_detector.pkl`, `category_predictor.pkl`, `trend_analyzer.pkl` + `*_scaler.pkl` + `model_metadata.json`
- **Why Not Reused Directly:**
  - Generated purely from 100–300 uniform random synthetic rows (`np.random.randint`), never evaluated, and `category_predictor` didn't even take transaction text (`description`) as input.
  - Replaced in FinSage AI with properly engineered models trained on real transaction text (`expenses_income_summary.csv` + curated benchmark transaction patterns) and validated with real train/val/test splits.

### C. Heuristic Methods in `backend/app/ml_service.py`
- `get_spending_trends`: Mathematical daily average & half-period comparison (kept as factual statistical summary).
- `get_spending_by_category`: Mathematical category sum & percentage (kept as factual aggregation).
- `predict_monthly_spending`: Previously trained an ad-hoc `RandomForestRegressor(n_estimators=10)` per API request on `[0..N-1]` without persistence or validation. Replaced by a proper time-aware trained forecasting pipeline.
- `detect_anomalies`: Previously used a simple 3-sigma z-score only. Upgraded to a trained `IsolationForest` + statistical/behavioral/duplicate detector.

---

## 2. FinSage AI ML Model Suite (Reused + Newly Trained)

| Model Key | Purpose | Algorithm | Training Data Source | Primary Evaluation Metrics |
|---|---|---|---|---|
| `overspending_risk` | Monthly overspending risk (`low`/`medium`/`high`) | `RandomForestClassifier` (existing `.pkl` reused & validated) | `expenses_income_summary.csv` (17 monthly aggregates) | Accuracy, Balanced Accuracy, Macro F1 |
| `expense_categorizer` | NLP expense category classification + confidence | TF-IDF (`char_wb` + `word` n-grams) + calibrated `LinearSVC` / `LogisticRegression` | `expenses_income_summary.csv` mapped to 8 standard FinSage categories + user correction feedback dataset | Accuracy, Precision, Recall, Macro F1, Confusion Matrix |
| `anomaly_detector` | Multivariate unusual transaction detection | `IsolationForest` + category z-score + duplicate/frequency rules | `expenses_income_summary.csv` expense distributions + synthetic injected outliers (labeled evaluation set only) | Precision, Recall, F1 on labeled validation anomalies |
| `spending_forecaster` | Weekly & monthly expense forecasting + uncertainty | `GradientBoostingRegressor` / `Ridge` time-series lag & calendar features | Time-ordered rolling windows from `expenses_income_summary.csv` (strict temporal split, zero leakage) | MAE, RMSE, MAPE |
| `financial_health` | AI Financial Health Score (0–100) + factor attribution | `GradientBoostingRegressor` / `RandomForestRegressor` with permutation/SHAP-style feature contributions | Monthly financial behavior profiles derived from `expenses_income_summary.csv` + realistic multi-profile financial benchmarks | MAE, RMSE, R² (reported honestly with data sufficiency checks) |

### Data Sufficiency & Transparency Policy
- All ML outputs carry `model_version`, `model_used`, `data_sufficiency` status (`sufficient` / `limited` / `insufficient`), and clear distinction from deterministic arithmetic.
- When a user has fewer transactions than the minimum threshold (e.g., < 5 expenses for personal anomaly baseline or < 2 months for personal trend comparison), the API explicitly returns an honest `insufficient_data` or `limited_data` notice rather than fabricating confidence.
