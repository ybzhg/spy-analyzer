### Notify users if ratio change is 2.5% (up or down) after checking TQQQ, SPXL ETF etc.
### But it is failed to get VIX data which indicate the fearness of market... higher VIX, stock will drop more.

import yfinance as yf
import pandas as pd
import numpy as np
import argparse

from colorama import Fore, Style  # Import colorama for text formatting

import requests
import io
from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    validate_telegram_config,
)
import sys

import pandas_market_calendars as mcal
from datetime import datetime
import sys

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

#print(f"Today ({today}) is a stock market open day. Proceeding with the script...") , continue jobs below


# Step 1: Fetch data for multiple timeframes, now it is TQQQ, you can change ticker to any ETF SPY/SPXL, QQQ/TQQQ
# Parse command-line arguments, e.g. python3 ./ver3.py SPXL --days 10
parser = argparse.ArgumentParser(description="Fetch and analyze stock data.")
parser.add_argument(
    "ticker", type=str, help="Stock ticker symbol to fetch data for (e.g., 'TQQQ')"
)
parser.add_argument(
    "--days", type=int, default=10, help="Number of days to analyze (default: 10)"
)
args = parser.parse_args()

# Get the ticker from the command-line argument
ticker = args.ticker
num_days = args.days


# Capture the printed output, ver5
output = io.StringIO()
sys.stdout = output

#ticker = "TQQQ"
# Fetch daily data for the past 1 day, 5m interval  (3k file size)
data_daily = yf.download(ticker, period="1d", interval="5m")


# Fetch daily data for the past 1 month, 1d internval 
data_daily2 = yf.download(ticker, period="5d", interval="1d")
yesterdays_close = data_daily2['Close'].iloc[-2].item()

# Check if sufficient data is fetched
if len(data_daily) < 11:
    print("Not enough data to perform analysis. Please ensure sufficient data is fetched.")
else:
    # Fetch live price
    try:
        live_price = yf.Ticker(ticker).history(period="1d")['Close'].iloc[-1]
        print(f"\n{ticker} Live Price: {live_price:.2f} ")
    except Exception:
        print("Could not fetch live price. Using the latest close price from historical data.")

    # Latest Price vs. Previous Close
    #latest_close = float(data_daily['Close'].iloc[-1])
    #previous_close = float(data_daily['Close'].iloc[-2])
    latest_close = data_daily['Close'].iloc[-1].item()
    previous_close = data_daily['Close'].iloc[-2].item()
    percentage_change_close = ((latest_close - yesterdays_close) / yesterdays_close) * 100
    print(f"Now:{latest_close:.2f},(-1)day: {yesterdays_close:.2f},Ratio: {percentage_change_close:.2f}%\n")

    # Restore stdout
    sys.stdout = sys.__stdout__

    # Send the captured results via telegram
    email_body = output.getvalue()

    # Validate and load Telegram configuration
    validate_telegram_config()
    bot_token = TELEGRAM_BOT_TOKEN
    chat_id = TELEGRAM_CHAT_ID

    if percentage_change_close > 2.5 or percentage_change_close < -2.5: 
        # Send a message to Telegram
        message = f"Update: {email_body}"
        response = requests.get(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            params={"chat_id": chat_id, "text": message},
        )

        if response.status_code == 200:
            print("Results sent to Telegram successfully!")
        else:
            print(f"Failed to send to Telegram: {response.status_code}")
 
