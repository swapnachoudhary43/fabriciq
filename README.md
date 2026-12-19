Install: pip install -r requirements.txt
Optional Claude key: copy .streamlit/secrets.toml.example to .streamlit/secrets.toml and set ANTHROPIC_API_KEY
Run locally: streamlit run app.py
Deploy: upload this folder to Streamlit Community Cloud, set the same secret, and use app.py as the entry file
Optional: upload a CSV with columns year, month, product, size, city, units to replace the built-in sales
