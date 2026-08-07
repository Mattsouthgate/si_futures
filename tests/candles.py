"""OHLC fixture builders, empirically verified to trigger TA-Lib patterns"""

import pandas as pd


def make_df(candles):
    return pd.DataFrame(candles, columns=['Open', 'High', 'Low', 'Close'])


def downtrend(n=12):
    return [(31.0 - 0.15 * i, 31.02 - 0.15 * i, 30.82 - 0.15 * i, 30.85 - 0.15 * i)
            for i in range(n)]


def uptrend(n=12):
    return [(30.0 + 0.15 * i, 30.18 + 0.15 * i, 29.98 + 0.15 * i, 30.15 + 0.15 * i)
            for i in range(n)]


def hammer_df():
    """Downtrend ending in a hammer: tiny body, long lower shadow"""
    down = downtrend()
    low = down[-1][2]
    return make_df(down + [(low - 0.02, low - 0.015, low - 0.52, low - 0.005)])


def shooting_star_df():
    """Uptrend ending in a shooting star: tiny body, long upper shadow"""
    up = uptrend()
    high = up[-1][1]
    return make_df(up + [(high + 0.005, high + 0.505, high + 0.0, high + 0.02)])


def bullish_engulfing_df():
    """Downtrend, a red candle, then a green body engulfing it"""
    down = downtrend()
    return make_df(down + [(29.80, 29.82, 29.60, 29.62),
                           (29.55, 30.05, 29.53, 30.00)])


def bearish_engulfing_df():
    """Uptrend, a green candle, then a red body engulfing it"""
    up = uptrend()
    return make_df(up + [(31.20, 31.42, 31.18, 31.40),
                         (31.48, 31.50, 31.05, 31.10)])


def flat_df(n=15):
    """Featureless candles that should trigger no pattern"""
    return make_df([(30.0, 30.1, 29.9, 30.05)] * n)
