# Profit

A Streamlit portfolio-analysis prototype that pairs market data with an interactive strategy dashboard.

- Uses yfinance to look up market data
- Visualizes asset allocation and illustrative 12-month projections with Plotly
- Uses Gemini and Pydantic to turn free-form input into a structured strategy for the dashboard

## Run locally

```sh
python -m pip install -r requirements.txt
streamlit run app.py
```

Configure `GEMINI_API_KEY` before startup. The projections illustrate how the assumptions affect the output.
