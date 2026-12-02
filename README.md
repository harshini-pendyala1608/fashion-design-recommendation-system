# StyleSense: Fashion Design & Recommendation System

A fashion discovery web app that learns a shopper's taste and explains every recommendation. It uses three machine learning techniques as working parts of the product:

- **K-Means clustering** groups the catalogue into "style edits" and powers "similar pieces".
- **Classification** predicts a product's style from its attributes, so admins can add products faster.
- **Apriori association rules** find items that are chosen together and power "complete the look".

**Python (FastAPI, scikit-learn, mlxtend) · MySQL · JavaScript, HTML, CSS**

![Personalised recommendations with explanations](docs/screenshots/02-for-you.png)

---

## Contents

1. [Problem statement and objectives](#problem-statement-and-objectives)
2. [Key features](#key-features)
3. [Technology stack](#technology-stack)
4. [System architecture](#system-architecture)
5. [Machine learning methodology](#machine-learning-methodology)
6. [Recommendation engine](#recommendation-engine)
7. [Screenshots](#screenshots)
8. [Database schema](#database-schema)
9. [Getting started](#getting-started)
10. [Demo accounts](#demo-accounts)
11. [Retraining the models](#retraining-the-models)
12. [Running the tests](#running-the-tests)
13. [API reference](#api-reference)
14. [Deployment](#deployment)
15. [Project background](#project-background)
16. [Future enhancements](#future-enhancements)

---

## Problem statement and objectives

Online fashion catalogues are large, and keyword search and filters only help when the shopper already knows what they want. Generic "you may also like" widgets rarely say why something was suggested, so shoppers ignore them.

**Objectives**

- Help shoppers discover products that fit their **style**, not just their search terms.
- Combine what shoppers **say** (saved preferences) with what they **do** (wishlist, browsing).
- Suggest **complementary** pieces (a blazer's matching trousers), not only look-alikes.
- **Explain** every recommendation in plain language.
- Keep machine learning **separate** from the web app, reproducible, and retrainable from the admin dashboard.
- Measure engagement with recommendations from **real interactions**.

## Key features

| Area | What it does |
|---|---|
| **Discovery** | Home page with personalised picks (or trending items for guests) and K-Means "style edits". Shop page with search, sorting, pagination and filters for category, style, colour swatches, occasion, season and price. Facet counts update with the other active filters. |
| **Product page** | Attributes, wishlist button, **Complete the look** (Apriori) and **Similar pieces** (K-Means plus attribute similarity), each with reasons. |
| **Profiles** | Registration and login, saved style, colour, occasion and budget preferences, wishlist, and browsing history (deduplicated, clearable). |
| **For you** | Up to 24 personalised recommendations, each with up to two reasons such as *"Pairs well with 'Festive Emerald Silk Palazzo' in your wishlist (chosen together 6.4x more often than chance)"*. |
| **Admin: catalogue** | Add, edit, remove and restore products. Leave the style empty and the **classifier predicts it**, or click "Suggest style with ML" to see class probabilities first. |
| **Admin: ML models** | Test accuracy, macro F1, confusion matrix, per-class metrics, silhouette score for each k, cluster profiles, top association rules, and a **Retrain** button. |
| **Admin: engagement** | Views and wishlist saves by source (browse, search, for you, similar, complete the look), plus the share of views and saves that came from recommendations, computed from logged interactions. |

## Technology stack

| Layer | Technology |
|---|---|
| Front end | HTML5, CSS3 (custom responsive design system), vanilla JavaScript |
| API | Python 3.11+, FastAPI, Pydantic validation, Starlette signed-cookie sessions |
| Database | MySQL 8 (also tested on MariaDB 10.11), SQLAlchemy 2.0, PyMySQL |
| Machine learning | scikit-learn (K-Means, Logistic Regression, Random Forest, pipelines), mlxtend (Apriori), pandas, NumPy, joblib |
| Security | scrypt password hashing, HttpOnly SameSite session cookies, Content Security Policy, server-side validation, parameterised SQL |
| Testing and CI | pytest, FastAPI TestClient, GitHub Actions with a MySQL 8 service |

## System architecture

```mermaid
flowchart LR
  subgraph Browser["Browser (HTML, CSS, vanilla JS)"]
    UI["Home · Shop · Product · For you<br/>Account · Admin"]
  end
  subgraph API["FastAPI application (Python)"]
    R["Routers<br/>auth · catalogue · me · admin"]
    REC["Recommendation engine<br/>content + cluster + preferences + rules"]
    SVC["Catalogue service<br/>filters, facets, search"]
  end
  subgraph MLP["ML pipeline (ml/)"]
    T["train.py"]
    K["K-Means clustering"]
    C["Style classifier<br/>LogReg vs Random Forest"]
    A["Apriori rules"]
    B[("model_bundle.joblib<br/>metrics.json")]
  end
  DB[("MySQL<br/>products, users, preferences,<br/>wishlist, interactions, baskets")]
  UI -- "JSON + session cookie" --> R
  R --> SVC --> DB
  R --> REC
  REC -- "loads" --> B
  REC --> DB
  T --> K & C & A --> B
  T -- "reads products + baskets,<br/>writes cluster ids" --> DB
  R -- "admin: retrain / predict style" --> T
```

Static image: [docs/architecture.png](docs/architecture.png)

The ML pipeline lives in `ml/` and has no web code. It reads from MySQL, writes a versioned model bundle, and the API only loads that bundle. The front end is static files served by FastAPI, so there is no build step.

```
fashion-design-recommendation-system/
├── app/
│   ├── main.py              # FastAPI app, middleware, error handling, page routes
│   ├── config.py, db.py     # settings from .env, SQLAlchemy engine/session
│   ├── models.py            # ORM models (source of db/schema.sql)
│   ├── schemas.py           # request validation
│   ├── security.py          # scrypt hashing, auth dependencies
│   ├── images.py            # SVG product illustrations
│   ├── routers/             # auth, catalogue, me (wishlist/history/prefs), admin
│   └── services/            # catalogue search, recommendation engine
├── ml/
│   ├── features.py          # shared feature encoding
│   ├── clustering.py        # K-Means with silhouette-based k selection
│   ├── classification.py    # model selection, held-out evaluation
│   ├── association.py       # Apriori + association rules
│   ├── train.py             # end-to-end training pipeline
│   └── artifacts.py         # cached model loading
├── data/                    # synthetic sample dataset + generator
├── db/schema.sql            # MySQL DDL
├── scripts/                 # setup_db.py, export_schema.py
├── frontend/                # HTML pages and static CSS/JS
└── tests/                   # pytest suites
```

## Machine learning methodology

All three models are trained by `python -m ml.train` on the products and baskets in MySQL. The numbers below are from the included sample dataset (540 products, 3,995 baskets with 2 or more distinct items). **The dataset is synthetic** (see [data/README.md](data/README.md)), so these numbers show the pipeline works. They are not claims about real shoppers.

### Features

Every model uses the same encoding (`ml/features.py`): one-hot encoded `category`, `colour`, `occasion`, `season` and `material`, plus `log(price)` standardised. Using one shared encoder means training and serving always see identical features.

### 1. Clustering: K-Means

- **Goal:** group products into style edits **without using the style label**.
- **Method:** K-Means for k = 6 to 12 (10 initialisations each). k is chosen by the highest **silhouette score**.
- **Result:** k = **7**, silhouette **0.078**. Clusters are named after their most over-represented attributes (by lift against the whole catalogue), for example *Festive · Silk* or *Office · Linen*.
- **Sanity check:** the adjusted Rand index between clusters and the hidden style label is **0.27**. Clusters line up with style but are not copies of it, which is what a discovery feature needs.
- **Honest caveat:** silhouette scores on one-hot categorical data are naturally low because points share many zero columns. The cluster profiles on the admin "ML models" tab are the better guide to quality.

### 2. Classification: style prediction

- **Goal:** predict `style` (Formal, Casual, Ethnic, Party, Sporty, Bohemian) from the other attributes.
- **Method:**
  1. Stratified 75/25 train/test split. The test set is not touched until the final evaluation.
  2. Logistic Regression and Random Forest are compared with **5-fold stratified cross-validation** on the training set, using macro F1.
  3. The winner is evaluated **once** on the test set.
  4. It is then refit on all products for serving.
- **Result:**

| Model | 5-fold CV macro F1 (train) |
|---|---|
| **Logistic Regression** (chosen) | **0.865** |
| Random Forest | 0.814 |

| Held-out test set (135 products) | Value |
|---|---|
| Accuracy | **86.7%** |
| Macro F1 | **0.869** |
| Majority-class baseline accuracy | 16.3% |

The confusion matrix and per-class precision and recall are on the admin dashboard. Most errors are Casual vs Sporty and Formal vs Bohemian, which share categories like T-shirts and linen.

### 3. Association rules: Apriori

- **Goal:** find which kinds of items are chosen together, to suggest complementary pieces.
- **Items:** each product becomes a token of `style + category` (for example *Formal Blazer*), so rules generalise beyond individual products.
- **Data:** synthetic outfit baskets plus, at each retrain, **every customer's wishlist as one basket**, so real behaviour feeds back into the rules.
- **Method:** Apriori with minimum support 0.01, then rules with confidence ≥ 0.25 and **lift > 1**, keeping single-item consequents.
- **Result:** **252 rules**, for example *Party Skirt → Party Blazer* (confidence 46%, lift 7.2) and *Ethnic Palazzo → Ethnic Juttis* (confidence 54%, lift 6.6).

## Recommendation engine

`app/services/recommender.py` scores every active product for a logged-in shopper:

| Signal | Weight | Source |
|---|---|---|
| Content similarity | 0.40 | Cosine similarity between the product vector and the shopper's taste vector (wishlist items weighted 3, recent views weighted 1 with recency decay) |
| Stated preferences | 0.25 | Share of saved styles, colours, occasions and budget the product matches (over-budget items are penalised) |
| Association boost | 0.20 | Lift of the strongest Apriori rule linking a wishlist item to this product's token |
| Cluster affinity | 0.15 | Share of the shopper's activity in the product's K-Means cluster |

Then:

- Wishlisted items are excluded and already-viewed items are down-weighted.
- At most 3 items per category are shown, for variety.
- Each item gets plain-language **reasons** built from whichever signals fired.
- **Cold start:** guests and new shoppers without preferences or activity get popular items, with a prompt to set preferences.

## Screenshots

| | |
|---|---|
| **Home (guest)** ![](docs/screenshots/01-home-guest.png) | **For you** ![](docs/screenshots/02-for-you.png) |
| **Shop with filters** ![](docs/screenshots/03-shop-filters.png) | **Product, complete the look, similar** ![](docs/screenshots/04-product.png) |
| **Style preferences** ![](docs/screenshots/05-preferences.png) | **Wishlist** ![](docs/screenshots/06-wishlist.png) |
| **Admin catalogue** ![](docs/screenshots/07-admin-catalogue.png) | **ML style suggestion** ![](docs/screenshots/08-admin-predict-style.png) |
| **ML model dashboard** ![](docs/screenshots/09-admin-models.png) | **Engagement** ![](docs/screenshots/10-admin-engagement.png) |
| **Mobile** ![](docs/screenshots/11-mobile-product.png) | |

## Database schema

```mermaid
erDiagram
  users ||--o| user_preferences : "has"
  users ||--o{ wishlist_items : "saves"
  users ||--o{ interactions : "creates"
  products ||--o{ wishlist_items : "saved in"
  products ||--o{ interactions : "viewed in"
  baskets ||--o{ basket_items : "contains"
  products ||--o{ basket_items : "appears in"
  users {
    int id PK
    varchar email UK
    varchar password_hash
    enum role
  }
  user_preferences {
    int user_id PK
    json styles
    json colours
    json occasions
    int budget_max
  }
  products {
    int id PK
    varchar name
    varchar category
    varchar colour
    varchar style
    varchar occasion
    decimal price
    int cluster_id
    bool is_active
  }
  wishlist_items {
    int user_id PK
    int product_id PK
  }
  interactions {
    int id PK
    int user_id FK
    int product_id FK
    enum kind
    varchar source
  }
  baskets {
    int id PK
    enum source
  }
  basket_items {
    int basket_id PK
    int product_id PK
  }
```

Static image: [docs/er-diagram.png](docs/er-diagram.png). Full DDL: [db/schema.sql](db/schema.sql) (regenerate with `python -m scripts.export_schema`).

- `interactions.source` records where a view or save came from, which is what the engagement analytics use.
- Products are soft-deleted (`is_active = FALSE`), so history and training data stay consistent.
- `cluster_id` is written by the training pipeline.

## Getting started

### Prerequisites

- **Python 3.11+**
- **MySQL 8.0+** (or MariaDB 10.6+)
- Git

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/<your-username>/fashion-design-recommendation-system.git
cd fashion-design-recommendation-system
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

### 2. Create a MySQL user

```sql
CREATE USER 'stylesense_app'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
GRANT ALL PRIVILEGES ON stylesense.* TO 'stylesense_app'@'localhost';
GRANT ALL PRIVILEGES ON stylesense_test.* TO 'stylesense_app'@'localhost';
FLUSH PRIVILEGES;
```

### 3. Configure

```bash
cp .env.example .env
```

| Variable | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | MySQL connection |
| `SECRET_KEY` | Signs session cookies. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ARTIFACTS_DIR` | Optional location for trained models (default `ml/artifacts`) |
| `SEED_ADMIN_PASSWORD`, `SEED_CUSTOMER_PASSWORD` | Demo account passwords |

### 4. Create tables, load sample data and train the models

```bash
python -m scripts.setup_db
```

This creates the database, loads 540 synthetic products and 4,000 synthetic outfit baskets, creates the demo accounts, and runs the training pipeline (about 5 to 10 seconds). Re-running it **drops and recreates all tables**.

### 5. Run

```bash
uvicorn app.main:app --reload
```

Open **http://localhost:8000**. Interactive API docs: **http://localhost:8000/api/docs**.

## Demo accounts

| Role | Email | Password | What to try |
|---|---|---|---|
| Shopper with history | `demo@stylesense.dev` | `Shopper@123` | **For you** shows personalised picks with reasons. Save a formal blazer and watch pairings change. |
| New shopper | `new@stylesense.dev` | `Shopper@123` | Cold start: popular items until preferences are saved |
| Admin | `admin@stylesense.dev` | `Admin@12345` | Add a product without a style, inspect **ML models**, click **Retrain** |

Passwords come from `SEED_*` in `.env`. You can also register a new account from the site.

## Retraining the models

```bash
python -m ml.train
```

Or click **Retrain models** on the admin "ML models" tab. Each run:

1. Reads active products, synthetic baskets, and every customer's wishlist (as one basket).
2. Refits all three models and selects k and the classifier again.
3. Saves `ml/artifacts/model_bundle.joblib` and `ml/artifacts/metrics.json` with a new version id.
4. Updates `products.cluster_id` and hot-reloads the models in the running API.

To train on your own catalogue, load your products into the `products` table (same columns as `data/products.csv`), optionally add baskets to `baskets` and `basket_items`, and retrain. To regenerate the synthetic sample: `python -m data.generate_dataset`.

## Running the tests

```bash
pytest -q
```

The tests use a separate `stylesense_test` database and a temporary artefacts folder. They load the sample data and train the models once per run.

**29 tests across 6 files:**

| File | Covers |
|---|---|
| `test_auth.py` | Registration, scrypt hashing, duplicates, weak passwords, identical login errors, logout, role checks |
| `test_catalogue.py` | Combined filters, facet counts match totals, search, sorting, pagination, invalid input, valid SVG images, collections |
| `test_me.py` | Wishlist idempotency, history ordering and deduplication, preference validation |
| `test_ml.py` | K-Means picks the best silhouette k, classifier beats baseline on held-out data, probabilities sum to 1, Apriori rules have lift > 1 and valid confidence, pipeline writes cluster ids |
| `test_recommendations.py` | Cold start, preference-driven ranking, diversity cap, wishlist exclusion, association reasons, similar items, complete the look (one item per category group) |
| `test_admin.py` | Style auto-prediction on create, validation, update, soft delete and restore, predict-style endpoint, retraining, engagement analytics |

## API reference

Full interactive docs at `/api/docs`. Main endpoints:

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | public | Accounts and sessions |
| GET | `/api/auth/me` | logged in | Current user |
| GET | `/api/meta` | public | Attribute options and cluster names |
| GET | `/api/products` | public | Search, filter (multi-value), sort, paginate, facets |
| GET | `/api/products/{id}` | public | Product detail |
| GET | `/api/products/{id}/image.svg` | public | Generated product illustration |
| GET | `/api/products/{id}/similar` | public | Similar products with reasons |
| GET | `/api/products/{id}/complete-the-look` | public | Apriori-based complementary products |
| GET | `/api/recommendations` | public / personalised when logged in | Recommendations with reasons |
| GET | `/api/collections` | public | K-Means style edits |
| GET, PUT | `/api/me/preferences` | customer | Style preferences |
| GET, POST, DELETE | `/api/me/wishlist[/{id}]` | customer | Wishlist |
| POST | `/api/me/views/{id}` | customer | Record a view with its source |
| GET, DELETE | `/api/me/history` | customer | Browsing history |
| GET, POST, PUT, DELETE | `/api/admin/products[/{id}]` | admin | Catalogue management |
| POST | `/api/admin/ml/predict-style` | admin | Classifier prediction with probabilities |
| GET | `/api/admin/ml/metrics` | admin | Latest training report |
| POST | `/api/admin/ml/retrain` | admin | Run the training pipeline |
| GET | `/api/admin/analytics` | admin | Engagement metrics |

## Deployment

The app is **not currently deployed**. It needs a Python web host and a MySQL database. One free-tier route:

1. Create a MySQL database on Aiven, Railway or a similar provider.
2. Create a Render or Railway web service from this repository:
   - build command `pip install -r requirements.txt`
   - start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Set the variables from `.env.example`, plus `APP_ENV=production` (this makes session cookies HTTPS-only).
4. Run `python -m scripts.setup_db` once against the hosted database.
5. Use a persistent disk for `ARTIFACTS_DIR`, or run training at startup, because free hosts often reset local files.

## Project background

The original version was a college project at KL University: a fashion design web application with a JavaScript front end, MySQL storage, and clustering, classification and Apriori used to personalise recommendations.

This repository is a **rebuilt and extended portfolio version**, written from scratch. New in this version:

- the FastAPI backend
- the separated, retrainable ML pipeline with model selection and held-out evaluation
- the explainable recommendation engine
- complete-the-look and similar-item features
- the admin ML dashboard and engagement analytics
- the synthetic dataset generator
- SVG product illustrations
- the automated tests and CI

All data is synthetic. **No engagement uplift figure is claimed here.** The analytics tab measures recommendation engagement from whatever interactions are actually recorded.

## Future enhancements

- A/B test the recommendation weights and report the uplift in saves
- Image embeddings (for example CLIP) when real product photos are available
- Collaborative filtering once there are enough real users
- Size and fit preferences, and stock-aware recommendations
- Background job queue for retraining on a schedule
- Docker Compose for one-command setup

## License

[MIT](LICENSE)
