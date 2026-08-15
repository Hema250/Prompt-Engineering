# Smart Canteen Demand Prediction

A Flask, SQLite, Bootstrap, Chart.js, and scikit-learn academic project. It predicts canteen demand from historical sales, exposes inventory recommendations, waste analysis, model evaluation, and CSV reports.

## Features

- Session-based Admin/Staff login, with Werkzeug password hashing.
- Database-driven food, sales, inventory, reports, and dashboard.
- REST API aliases are available at `/login`, `/food-items`, `/sales`, `/inventory`, `/predict`, `/train-model`, `/analytics`, `/waste`, and `/reports`; the frontend uses `fetch()` for all data operations.
- Validated CSV import: required columns are `date, food_item, quantity_sold, price`.
- Chronological model evaluation across Linear Regression, Random Forest, and Gradient Boosting; the lowest MAE model is saved to `saved_models/demand_model.joblib`.
- Feature pipeline: calendar variables, lag 1/7, rolling 3/7 means, holiday/exam/event, weather, temperature, category, and price.
- Safety-buffer preparation recommendation, inventory status, wastage calculations, and CSV download.

## Demo accounts and data

On its first start the app inserts 8 food items and 150 days of **synthetic development data**. This is explicitly not real canteen data.

- Admin: `admin@canteen.local` / `admin123`
- Staff: `staff@canteen.local` / `staff123`

## Run on Windows

```powershell
cd smart-canteen
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = 'your-development-secret'
python app.py
```

Open `http://127.0.0.1:5000`. Click **Train Model** once before using predictions.

## First-time flow

1. Log in with the demo admin account.
2. Add a sale from **Sales data** or upload a CSV.
3. Select **Train Model** on the dashboard.
4. Use **Predict demand** to calculate predicted demand, safety-buffer preparation, and additional inventory required.
5. Review **Analytics**, **Waste Analysis**, and download the database-generated report from **Reports**.

The seeded records are only a first-run demonstration dataset. After that, all displayed figures and predictions are read from SQLite and the saved model; no frontend data arrays are used as a source of truth.

## Tests

```powershell
pytest
```

## Notes and limitations

The default SQLite database is local (`instance/smart_canteen.db`). Future predictions use only history before the selected date. New food items with fewer than seven observations use an explicitly returned historical-average fallback. For production, set a strong `SECRET_KEY`, use HTTPS, and replace synthetic data with audited POS exports.

## Troubleshooting

- `ModuleNotFoundError`: activate the virtual environment and rerun `pip install -r requirements.txt`.
- Port in use: run `flask --app app run --port 5001`.
- Model missing: click **Train Model** after logging in as admin.
- CSV rejected: confirm headers, valid dates, and non-negative `quantity_sold`.
