import pandas as pd
import numpy as np
import yfinance as yf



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







def calculate_supertrend(data, period=7, multiplier=3):
    """
    Calculate the Supertrend indicator.

    Args:
        data (pd.DataFrame): DataFrame with columns ['High', 'Low', 'Close'].
        period (int): The lookback period for ATR calculation.
        multiplier (float): Multiplier for ATR to calculate bands.

    Returns:
        pd.DataFrame: Original DataFrame with Supertrend and signals.
    """
    # Calculate True Range (TR)
    high_low = data['High'] - data['Low']
    high_close = np.abs(data['High'] - data['Close'].shift(1))
    low_close = np.abs(data['Low'] - data['Close'].shift(1))
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)

    # Calculate ATR
    atr = tr.rolling(window=period, min_periods=1).mean()

    # Calculate Upper and Lower Bands
    hl2 = (data['High'] + data['Low']) / 2
    upper_band = hl2 + (multiplier * atr)
    lower_band = hl2 - (multiplier * atr)

    # Initialize Supertrend column
    supertrend = [True] * len(data)

    # Supertrend calculation
    for i in range(1, len(data)):
        if data['Close'].iloc[i] > upper_band.iloc[i - 1]:
            supertrend[i] = True
        elif data['Close'].iloc[i] < lower_band.iloc[i - 1]:
            supertrend[i] = False
        else:
            supertrend[i] = supertrend[i - 1]

        # Finalize the band based on the trend direction
        if supertrend[i]:
            lower_band.iloc[i] = max(lower_band.iloc[i], lower_band.iloc[i - 1])
        else:
            upper_band.iloc[i] = min(upper_band.iloc[i], upper_band.iloc[i - 1])

    # Assign the results to the DataFrame
    data['Supertrend'] = pd.Series(supertrend, index=data.index)
    data['Upper Band'] = upper_band
    data['Lower Band'] = lower_band

    # Generate buy/sell signals
    data['Signal'] = np.where(data['Supertrend'], 'Buy', 'Sell')

    return data



if __name__ == "__main__":
    # Fetch data for SPY (S&P 500 ETF)
    ticker = "SPY"
    data = yf.download(ticker, period="1mo", interval="1d")



    # Capture the printed output, ver5
    output = io.StringIO()
    sys.stdout = output


    # Flatten multi-level columns if present
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [' '.join(col).strip() for col in data.columns]

    # Remove ticker suffix from column names
    data.columns = [col.replace(f" {ticker}", "") if isinstance(col, str) else col for col in data.columns]

    # Ensure required columns are present
    required_columns = {'High', 'Low', 'Close'}
    if not required_columns.issubset(data.columns):
        print(f"Missing required columns. Available columns: {list(data.columns)}")
    else:
        # Calculate Supertrend
        data = calculate_supertrend(data, period=7, multiplier=1.6)     ### multiplier 1.6 might be ok for now if testing it with 1y SPY data

        # Display the last few rows with Supertrend and signals
        ## print(data[['Close', 'Supertrend', 'Signal', 'Upper Band', 'Lower Band']].tail())

        # Save the output to a CSV file for further analysis
        data.to_csv("spy_supertrend.csv")
        ## print("Supertrend data has been saved to 'spy_supertrend.csv'.")


        # Print today's Supertrend result
        today_data = data.iloc[-1]
        print("\nToday's SPY Supertrend:")
        print(today_data[['Close', 'Signal', 'Upper Band', 'Lower Band']])










        # Restore stdout
        sys.stdout = sys.__stdout__


        # Send the captured results via telegram
        email_body = output.getvalue()

        # Validate and load Telegram configuration
        validate_telegram_config()
        bot_token = TELEGRAM_BOT_TOKEN
        chat_id = TELEGRAM_CHAT_ID


        # Send a message to Telegram
        message = f"SuperTrend: {email_body}"
        response = requests.get(
                    f"https://api.telegram.org/bot{bot_token}/sendMessage",
                    params={"chat_id": chat_id, "text": message},
                )

        if response.status_code == 200:
            print("Results sent to Telegram successfully!")
        else:
            print(f"Failed to send to Telegram: {response.status_code}")
