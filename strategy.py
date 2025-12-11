import pandas as pd
from typing import Any


class TradingStrategy:
    """
    Trading strategy with dynamic stop loss/take profit and ZLSMA reverse exit logic.
    """
    
    def custom_exit(
        self, pair: str, trade: Any, current_time, current_rate, current_profit, **kwargs
    ):
        # --- 1. 获取当前 candle 实时数据 ---
        current_high = kwargs.get("high")
        current_low = kwargs.get("low")
        if current_high is None or current_low is None:
            return {}

        # --- 2. 获取 dataframe 并定位开仓前 N 根 K 线 ---
        dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe).copy()
        
        # Validate dataframe has enough data
        if dataframe.empty or len(dataframe) < 2:
            return {}
        
        dataframe["date"] = pd.to_datetime(dataframe["date"])

        # 当前最新一根 K 线
        last = dataframe.iloc[-1]
        prev = dataframe.iloc[-2]
        
        # Validate required columns exist
        required_columns = ["ha_close", "zlsma"]
        if not all(col in dataframe.columns for col in required_columns):
            return {}

        # ============================================================
        # ⭐ 先计算动态止盈止损值（在任何退出检查之前）
        # ============================================================
        recent_df = dataframe[dataframe["date"] < trade.open_date_utc].tail(self.lookback_stop)
        if recent_df.empty:
            return {}

        if not trade.is_short:
            stop_loss_price = recent_df["low"].min()
            take_profit_price = (
                trade.open_rate + (trade.open_rate - stop_loss_price) * self.take_profit_multiplier
            )
        else:
            stop_loss_price = recent_df["high"].max()
            take_profit_price = (
                trade.open_rate - (stop_loss_price - trade.open_rate) * self.take_profit_multiplier
            )

        # ============================================================
        # ⭐ 检查 1: 动态止损止盈（优先级最高，最先检查）
        # ============================================================
        if not trade.is_short:
            if current_low <= stop_loss_price:
                return {
                    "exit_tag": "dynamic_sl",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }
            if current_high >= take_profit_price:
                return {
                    "exit_tag": "dynamic_tp",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }
        else:
            if current_high >= stop_loss_price:
                return {
                    "exit_tag": "dynamic_sl",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }
            if current_low <= take_profit_price:
                return {
                    "exit_tag": "dynamic_tp",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }

        # ============================================================
        # ⭐ 检查 2: 反向平仓逻辑（在动态 SL/TP 之后，包含 SL/TP 字段）
        # ============================================================

        # ------------- 多单反向信号：ha_close 跌破 zlsma（空头信号） -------------
        if not trade.is_short:  # 当前持仓是多单
            if (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"]):
                return {
                    "exit_tag": "reverse_exit",
                    "exit_reason": "reverse_exit",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }

        # ------------- 空单反向信号：ha_close 突破 zlsma（多头信号） -------------
        if trade.is_short:  # 当前持仓是空单
            if (last["ha_close"] > last["zlsma"]) and (prev["ha_close"] <= prev["zlsma"]):
                return {
                    "exit_tag": "reverse_exit",
                    "exit_reason": "reverse_exit",
                    "stop_loss": float(stop_loss_price),
                    "take_profit": float(take_profit_price),
                }

        return {}
