import streamlit as st
import os
import json
import yfinance as yf
import plotly.graph_objects as go
import numpy as np
from dotenv import load_dotenv
import google.generativeai as genai
from pydantic import BaseModel, Field
from typing import List

# --- INITIAL SETUP ---
st.set_page_config(page_title="Profit AI", layout="wide")
load_dotenv()

# Setup Gemini 2.0 Flash
# Note: In Codespaces, ensure GEMINI_API_KEY is set in Secrets
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("Missing GEMINI_API_KEY. Please set it in your environment or .env file.")
    st.stop()

genai.configure(api_key=api_key)
model = genai.GenerativeModel('gemini-2.0-flash')

# --- DATA MODELS ---
class PortfolioItem(BaseModel):
    ticker: str
    percentage: float
    current_price: float
    reason: str

class InvestmentPlan(BaseModel):
    user_goal: str
    risk_profile: str
    portfolio: List[PortfolioItem]
    expected_annual_return: str
    confidence_score: int

# --- CORE LOGIC ---
def get_market_data(tickers):
    """Fetches real-time prices using yfinance."""
    prices = {}
    for ticker in tickers:
        try:
            data = yf.Ticker(ticker)
            prices[ticker] = round(data.history(period="1d")['Close'].iloc[-1], 2)
        except:
            prices[ticker] = 0.0
    return prices

def calculate_projection(initial_amt, monthly_contribution, annual_return_str, months=12):
    """Simulates monthly compounding growth."""
    try:
        rate = float(annual_return_str.replace('%', '')) / 100
    except:
        rate = 0.07 # Default 7% if parsing fails
    
    monthly_rate = rate / 12
    balances = [initial_amt]
    
    for _ in range(1, months + 1):
        next_balance = (balances[-1] + monthly_contribution) * (1 + monthly_rate)
        balances.append(round(next_balance, 2))
    
    return balances

def generate_ai_response(user_input):
    """Agentic Workflow: Ticker Discovery -> RAG -> Structured Planning."""
    # Step 1: Suggest Tickers
    ticker_prompt = f"Recommend 3-5 Stock/ETF tickers for: {user_input}. Return ONLY a comma-separated list."
    ticker_res = model.generate_content(ticker_prompt).text.strip()
    tickers = [t.strip() for t in ticker_res.split(",")]
    
    # Step 2: Fetch Real Prices (RAG)
    market_prices = get_market_data(tickers)
    
    # Step 3: Final Plan Generation
    final_prompt = f"""
    User Input: {user_input}
    Current Market Prices: {market_prices}
    
    As a Wealth Management AI, create a portfolio in JSON. Use English.
    Structure: {{ "user_goal": "...", "risk_profile": "...", "portfolio": [{{ "ticker": "...", "percentage": 0.X, "current_price": 0.0, "reason": "..." }}], "expected_annual_return": "X%", "confidence_score": 95 }}
    """
    
    response = model.generate_content(final_prompt, generation_config={"response_mime_type": "application/json"})
    return InvestmentPlan(**json.loads(response.text))

# --- STREAMLIT UI ---
st.title("💰 Profit: AI Wealth Agent")
st.caption("Empowering your financial future with Gemini 2.0 Flash")

# Session State Management
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_plan" not in st.session_state:
    st.session_state.last_plan = None

# Sidebar: Strategy & Projections
with st.sidebar:
    st.header("📈 Strategy Dashboard")
    if st.session_state.last_plan:
        plan = st.session_state.last_plan
        st.subheader("Allocation Strategy")
        
        # Pie Chart
        fig = go.Figure(data=[go.Pie(
            labels=[i.ticker for i in plan.portfolio],
            values=[i.percentage for i in plan.portfolio],
            hole=.4
        )])
        fig.update_layout(margin=dict(l=0, r=0, b=0, t=0), height=250)
        st.plotly_chart(fig, use_container_width=True)
        
        st.metric("Expected Return", plan.expected_annual_return)
        
        # Growth Projection
        st.markdown("---")
        st.subheader("12-Month Projection")
        initial_cap = 5000 # Example starting value
        monthly_in = 500   # Example monthly savings
        
        proj_data = calculate_projection(initial_cap, monthly_in, plan.expected_annual_return)
        
        line_fig = go.Figure(data=go.Scatter(x=list(range(13)), y=proj_data, mode='lines+markers', line=dict(color='#00C49F')))
        line_fig.update_layout(margin=dict(l=0, r=0, b=0, t=0), height=180, xaxis_title="Months", yaxis_title="Balance ($)")
        st.plotly_chart(line_fig, use_container_width=True)
        st.write(f"Estimated Year 1: **${proj_data[-1]:,.2f}**")
    else:
        st.info("Start a chat to generate your wealth strategy.")

# Chat Interface
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Tell me about your financial goals..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing markets..."):
            try:
                plan = generate_ai_response(prompt)
                st.session_state.last_plan = plan 
                
                res_text = f"I've built a **{plan.risk_profile}** strategy for your goal: *{plan.user_goal}*.\n\n"
                for item in plan.portfolio:
                    res_text += f"- **{item.ticker}** ({item.percentage*100:.0f}%): {item.reason} (Current: ${item.current_price})\n"
                
                st.markdown(res_text)
                st.session_state.messages.append({"role": "assistant", "content": res_text})
                st.rerun()
            except Exception as e:
                st.error(f"Engine Error: {e}")