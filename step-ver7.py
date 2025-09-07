### MA 3,5,15d;  RSI info 

import yfinance as yf
import pandas as pd
import numpy as np
import argparse

from colorama import Fore, Style  # Import colorama for text formatting

import requests
import io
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

#print(f"Today ({today}) is a stock market open day. Proceeding with the script..."), continue jobs below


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
# Fetch daily data for the past 1 month (1k file size)
data_daily = yf.download(ticker, period="1mo", interval="1d")

# Fetch 5-minute interval data for the past 5 days 15k file size -> 1d, 3k
data2 = yf.download(ticker, period="5d", interval="5m")  # Fetch 1 year of daily data
data2 = data2[['Open', 'High', 'Low', 'Close']]  # Keep relevant columns
#print("Historical Data for SPXL: 5 days, interval 5 minutes")

# Step 2: Calculate data (Risk, Moving Average, RSI)
# Calculate Daily Price Change Percentage
data2['Daily Change %'] = ((data2['Close'] - data2['Close'].shift(1)) / data2['Close'].shift(1)) * 100

# Check if sufficient data is fetched
if len(data_daily) < 11 or len(data2) < 5:
    print("Not enough data to perform analysis. Please ensure sufficient data is fetched.")
else:
    # Calculate daily metrics
    data_daily['Daily Change %'] = ((data_daily['Close'] - data_daily['Close'].shift(1)) / data_daily['Close'].shift(1)) * 100
    data_daily['MA_3d'] = data_daily['Close'].rolling(window=3).mean()
    data_daily['MA_5d'] = data_daily['Close'].rolling(window=5).mean()
    data_daily['MA_15d'] = data_daily['Close'].rolling(window=15).mean()

    # Fetch live price
    try:
        live_price = yf.Ticker(ticker).history(period="1d")['Close'].iloc[-1]
        print(f"\nLive Price: {live_price:.2f}\n")
    except Exception:
        print("Could not fetch live price. Using the latest close price from historical data.")

    # Today's Open vs. Yesterday's Close
    todays_open = data_daily['Open'].iloc[-1].item()
    #todays_open = float(data_daily['Open'].iloc[-1])
    #yesterdays_close = float(data_daily['Close'].iloc[-2])
    yesterdays_close = data_daily['Close'].iloc[-2].item()
    percentage_change_open = ((todays_open - yesterdays_close) / yesterdays_close) * 100
    print("### Today's vs. Yesterday's:")
    print(f"Today's Open Price      : {todays_open:.2f}")
    print(f"Yesterday's Close Price : {yesterdays_close:.2f}")
    print(f"Change since stock open today: {percentage_change_open:.2f}%\n")

    # Latest Price vs. Previous Close
    #latest_close = float(data_daily['Close'].iloc[-1])
    #previous_close = float(data_daily['Close'].iloc[-2])
    latest_close = data_daily['Close'].iloc[-1].item()
    previous_close = data_daily['Close'].iloc[-2].item()
    percentage_change_close = ((latest_close - previous_close) / previous_close) * 100
    print(f"### Latest Close Price  : {latest_close:.2f}")
    print(f"Yesterday's Close Price : {previous_close:.2f}")
    print(f"Change since Yesterday's Close: {percentage_change_close:.2f}%\n")

    # Calculate RSI
    def calculate_rsi(series, period=7): ## 7 days
        series = series.squeeze()  # Ensure the series is one-dimensional
        delta = series.diff()
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)
        avg_gain = pd.Series(gain, index=series.index).rolling(window=period, min_periods=1).mean()
        avg_loss = pd.Series(loss, index=series.index).rolling(window=period, min_periods=1).mean()
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    # Add RSI to the DataFrame
    data_daily['RSI'] = calculate_rsi(data_daily['Close'], period=7) ## 7 days 

    # Analyze the last 10 (num_days) days for daily data, Moving average and RSI
    print("\n### Analysis for Last 5 Days: Risk, MA, RSI")
    for i in range(num_days, 0, -1):
        date = data_daily.index[-i].date()
        todays_open = data_daily['Open'].iloc[-i].item()
        todays_close = data_daily['Close'].iloc[-i].item()
        todays_high = data_daily['High'].iloc[-i].item()
        todays_low = data_daily['Low'].iloc[-i].item()
        yesterdays_close = data_daily['Close'].iloc[-(i + 1)].item()
        todays_volume = data_daily['Volume'].iloc[-i].item() / 1000000
        ma_3d = float(data_daily['MA_3d'].iloc[-i])
        ma_5d = float(data_daily['MA_5d'].iloc[-i])
        ma_15d = float(data_daily['MA_15d'].iloc[-i])


        # Calculate risk and close-open difference
        risk = ((todays_high - todays_low) / yesterdays_close) * 100
        close_open_diff = ((todays_close - yesterdays_close) / yesterdays_close) * 100  #yesterdays_close replaced todays_open



        # Generate MA signals
        mv_signals = []
        if todays_close < ma_5d and todays_close > ma_15d:
            mv_signals.append("<< Warn: Below 5d")
        if todays_close < ma_15d:
            mv_signals.append("<< Sell: Below 15d")

        if todays_close > ma_3d and todays_close < ma_5d:   ## 2025-1-1 new update, potential buy signal
            mv_signals.append(">> above 3d")
        if todays_close > ma_5d:   ## 2025-1-1 new update, potential buy signal
            mv_signals.append(">> Consider buy: above 5d")
        if todays_close > ma_15d:   ## 2025-1-1 new update, potential buy signal
            mv_signals.append(">> above 15d")


        print()
        print(f"{date}:\n1.Fluc={risk:.2f}%,Vol={todays_volume:.2f}, Up={close_open_diff:.2f}")
        # Determine if the message should be in red
        if todays_close < ma_5d:
            print(f"2.MA: {', '.join(mv_signals) if mv_signals else 'No signals'}{Style.RESET_ALL}")
        else:
            # Print normally if not below the 15-day MA
            print(f"2.MA: {', '.join(mv_signals) if mv_signals else 'No signals'}")

        date = data_daily.index[-i].date()
        current_rsi = float(data_daily['RSI'].iloc[-i])
        previous_rsi = float(data_daily['RSI'].iloc[-(i + 1)]) if i != 10 else None  # Ensure no index error

        #print(f"previous: {previous_rsi}")
            
        # Determine if RSI change triggers a signal
        signal = "Neutral"
        rsi_change = None  # <-- Define with a default to prevent NameError  050425 fix
		
        if previous_rsi is not None:  # Ensure there's a previous RSI value
            rsi_change = ((current_rsi - previous_rsi) / previous_rsi) * 100
            if rsi_change <= -16 and current_rsi < 80:      # 80, and 35 
                signal = "<<< Sell: RSI dropped by 16% or more, and current RSI < 80 "
            elif rsi_change >= 16 and current_rsi > 35:
                signal = ">>> Buy: RSI increased by 16% or more, and current RSI > 35 "

		
        # Print results
        print(f"3.RSI: {current_rsi:.2f}, RSI Change: {rsi_change:.2f}%" if previous_rsi is not None else "  RSI Change: N/A")
        
        if rsi_change is None:  
            print("rsi_change none")#print(f"3.RSI: {current_rsi:.2f}, RSI Change: {rsi_change:.2f}%" if previous_rsi is not None else "  RSI Change: N/A")  050425 fix
        elif rsi_change <= -16 and current_rsi < 80:
            print(f"Signal: {signal} ")
        elif rsi_change >= 16 and current_rsi > 35:
            print(f"Signal: {signal} ")
        else:
            print(f"Signal: {signal}")
        #print()
        print(f"")
            
    #exit()

    # Restore stdout
    sys.stdout = sys.__stdout__

    # Send the captured results via telegram
    email_body = output.getvalue()

    # Validate and load Telegram configuration
    validate_telegram_config()
    bot_token = TELEGRAM_BOT_TOKEN
    chat_id = TELEGRAM_CHAT_ID

    # Send a message to Telegram
    message = f"{ticker} Analysis Results: {email_body}"
    response = requests.get(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        params={"chat_id": chat_id, "text": message},
    )

    if response.status_code == 200:
        print("Results sent to Telegram successfully!")
    else:
        print(f"Failed to send to Telegram: {response.status_code}")




    '''


    last_date, last_change = data2['Daily Change %'].index[-1], data2['Daily Change %'].iloc[-1]
    print(f"### Price Change Percentage: last 5 minutes")
    print(f"{last_date.date()}: {last_change:.2f}%")

    last_date_30m, last_change_30m = data2['Daily Change %'].index[-1], data2['Daily Change %'].iloc[-7]
    print(f"Price Change Percentage: last 30 minutes")
    print(f"{last_date_30m.date()}: {last_change_30m:.2f}%")

    last_date_60m, last_change_60m = data2['Daily Change %'].index[-1], data2['Daily Change %'].iloc[-13]
    print(f"Price Change Percentage: last 60 minutes")
    print(f"{last_date_60m.date()}: {last_change_60m:.2f}%")

from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    validate_telegram_config,
)
    '''
