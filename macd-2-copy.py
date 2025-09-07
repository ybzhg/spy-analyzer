import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta

import numpy as np
import argparse

from colorama import Fore, Style  # Import colorama for text formatting

import requests
import io
import sys
import pandas_market_calendars as mcal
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
#    sys.exit()


# Parse command-line arguments
parser = argparse.ArgumentParser(description="Fetch and analyze stock data.")
parser.add_argument(
    "ticker", type=str, help="Stock ticker symbol to fetch data for (e.g., 'TQQQ')"
)

args = parser.parse_args()

ticker = args.ticker



# Capture the printed output, ver5
output = io.StringIO()
sys.stdout = output





# Step 1: Fetch data for the past 25 days to calculate MACD
# ticker = "SPY"
data = yf.download(ticker, period="6mo", interval="1d")  # Fetch past 25 days of daily data

print(data.tail())  # Print the last few rows


data.to_csv("qqq_data.csv")


# Use Adjusted Close for calculations
## data['Close'] = data['Adj Close']


def calculate_macd(data, short_period=12, long_period=26, signal_period=9):
    # Calculate EMAs
    data['ShortEMA'] = data['Close'].ewm(span=short_period, adjust=False).mean()
    data['LongEMA'] = data['Close'].ewm(span=long_period, adjust=False).mean()
    
    # MACD Line
    data['MACD'] = data['ShortEMA'] - data['LongEMA']
    
    # Signal Line
    data['Signal'] = data['MACD'].ewm(span=signal_period, adjust=False).mean()
    
    # Histogram
    data['Histogram'] = data['MACD'] - data['Signal']
    
    return data

def generate_signals(data):
    # Buy signal when MACD crosses above Signal Line
    data['Buy_Signal'] = (data['MACD'] > data['Signal']) & (data['MACD'].shift(1) <= data['Signal'].shift(1))
    
    # Sell signal when MACD crosses below Signal Line
    data['Sell_Signal'] = (data['MACD'] < data['Signal']) & (data['MACD'].shift(1) >= data['Signal'].shift(1))
    
    return data


# Calculate MACD
data = calculate_macd(data, 8, 18, 6)

# Generate buy/sell signals
data = generate_signals(data)

# Filter rows with signals
signals = data[data['Buy_Signal'] | data['Sell_Signal']]

# Iterate over signals and print
for index, row in signals.iterrows():
    # Convert to scalar using .item() for unambiguous evaluation
    buy_signal = row['Buy_Signal'].item() if isinstance(row['Buy_Signal'], pd.Series) else row['Buy_Signal']
    sell_signal = row['Sell_Signal'].item() if isinstance(row['Sell_Signal'], pd.Series) else row['Sell_Signal']
    
    # Ensure 'Close' is scalar
    close_price = row['Close'].item() if isinstance(row['Close'], pd.Series) else row['Close']
    

    # Get the date 30 days ago
    thirty_days_ago = datetime.now() - timedelta(days=14)

    # Modify the print logic to check if the signal is within the last 30 days
    if buy_signal and index >= thirty_days_ago:
        print(f"Buy Signal on {index.date()}: Price = {close_price:.2f}")
    if sell_signal and index >= thirty_days_ago:
        print(f"Sell Signal on {index.date()}: Price = {close_price:.2f}")
        





# Restore stdout
sys.stdout = sys.__stdout__

# Send the captured results via telegram
email_body = output.getvalue()

# Validate and load Telegram configuration
validate_telegram_config()
bot_token = TELEGRAM_BOT_TOKEN
chat_id = TELEGRAM_CHAT_ID

# Send a message to Telegram
message = f"MACD 8-18-6 for {ticker}:\n{email_body}"
response = requests.get(
    f"https://api.telegram.org/bot{bot_token}/sendMessage",
    params={"chat_id": chat_id, "text": message},
)

if response.status_code == 200:
    print("Results sent to Telegram successfully!")
else:
    print(f"Failed to send to Telegram: {response.status_code}")
