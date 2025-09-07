import yfinance as yf
import pandas as pd
import numpy as np
import argparse
import os
from datetime import datetime, timedelta
import pandas_market_calendars as mcal


import sys
import requests
import io
from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    validate_telegram_config,
)


# Get the NYSE calendar
nyse = mcal.get_calendar('NYSE')

# Get today's date
today = datetime.now().date()

# Check if today is a market open day
schedule = nyse.schedule(start_date=today, end_date=today)
is_open = not schedule.empty

if not is_open:
    print(f"Today ({today}) is not a stock market open day. Exiting script.")
    exit()

# Parse command-line arguments
parser = argparse.ArgumentParser(description="Fetch and analyze stock data.")
parser.add_argument(
    "ticker", type=str, help="Stock ticker symbol to fetch data for (e.g., 'TQQQ')"
)
parser.add_argument(
    "--days", type=int, default=10, help="Number of days to analyze (default: 10)"
)
args = parser.parse_args()

ticker = args.ticker
num_days = args.days






# Define tickers for SPY and Index
spy_ticker = "SPY"
index_ticker = "^GSPC"

# Fetch historical data including today
##start_date = "2024-01-01"
# Get today's date
today = datetime.now().date()
# Set start_date as 365 days before today
start_date = (today - timedelta(days=365)).strftime("%Y-%m-%d")

##end_date = datetime.now().strftime("%Y-%m-%d")
end_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")


# Fetch SPY and Index data
spy_data = yf.download(spy_ticker, start=start_date, end=end_date)
index_data = yf.download(index_ticker, start=start_date, end=end_date)


# Calculate the size of the DataFrame in memory
data_size = sys.getsizeof(spy_data)
print(f"Data size in memory 2: {data_size} bytes")



# Capture the printed output, ver5
output = io.StringIO()
sys.stdout = output


# Flatten the DataFrame if multi-indexed
if isinstance(spy_data.columns, pd.MultiIndex):
    spy_data = spy_data.xs(spy_ticker, axis=1, level='Ticker')
if isinstance(index_data.columns, pd.MultiIndex):
    index_data = index_data.xs(index_ticker, axis=1, level='Ticker')

# Check the columns in the data
##print("SPY Data Columns:", spy_data.columns)
##print("Index Data Columns:", index_data.columns)

# Use 'Close' as a fallback if 'Adj Close' is missing
price_column = 'Adj Close' if 'Adj Close' in spy_data.columns else 'Close'

# Calculate daily returns
spy_data['Daily Return'] = spy_data[price_column].pct_change()
index_data['Daily Return'] = index_data[price_column].pct_change()

# Compare price movements
comparison = pd.DataFrame({
    'SPY Return (%)': spy_data['Daily Return'] * 100,
    'Index Return (%)': index_data['Daily Return'] * 100
}).dropna()






# Highlight disproportionate movements
comparison['Disproportionate Move'] = np.where(
    abs(comparison['SPY Return (%)']) > abs(comparison['Index Return (%)'] * 2),      #tuning parameter  1.3, 7, 1.3
    "YES", "NO"
)

# Calculate Notional Value for inflows
spy_data['Notional Value'] = spy_data['Volume'] * spy_data[price_column]

# Calculate moving average to spot anomalies
spy_data['Avg Notional Value'] = spy_data['Notional Value'].rolling(window=3).mean()    #tuning parameter, 2, 3, 1.2

# Identify volume spikes
spy_data['Volume Spike'] = np.where(
    spy_data['Notional Value'] > spy_data['Avg Notional Value'] * 1.2,                 #tuning parameter 
    "YES", "NO"
)







# Debug: Check if 'Volume Spike' exists
##print(spy_data.columns)
##print(spy_data.tail())

# Analyze today's data
if 'Volume Spike' in spy_data.columns:
    volume_spike_today = spy_data['Volume Spike'].iloc[-1] == "YES"
else:
    raise ValueError("'Volume Spike' column is missing in the DataFrame.")

# Extract today's volume and return explicitly as scalar values
today_volume = spy_data['Volume'].iloc[-1]  # Extract volume as scalar
today_return = spy_data['Daily Return'].iloc[-1]  # Extract return as scalar

# Determine buy/sell signal
signal = "Neutral"
if volume_spike_today:
    if today_return > 0 and today_return > index_data['Daily Return'].iloc[-1]:
        signal = "Buy"
    elif today_return < 0 and today_return < index_data['Daily Return'].iloc[-1]:
        signal = "Sell"

# Save results
comparison.to_csv("SPY_vs_Index_Returns.csv", index=True)
spy_data.to_csv("SPY_Volume_Spikes.csv", index=True)

# Display key insights
##print("Disproportionate Price Movements (SPY vs Index):")
##print(comparison[comparison['Disproportionate Move'] == "YES"])

##print("\nDays with Volume Spikes in SPY:")
##print(spy_data[spy_data['Volume Spike'] == "YES"][['Notional Value', 'Avg Notional Value', 'Volume Spike']])

# Today's Analysis
### zyb print(f"\nToday's SPY Volume: {today_volume/1000000}")
### zyb print(f"Today's Return (%): {today_return * 100:.2f}")
### zyb print(f"Buy/Sell Signal: {signal}, Vol Spike: {volume_spike_today}")








# Fetch daily data for the main ticker
data_daily = yf.download(ticker, period="1mo", interval="1d")    ## 1y for test, if 6mon, it will show error: python3 ./22.py SPY --days 180

# Check if sufficient data is fetched
if len(data_daily) < 11:
    print("Not enough data to perform analysis. Please ensure sufficient data is fetched.")
    exit()

# Calculate moving averages and RSI
data_daily['MA_3d'] = data_daily['Close'].rolling(window=3).mean()
data_daily['MA_5d'] = data_daily['Close'].rolling(window=5).mean()
data_daily['MA_15d'] = data_daily['Close'].rolling(window=15).mean()

def calculate_rsi(series, period=7):
    series = series.squeeze()  # Ensure the series is one-dimensional
    delta = series.diff()
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    avg_gain = pd.Series(gain, index=series.index).rolling(window=period, min_periods=1).mean()
    avg_loss = pd.Series(loss, index=series.index).rolling(window=period, min_periods=1).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

data_daily['RSI'] = calculate_rsi(data_daily['Close'], period=7)

# File path for saving results
output_file = "daily_analysis_results.csv"

# Analyze and save daily results
daily_results = []


## for i in range(num_days, 0, -1):
for i in range(1, 0, -1):
    date = data_daily.index[-i].date()
    todays_close = data_daily['Close'].iloc[-i].item()
    ma_5d = float(data_daily['MA_5d'].iloc[-i])
    ma_15d = float(data_daily['MA_15d'].iloc[-i])
    current_rsi = float(data_daily['RSI'].iloc[-i])
    previous_rsi = float(data_daily['RSI'].iloc[-(i + 1)]) if i != num_days else None

    todays_open = data_daily['Open'].iloc[-i].item()
    todays_high = data_daily['High'].iloc[-i].item()
    todays_low = data_daily['Low'].iloc[-i].item()
    yesterdays_close = data_daily['Close'].iloc[-(i + 1)].item()
    todays_volume = data_daily['Volume'].iloc[-i].item()
    
    # Calculate risk and close-open difference
    risk = ((todays_high - todays_low) / yesterdays_close) * 100
    close_open_diff = ((todays_close - yesterdays_close) / yesterdays_close) * 100  #yesterdays_close replaced todays_open

    # Calculate moving average signals
    mv_signals = []
    if todays_close < ma_5d:
        mv_signals.append("Below 5-day MA")
    if todays_close < ma_15d:
        mv_signals.append("Below 15-day MA")

    mv_signals = ", ".join(mv_signals) if mv_signals else "No signals"

    # Calculate RSI signal
    rsi_signal = "Neutral"
    rsi_change = 0
    if previous_rsi is not None:
        rsi_change = ((current_rsi - previous_rsi) / previous_rsi) * 100
        if rsi_change <= -16 and current_rsi < 80:
            rsi_signal = "Sell: RSI dropped by 16% or more"
        elif rsi_change >= 16 and current_rsi > 35:
            rsi_signal = "Buy: RSI increased by 16% or more"

    # Determine volume spike
    volume_spike_today = spy_data['Volume Spike'].iloc[-i] == "YES"







    # Iterate over historical data and simulate trading, *** KEY parameters - ZYB ***
    # Determine result (Buy/Sell/Hold) from your existing logic
    result = "No-Buy-or-Sell"
    action = " "
    if volume_spike_today and todays_close < ma_5d and rsi_change <= -29 and current_rsi < 80 and close_open_diff < -0.4:     ### -30 -> -29 to cover two drawdown:2024-4-4, 2024-7-17
        ## 2020-7-13, RSI drop -17, it's better to keep it diff = -0.87
        ## 2020-8-11, RSI drop -24, diff = -0.83, better to keep it,  rsi_change from -16 to -28
        ### zyb:: 
        result = "Sell"
        action = "Volume spike detected, below 5-day MA, RSI dropped significantly."
    
    elif rsi_change > 35 and close_open_diff > 1: ## 0.5 -> 1
        result = "Buy"
        action = "RSI increased significantly above threshold."

    ### zyb: SPY drop 3% in a day, 2020 Feb/Mar, 2021/5/12 drop 2%, 2022/8/22 drop 2%, 2022-12-15 drop 2%, 2023-2-21
    elif close_open_diff < -2.0:   ## bias: 2020-3-27 sell. 优化- 通常没有那么大（2.0）震荡，但2020 年很多，或2022年
        result = "Sell"
        action = "drop 2%"
   
    elif close_open_diff > 5 and todays_close > ma_5d:  
        ### 2020-4-6, increased 6%, 2020-5-18, increased 3.0%
        ### 2023-1-20, increased 1.86%, RSSI >16%
        result = "Buy"
        action = "increased significantly above threshold."

    elif  todays_close < ma_5d and rsi_change <= -25 and current_rsi < 80 and close_open_diff < -1.3:   ### 2022 bear market， opt7 and opt8, tough no volumn spike
        result = "Sell"

    #elif close_open_diff > 1.8 and rsi_change > 16:
    #    result = "Buy"

    ### 2023-3-9
    #elif close_open_diff < -1.8 and todays_close < ma_5d and rsi_change <= -23 and current_rsi < 80:    
    #    result = "Sell"

    ## 2021-7-19, below 5d, Spike true, down -1.47%
    #
    #  
    print(f"SPY Suggestion: {result}")

    if rsi_change > 35 and close_open_diff > 0.50: ## 0.5 -> 1
        print("Consider to buy > 0.5 \n");

    # Save results for this day
    daily_results.append({
        "Date": date,
        "Today Close":todays_close,
        "Yesterday Close":yesterdays_close,
        "MA Signals": mv_signals,
        "RSI Signal": rsi_signal,
        "RSI_change": rsi_change,
        "Volume Spike": "YES" if volume_spike_today else "NO",
        "Volume": todays_volume,
        "Fluc": risk,
        "Close-Open diff": close_open_diff,
        "Result": result,
    })






    # Restore stdout
    sys.stdout = sys.__stdout__

    # Send the captured results via telegram
    email_body = output.getvalue()

    # Validate and load Telegram configuration
    validate_telegram_config()
    bot_token = TELEGRAM_BOT_TOKEN
    chat_id = TELEGRAM_CHAT_ID

    # Send a message to Telegram
    message = f"{email_body}"
    response = requests.get(
                    f"https://api.telegram.org/bot{bot_token}/sendMessage",
                    params={"chat_id": chat_id, "text": message},
                )

    if response.status_code == 200:
        print("Results sent to Telegram successfully!")
    else:
        print(f"Failed to send to Telegram: {response.status_code}")



exit()


# Create a DataFrame from the results
results_df = pd.DataFrame(daily_results)

# Save or append to the CSV file
#if os.path.exists(output_file):
#    results_df.to_csv(output_file, mode='a', header=False, index=False)
#else:
results_df.to_csv(output_file, index=False)

print(f"Daily results saved to {output_file}")

# Save additional analysis for disproportionate movements and volume spikes
comparison = pd.DataFrame({
    'SPY Return (%)': spy_data['Close'].pct_change() * 100,
    'Index Return (%)': index_data['Close'].pct_change() * 100
}).dropna()

comparison['Disproportionate Move'] = np.where(
    abs(comparison['SPY Return (%)']) > abs(comparison['Index Return (%)'] * 2),
    "YES", "NO"
)

comparison.to_csv("SPY_vs_Index_Disproportionate.csv", index=True)
spy_data.to_csv("SPY_Enhanced_Volume_Spikes.csv", index=True)

print("Disproportionate movements and volume spikes saved for analysis.")




'''
    # Determine result and action
    result = "No-Buy-or-Sell"
    action = " "
    if volume_spike_today and todays_close < ma_5d and rsi_change <= -16 and current_rsi < 80:
        result = "Sell"
        action = "Volume spike detected, below 5-day MA, RSI dropped significantly."
    elif rsi_change >= 35 and close_open_diff > 0.5:
        result = "Buy"
        action = "RSI increased significantly above threshold."
    print(f"Suggestion: {result}")
'''
