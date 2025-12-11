# 问题修复检查清单

## 🔴 严重问题（必须立即修复）

### ✅ 问题 1: 数据时序错误
- [ ] 将 `last = dataframe.iloc[-1]` 改为 `last = dataframe.iloc[-2]`
- [ ] 将 `prev = dataframe.iloc[-2]` 改为 `prev = dataframe.iloc[-3]`
- [ ] 在使用 iloc 前添加 `if len(dataframe) < 3: return {}`

**代码位置**: 第 15-16 行

**修复示例**:
```python
# 修复前
last = dataframe.iloc[-1]
prev = dataframe.iloc[-2]

# 修复后
if len(dataframe) < 3:
    return {}
last = dataframe.iloc[-2]
prev = dataframe.iloc[-3]
```

---

### ✅ 问题 2: 缺少边界检查
- [ ] 添加 dataframe 长度检查
- [ ] 添加必要列存在性检查
- [ ] 添加 NaN 值检查
- [ ] 添加 recent_df 数据量检查

**代码位置**: 函数开始和多处

**修复示例**:
```python
# 在 iloc 操作前
if len(dataframe) < 3:
    return {}

# 检查必要的列
required_cols = ["ha_close", "zlsma", "low", "high"]
if not all(col in dataframe.columns for col in required_cols):
    return {}

# 检查 NaN 值
if pd.isna(last["ha_close"]) or pd.isna(last["zlsma"]) or \
   pd.isna(prev["ha_close"]) or pd.isna(prev["zlsma"]):
    return {}

# 检查 recent_df
if len(recent_df) < 1:
    return {}
```

---

### ✅ 问题 3: 返回值不规范
- [ ] 删除所有返回字典中的 `"exit_reason"` 键
- [ ] 删除所有返回字典中的 `"stop_loss"` 键
- [ ] 删除所有返回字典中的 `"take_profit"` 键
- [ ] 只保留 `"exit_tag"` 键

**代码位置**: 第 24-27, 32-35, 56-60, 62-66, 73-77, 79-83 行

**修复示例**:
```python
# 修复前
return {
    "exit_tag": "reverse_exit",
    "exit_reason": "reverse_exit",  # ❌ 删除
}

# 修复后
return {"exit_tag": "reverse_exit"}

# 修复前
return {
    "exit_tag": "dynamic_sl",
    "stop_loss": float(stop_loss_price),      # ❌ 删除
    "take_profit": float(take_profit_price),  # ❌ 删除
}

# 修复后
return {"exit_tag": "dynamic_sl"}
```

---

## 🟡 重要问题（应尽快修复）

### ✅ 问题 4: 逻辑优先级不明确
- [ ] 将动态止损止盈逻辑移到反向平仓逻辑之前
- [ ] 确保止损总是优先被检查

**代码位置**: 第 20-35 行（反向平仓）和第 42-83 行（止损止盈）

**修复说明**: 交换两段代码的顺序，先检查止损止盈，再检查反向信号。

---

### ✅ 问题 5: 动态止损止盈返回值冗余
- [ ] 已在问题 3 中修复（删除 stop_loss 和 take_profit 键）

---

### ✅ 问题 6: 风险计算未验证
- [ ] 计算风险值
- [ ] 验证风险是否为正值
- [ ] 验证风险是否大于最小阈值
- [ ] 风险不合理时返回空字典

**代码位置**: 第 45-51 行

**修复示例**:
```python
# 修复前
if not trade.is_short:
    stop_loss_price = recent_df["low"].min()
    take_profit_price = (
        trade.open_rate + (trade.open_rate - stop_loss_price) * self.takeProfitMultiplier
    )

# 修复后
if not trade.is_short:
    stop_loss_price = recent_df["low"].min()
    risk = trade.open_rate - stop_loss_price
    
    # 验证风险
    if risk <= 0 or risk < trade.open_rate * 0.001:
        return {}
    
    take_profit_price = trade.open_rate + risk * self.takeProfitMultiplier
```

---

## 🟢 可选优化（次要问题）

### ✅ 问题 7: 性能优化
- [ ] 移除 `.copy()` 调用（如果不需要修改数据）

**代码位置**: 第 11 行

**修复示例**:
```python
# 修复前
dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe).copy()

# 修复后
dataframe = self.dp.get_pair_dataframe(pair=pair, timeframe=self.timeframe)
```

---

### ✅ 问题 8: 代码可读性
- [ ] 提取 ZLSMA 交叉检查为辅助函数
- [ ] 添加适当的注释和文档字符串

**代码位置**: 第 23, 31 行

**修复示例**:
```python
# 在类中添加辅助方法
def _check_zlsma_cross_down(self, last, prev):
    """检查 ha_close 是否跌破 zlsma"""
    return (last["ha_close"] < last["zlsma"]) and (prev["ha_close"] >= prev["zlsma"])

def _check_zlsma_cross_up(self, last, prev):
    """检查 ha_close 是否突破 zlsma"""
    return (last["ha_close"] > last["zlsma"]) and (prev["ha_close"] <= prev["zlsma"])

# 在 custom_exit 中使用
if not trade.is_short:
    if self._check_zlsma_cross_down(last, prev):
        return {"exit_tag": "reverse_exit"}
```

---

## 📝 修复进度跟踪

- [x] 识别所有问题
- [x] 创建修复方案
- [x] 编写修复后的代码
- [ ] 应用修复到原代码
- [ ] 运行测试验证修复
- [ ] 部署到生产环境

---

## 🎯 快速修复指南

如果时间紧迫，至少修复以下 **3 个严重问题**：

1. **数据时序**: 使用 `iloc[-2]` 和 `iloc[-3]`
2. **边界检查**: 添加 `if len(dataframe) < 3: return {}`
3. **返回值**: 只返回 `{"exit_tag": "..."}`

这 3 个修复可以防止大部分潜在的崩溃和错误决策。

---

## ✅ 验证清单

修复完成后，请验证：

- [ ] 代码可以正常运行不会崩溃
- [ ] 在数据不足时返回空字典
- [ ] 使用已完成的K线数据
- [ ] 返回值只包含 `exit_tag`
- [ ] 止损逻辑优先于反向信号
- [ ] 风险计算有合理性验证
- [ ] 代码通过单元测试
- [ ] 回测结果符合预期

---

## 📚 相关文档

- `CODE_REVIEW.md` - 详细问题分析
- `FIXES_COMPARISON.md` - 修复前后对比
- `strategy_fixed.py` - 完整修复代码
- `test_strategy.py` - 测试套件
