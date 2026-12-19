# FabricIQ

Season planning dashboard for a clothing manufacturer. One forecast drives fabric buying, production, city dispatch, and promotions. Ask FabricIQ answers questions from the current plan.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and set `GEMINI_API_KEY` for question answering.

## Deploy

Push this repository to Streamlit Community Cloud, set `GEMINI_API_KEY` in secrets, and use `app.py` as the entry file.

A sales CSV with columns `year, month, product, size, city, units` can replace the built-in history.
