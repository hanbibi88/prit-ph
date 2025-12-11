import pandas as pd
from typing import Any


class TradingStrategy:
    """
    Trading strategy with dynamic stop loss/take profit and ZLSMA reverse exit logic.
    
    This is the FIXED version addressing all issues found in code review.
    """

    def custom_exit(
        self, pair: str, trade: Any, current_time, current_rate, current_profit, **kwargs
    ):
        """
        Custom exit logic with:
        1. Dynamic stop loss/take profit based on recent price action
        2. Reverse exit signals based on ZLSMA crossover
        
        Fixed issues:
        - Uses completed candles instead of incomplete current candle
        - Added comprehensive boundary checks
        - Fixed return value format to comply with framework standards
        - Improved logic priority (stop loss checked first for capital protection)
        - Added validation for risk calculation
        """
        # --- 1. 获取当前 candle 实时数据 ---
        current_high = kwargs.get("high")
        current_low = kwargs.get("low")
        if current_high is None or current_low is None:
            return {}

        # --- 2. 获取 dataframe ---
        dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe)
        
        # 边界检查：确保有足够的数据（至少需要3根K线）
        if len(dataframe) < 3:
            return {}
        
        dataframe["date"] = pd.to_datetime(dataframe["date"])

        # 使用已完成的 K 线（避免使用未完成的最新K线）
        # iloc[-1] 是当前未完成的K线，会持续变化
        # iloc[-2] 是最后一根已完成的K线
        last = dataframe.iloc[-2]
        prev = dataframe.iloc[-3]
        
        # 检查必要的列是否存在
        required_cols = ["ha_close", "zlsma", "low", "high"]
        if not all(col in dataframe.columns for col in required_cols):
            return {}
        
        # 检查数据有效性（避免 NaN 值）
        if pd.isna(last["ha_close"]) or pd.isna(last["zlsma"]) or \
           pd.isna(prev["ha_close"]) or pd.isna(prev["zlsma"]):
            return {}

        # ============================================================
        # ⭐ 动态止损止盈逻辑（优先检查以保护资金）
        # ============================================================
        
        # 获取开仓前 N 根 K 线
        recent_df = dataframe[dataframe["date"] < trade.open_date_utc].tail(self.lookback_stop)
        
        # 确保有足够的历史数据
        if len(recent_df) < 1:
            return {}

        if not trade.is_short:
            # 多单：止损为最低点，止盈根据风险倍数计算
            stop_loss_price = recent_df["low"].min()
            risk = trade.open_rate - stop_loss_price
            
            # 验证风险是否合理（必须为正值且不能太小）
            if risk <= 0 or risk < trade.open_rate * 0.001:  # 最小0.1%的风险
                return {}
            
            take_profit_price = trade.open_rate + risk * self.takeProfitMultiplier
            
            # 检查是否触发止损
            if current_low <= stop_loss_price:
                return {"exit_tag": "dynamic_sl"}
            
            # 检查是否触发止盈
            if current_high >= take_profit_price:
                return {"exit_tag": "dynamic_tp"}
        else:
            # 空单：止损为最高点，止盈根据风险倍数计算
            stop_loss_price = recent_df["high"].max()
            risk = stop_loss_price - trade.open_rate
            
            # 验证风险是否合理
            if risk <= 0 or risk < trade.open_rate * 0.001:
                return {}
            
            take_profit_price = trade.open_rate - risk * self.takeProfitMultiplier
            
            # 检查是否触发止损
            if current_high >= stop_loss_price:
                return {"exit_tag": "dynamic_sl"}
            
            # 检查是否触发止盈
            if current_low <= take_profit_price:
                return {"exit_tag": "dynamic_tp"}

        # ============================================================
        # ⭐ 反向平仓逻辑（在止损止盈之后检查）
        # ============================================================

        # 多单反向信号：ha_close 跌破 zlsma（空头信号）
        if not trade.is_short:
            if self._check_zlsma_cross_down(last, prev):
                return {"exit_tag": "reverse_exit"}

        # 空单反向信号：ha_close 突破 zlsma（多头信号）
        if trade.is_short:
            if self._check_zlsma_cross_up(last, prev):
                return {"exit_tag": "reverse_exit"}

        return {}

    def _check_zlsma_cross_down(self, last, prev):
        """
        检查 ha_close 是否跌破 zlsma
        
        Args:
            last: 最新的已完成K线
            prev: 前一根已完成K线
            
        Returns:
            bool: True if cross down occurred
        """
        return (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"])

    def _check_zlsma_cross_up(self, last, prev):
        """
        检查 ha_close 是否突破 zlsma
        
        Args:
            last: 最新的已完成K线
            prev: 前一根已完成K线
            
        Returns:
            bool: True if cross up occurred
        """
        return (last["ha_close"] > last["zlsma"]) and (prev["ha_close"] <= prev["zlsma"])
