# 修复前后代码对比

本文档展示了 `custom_exit` 函数修复前后的主要变化。

---

## 修复 1: 数据时序错误

### ❌ 修复前（错误）
```python
# 当前最新一根 K 线
last = dataframe.iloc[-1]  # ⚠️ 这是未完成的K线，数据会持续变化
prev = dataframe.iloc[-2]
```

**问题**: `iloc[-1]` 是当前未完成的K线，在实时交易中会持续更新，导致信号不稳定。

### ✅ 修复后（正确）
```python
# 边界检查：确保有足够的数据
if len(dataframe) < 3:
    return {}

# 使用已完成的 K 线
last = dataframe.iloc[-2]  # 最后一根已完成的K线
prev = dataframe.iloc[-3]  # 前一根已完成的K线
```

**改进**: 使用已完成的K线，确保数据稳定可靠。

---

## 修复 2: 添加边界检查

### ❌ 修复前（缺少检查）
```python
dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe).copy()
dataframe["date"] = pd.to_datetime(dataframe["date"])

# 当前最新一根 K 线
last = dataframe.iloc[-1]  # ⚠️ 如果 dataframe 为空会崩溃
prev = dataframe.iloc[-2]  # ⚠️ 如果只有1根K线会崩溃
```

### ✅ 修复后（有完整检查）
```python
dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe)

# 边界检查：确保有足够的数据
if len(dataframe) < 3:
    return {}

dataframe["date"] = pd.to_datetime(dataframe["date"])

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
```

**改进**: 
- 检查数据量是否足够
- 检查必要的列是否存在
- 检查数据是否为 NaN
- 移除不必要的 `.copy()`

---

## 修复 3: 返回值格式规范化

### ❌ 修复前（不规范）
```python
if (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"]):
    return {
        "exit_tag": "reverse_exit",
        "exit_reason": "reverse_exit",  # ⚠️ 不需要的键
    }
```

### ✅ 修复后（符合规范）
```python
if self._check_zlsma_cross_down(last, prev):
    return {"exit_tag": "reverse_exit"}
```

**改进**: 
- 移除不必要的 `exit_reason` 键
- 提取逻辑到辅助函数，提高可读性

---

## 修复 4: 调整逻辑优先级

### ❌ 修复前（可能不安全）
```python
# ⭐ 反向平仓逻辑（先执行）
if not trade.is_short:
    if (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"]):
        return {"exit_tag": "reverse_exit"}  # ⚠️ 即使应该止损也会执行反向平仓

# ... 后面才检查止损
if not trade.is_short:
    if current_low <= stop_loss_price:
        return {"exit_tag": "dynamic_sl"}
```

**问题**: 反向信号优先于止损，可能在应该止损保护资金时选择反向平仓。

### ✅ 修复后（更安全）
```python
# ⭐ 动态止损止盈逻辑（优先检查以保护资金）
if not trade.is_short:
    if current_low <= stop_loss_price:
        return {"exit_tag": "dynamic_sl"}  # 优先执行止损
    if current_high >= take_profit_price:
        return {"exit_tag": "dynamic_tp"}

# ⭐ 反向平仓逻辑（在止损止盈之后检查）
if not trade.is_short:
    if self._check_zlsma_cross_down(last, prev):
        return {"exit_tag": "reverse_exit"}
```

**改进**: 
- 止损逻辑优先执行，保护资金
- 反向信号作为次要退出条件

---

## 修复 5: 动态止损止盈返回值

### ❌ 修复前（返回值冗余）
```python
if current_low <= stop_loss_price:
    return {
        "exit_tag": "dynamic_sl",
        "stop_loss": float(stop_loss_price),      # ⚠️ 在 custom_exit 中可能无效
        "take_profit": float(take_profit_price),  # ⚠️ 触发止损时不需要止盈价格
    }
```

**问题**: 
- `custom_exit` 返回 `stop_loss` 和 `take_profit` 通常不被框架支持
- 触发止损时返回止盈价格是多余的

### ✅ 修复后（简洁有效）
```python
if current_low <= stop_loss_price:
    return {"exit_tag": "dynamic_sl"}

if current_high >= take_profit_price:
    return {"exit_tag": "dynamic_tp"}
```

**改进**: 
- 只返回 `exit_tag`，符合框架规范
- 分开检查止损和止盈，逻辑更清晰

**注意**: 如果需要动态修改止损止盈价格，应该使用 `custom_stoploss()` 回调函数。

---

## 修复 6: 风险计算验证

### ❌ 修复前（缺少验证）
```python
if not trade.is_short:
    stop_loss_price = recent_df["low"].min()
    take_profit_price = (
        trade.open_rate + (trade.open_rate - stop_loss_price) * self.takeProfitMultiplier
    )  # ⚠️ 如果 stop_loss_price == open_rate，止盈价格等于开仓价
```

**问题**: 
- 没有验证风险是否合理
- 可能出现止损价格高于开仓价（异常情况）
- 可能导致止盈价格等于或低于开仓价

### ✅ 修复后（有验证）
```python
if not trade.is_short:
    stop_loss_price = recent_df["low"].min()
    risk = trade.open_rate - stop_loss_price
    
    # 验证风险是否合理（必须为正值且不能太小）
    if risk <= 0 or risk < trade.open_rate * 0.001:  # 最小0.1%的风险
        return {}  # 风险不合理，不设置止盈止损
    
    take_profit_price = trade.open_rate + risk * self.takeProfitMultiplier
```

**改进**: 
- 计算并验证风险值
- 确保风险为正值
- 设置最小风险阈值（0.1%）
- 异常情况下返回空字典，不设置止盈止损

---

## 修复 7: 代码可读性改进

### ❌ 修复前（重复逻辑）
```python
# 多单反向信号
if not trade.is_short:
    if (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"]):
        return {"exit_tag": "reverse_exit"}

# 空单反向信号
if trade.is_short:
    if (last["ha_close"] > last["zlsma"]) and (prev["ha_close"] <= prev["zlsma"]):
        return {"exit_tag": "reverse_exit"}
```

### ✅ 修复后（提取为辅助函数）
```python
# 多单反向信号
if not trade.is_short:
    if self._check_zlsma_cross_down(last, prev):
        return {"exit_tag": "reverse_exit"}

# 空单反向信号
if trade.is_short:
    if self._check_zlsma_cross_up(last, prev):
        return {"exit_tag": "reverse_exit"}

# 辅助函数
def _check_zlsma_cross_down(self, last, prev):
    """检查 ha_close 是否跌破 zlsma"""
    return (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"])

def _check_zlsma_cross_up(self, last, prev):
    """检查 ha_close 是否突破 zlsma"""
    return (last["ha_close"] > last["zlsma"]) and (prev["ha_close"] <= prev["zlsma"])
```

**改进**: 
- 提取重复逻辑为辅助函数
- 添加文档字符串
- 提高代码可读性和可维护性

---

## 修复 8: recent_df 数据量检查

### ❌ 修复前（检查不完整）
```python
recent_df = dataframe[dataframe["date"] < trade.open_date_utc].tail(self.lookback_stop)
if recent_df.empty:
    return {}  # ⚠️ 只检查是否为空，但不检查数据量是否足够

if not trade.is_short:
    stop_loss_price = recent_df["low"].min()  # ⚠️ 如果只有1条数据，可能不够准确
```

### ✅ 修复后（检查更完整）
```python
recent_df = dataframe[dataframe["date"] < trade.open_date_utc].tail(self.lookback_stop)

# 确保有足够的历史数据
if len(recent_df) < 1:
    return {}

# 可选：如果需要更严格的检查
# if len(recent_df) < min(3, self.lookback_stop):
#     return {}  # 确保至少有3条数据或达到 lookback_stop 的要求
```

**改进**: 
- 使用 `len()` 代替 `empty` 属性
- 可以添加更严格的数据量要求

---

## 总结

修复后的代码主要改进：

1. ✅ **数据稳定性**: 使用已完成的K线
2. ✅ **健壮性**: 添加全面的边界检查
3. ✅ **规范性**: 符合框架的返回值规范
4. ✅ **安全性**: 优先执行止损保护资金
5. ✅ **准确性**: 验证风险计算的合理性
6. ✅ **可读性**: 提取辅助函数，添加注释
7. ✅ **性能**: 移除不必要的数据复制

这些改进显著提高了策略的稳定性、安全性和可维护性。
