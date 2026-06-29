# Technical Indicator Visualization System for Quantitative Trading

## 1. Feature Overview

- Fetch A-share daily data from AkShare
- Compute MA5/10/20/60, MACD, RSI, KDJ, BOLL
- Draw interactive candlestick and indicator subplots with Pyecharts
- Provide a web page interaction with Streamlit
- Backtest the MA5 / MA20 golden-cross & death-cross strategy, outputting returns, drawdown, and win rate

## 2. Install Dependencies

```bash
pip install -r requirements.txt
```

## 3. Start the System

```bash
streamlit run app.py
```

After startup, the browser opens the local page automatically (usually `http://localhost:8501`).

## 4. Usage

1. Enter the stock code on the left (e.g. `600519`)
2. Select the start and end dates
3. Check the indicators you want to display
4. Click "Analyze Data"

## 5. Project Structure

```text
app.py                  # Streamlit entry point
src/data_fetcher.py     # AkShare data fetching and preprocessing
src/indicators.py       # Technical indicator computation
src/backtest.py         # MA golden-cross / death-cross backtest
src/charting.py         # Pyecharts chart composition
```
