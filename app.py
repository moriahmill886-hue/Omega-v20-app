import streamlit as st
import pandas as pd
import numpy as np
import ccxt
import time


st.set_page_config(
    page_title="OMEGA V20",
    page_icon="📈",
    layout="wide"
)


st.title("⚡ OMEGA V20")
st.subheader("Crypto Market Intelligence & Trading System")


st.warning(
    "Trading involves risk. No signal or strategy guarantees profits. "
    "Live trading is disabled until explicitly enabled."
)


# ---------------- CONFIGURATION ----------------


st.sidebar.header("Trading Configuration")


exchange_name = st.sidebar.selectbox(
    "Exchange",
    ["binance", "kraken", "bybit"]
)


symbol = st.sidebar.selectbox(
    "Trading Pair",
    ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
)


timeframe = st.sidebar.selectbox(
    "Timeframe",
    ["5m", "15m", "30m", "1h", "4h"]
)


capital = st.sidebar.number_input(
    "Trade Budget (USDT)",
    min_value=10.0,
    max_value=100000.0,
    value=20.0
)


risk_percent = st.sidebar.slider(
    "Maximum planned risk per trade (%)",
    0.5,
    2.0,
    1.0
)


# ---------------- EXCHANGE ----------------


@st.cache_resource
def create_exchange(name):
    exchange_class = getattr(ccxt, name)
    return exchange_class({
        "enableRateLimit": True,
        "timeout": 20000,
        "options": {"defaultType": "spot"}
    })


exchange = create_exchange(exchange_name)


# ---------------- MARKET DATA ----------------


def get_market_data():


    data = exchange.fetch_ohlcv(
        symbol,
        timeframe=timeframe,
        limit=200
    )


    df = pd.DataFrame(
        data,
        columns=[
            "time", "open", "high",
            "low", "close", "volume"
        ]
    )


    df["EMA20"] = df["close"].ewm(
        span=20, adjust=False
    ).mean()


    df["EMA50"] = df["close"].ewm(
        span=50, adjust=False
    ).mean()


    delta = df["close"].diff()


    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)


    avg_gain = gain.ewm(
        alpha=1/14, min_periods=14
    ).mean()


    avg_loss = loss.ewm(
        alpha=1/14, min_periods=14
    ).mean()


    rs = avg_gain / avg_loss.replace(0, np.nan)


    df["RSI"] = 100 - (100 / (1 + rs))


    high_low = df["high"] - df["low"]


    high_close = (
        df["high"] - df["close"].shift()
    ).abs()


    low_close = (
        df["low"] - df["close"].shift()
    ).abs()


    true_range = pd.concat(
        [high_low, high_close, low_close],
        axis=1
    ).max(axis=1)


    df["ATR"] = true_range.rolling(14).mean()


    return df


# ---------------- SIGNAL ENGINE ----------------


def analyze_market(df):


    current = df.iloc[-2]
    previous = df.iloc[-3]


    buy = (
        current["EMA20"] > current["EMA50"]
        and current["RSI"] > 50
        and current["RSI"] < 70
        and previous["EMA20"] <= previous["EMA50"]
    )


    sell = (
        current["EMA20"] < current["EMA50"]
        and current["RSI"] < 50
        and previous["EMA20"] >= previous["EMA50"]
    )


    if buy:
        return "BUY"


    if sell:
        return "SELL"


    return "WAIT"


# ---------------- DASHBOARD ----------------


try:


    with st.spinner("Loading live market data..."):


        df = get_market_data()


    last = df.iloc[-1]
    signal = analyze_market(df)


    st.success("Market data loaded successfully")


    col1, col2, col3, col4 = st.columns(4)


    col1.metric(
        "Current Price",
        f"{last['close']:.4f}"
    )


    col2.metric(
        "RSI",
        f"{last['RSI']:.2f}"
    )


    col3.metric(
        "EMA 20",
        f"{last['EMA20']:.4f}"
    )


    col4.metric(
        "EMA 50",
        f"{last['EMA50']:.4f}"
    )


    st.subheader("Market Analysis")


    if signal == "BUY":
        st.success("BUY SIGNAL — bullish conditions detected")


    elif signal == "SELL":
        st.error("SELL SIGNAL — bearish conditions detected")


    else:
        st.info("WAIT — no confirmed crossover signal")


    st.line_chart(
        df.set_index("time")[["close", "EMA20", "EMA50"]]
    )


    st.subheader("Risk Planning")


    price = float(last["close"])
    atr = float(last["ATR"])


    if np.isfinite(atr) and atr > 0:


        stop_distance = atr * 2


        risk_amount = capital * risk_percent / 100


        amount = risk_amount / stop_distance


        position_value = amount * price


        stop_loss = price - stop_distance


        take_profit = price + stop_distance * 2


        st.write(f"Planned risk budget: {risk_amount:.2f} USDT")


        st.write(f"Estimated position size: {amount:.6f}")


        st.write(f"Estimated position value: {position_value:.2f} USDT")


        st.write(f"Illustrative stop-loss: {stop_loss:.4f}")


        st.write(f"Illustrative take-profit: {take_profit:.4f}")


        st.caption(
            "These levels are calculations only. "
            "They are not exchange orders and cannot guarantee "
            "the actual loss or profit."
        )


    # ---------------- LIVE TRADING ----------------


    st.divider()


    st.subheader("Live Order Execution")


    st.warning(
        "Live market orders can lose money through price movement, "
        "fees, slippage, and execution errors."
    )


    live_enabled = st.checkbox(
        "I understand the risk and want to enable live trading"
    )


    api_key = st.text_input(
        "Exchange API Key",
        type="password"
    )


    api_secret = st.text_input(
        "Exchange API Secret",
        type="password"
    )


    confirmation = st.text_input(
        "Type LIVE to confirm real-money trading"
    )


    if live_enabled and confirmation == "LIVE":


        if api_key and api_secret:


            if st.button("Connect to Exchange"):


                try:


                    live_exchange = getattr(
                        ccxt, exchange_name
                    )({
                        "apiKey": api_key,
                        "secret": api_secret,
                        "enableRateLimit": True,
                        "timeout": 20000,
                        "options": {"defaultType": "spot"}
                    })


                    live_exchange.load_markets()


                    balance = live_exchange.fetch_balance()


                    st.success("Exchange connection successful")


                    st.write(
                        "Available USDT:",
                        balance["free"].get("USDT", 0)
                    )


                    st.session_state.live_exchange = live_exchange


                except Exception as e:


                    st.error(f"Connection failed: {e}")


    if "live_exchange" in st.session_state:


        live_exchange = st.session_state.live_exchange


        st.write("Signal:", signal)


        buy_amount = st.number_input(
            "Buy amount in USDT",
            min_value=10.0,
            value=float(capital)
        )


        sell_amount = st.number_input(
            "Sell amount in base coin",
            min_value=0.0,
            value=0.0
        )


        if st.button("PLACE LIVE BUY"):


            if signal != "BUY":


                st.error("No BUY signal. Order blocked.")


            else:


                try:


                    ticker = live_exchange.fetch_ticker(symbol)


                    live_price = ticker["last"]


                    quantity = buy_amount / live_price


                    quantity = float(
                        live_exchange.amount_to_precision(
                            symbol, quantity
                        )
                    )


                    order = live_exchange.create_market_buy_order(
                        symbol, quantity
                    )


                    st.success("BUY order submitted")


                    st.json(order)


                except Exception as e:


                    st.error(f"Order failed: {e}")


        if st.button("PLACE LIVE SELL"):


            if signal != "SELL":


                st.error("No SELL signal. Order blocked.")


            elif sell_amount <= 0:


                st.error("Enter a valid coin amount.")


            else:


                try:


                    quantity = float(
                        live_exchange.amount_to_precision(
                            symbol, sell_amount
                        )
                    )


                    order = live_exchange.create_market_sell_order(
                        symbol, quantity
                    )


                    st.success("SELL order submitted")


                    st.json(order)


                except Exception as e:


                    st.error(f"Order failed: {e}")


except Exception as e:


    st.error(f"Market data error: {e}")


    st.info(
