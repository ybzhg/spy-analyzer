#### Monitor volumn spike, Highlight disproportionate movements

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import sys



import requests
import io
from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    validate_telegram_config,
)

import pandas_market_calendars as mcal
#from datetime import datetime
from datetime import datetime, timedelta



# Get the NYSE calendar
nyse = mcal.get_calendar('NYSE')

# Get today's date
today = datetime.now().date()

# Check if today is a market open day
schedule = nyse.schedule(start_date=today, end_date=today)
is_open = not schedule.empty

if not is_open:
    print(f"Today ({today}) is not a stock market open day. Exiting script.")
    sys.exit()






# Define the tickers
spy_ticker = "SPY"
index_ticker = "^GSPC"  # S&P 500 Index

# Fetch historical data including today
start_date = "2024-02-01"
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
print(f"\nToday's SPY Volume: {today_volume/1000000}")
print(f"Today's Return (%): {today_return * 100:.2f}")
print(f"Buy/Sell Signal: {signal}, Vol Spike: {volume_spike_today}")




# Restore stdout
sys.stdout = sys.__stdout__


# Send the captured results via telegram
email_body = output.getvalue()

# Validate and load Telegram configuration
validate_telegram_config()
bot_token = TELEGRAM_BOT_TOKEN
chat_id = TELEGRAM_CHAT_ID


# Send a message to Telegram
message = f"Volume: {email_body}"
response = requests.get(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            params={"chat_id": chat_id, "text": message},
        )

if response.status_code == 200:
    print("Results sent to Telegram successfully!")
else:
    print(f"Failed to send to Telegram: {response.status_code}")







sys.exit() ### Justin, comment out to run codes below


def calculate_signal(row, spy_data, index_data):
    # Get the integer position of the current row
    row_position = spy_data.index.get_loc(row.name)
    
    # Skip the first 20 rows (for rolling averages)
    if row_position < 20:
        return "Neutral"
    
    # Compute the rolling mean up to the current row position
    rolling_mean = spy_data['Avg Notional Value'].iloc[:row_position].mean()

    # Ensure `rolling_mean` is a scalar and compare
    is_volume_spike = row['Notional Value'] > (rolling_mean * 2)

    #print(f"Row Position: {row_position}")
    #print(f"Rolling Mean: {rolling_mean}")
    #print(f"Notional Value: {row['Notional Value']}")
    #print(f"Is Volume Spike: {is_volume_spike}")

    # Determine buy/sell/neutral signal
    signal = "Neutral"
    if is_volume_spike:
        # Ensure row.name exists in both DataFrames
        if row.name in index_data.index:
            index_return = index_data.at[row.name, 'Daily Return']
            spy_return = row['Daily Return']
            # Compare SPY daily return with index daily return
            if spy_return > 0 and spy_return > index_return:
                signal = "Buy"
            elif spy_return < 0 and spy_return < index_return:
                signal = "Sell"
    return signal



# Apply the signal calculation for all rows
spy_data['Signal'] = spy_data.apply(calculate_signal, axis=1, args=(spy_data, index_data))

# Filter for the last 120 days
last_120_days = spy_data.iloc[-120:]

# Display the results for the last 120 days
print("\nLast 120 Days Analysis:")
print(last_120_days[['Volume', 'Daily Return', 'Notional Value', 'Avg Notional Value', 'Signal']])

# Save the last 120 days to a CSV
last_120_days.to_csv("Last_120_Days_Analysis.csv", index=True)
