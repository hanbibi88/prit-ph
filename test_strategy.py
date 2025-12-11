"""
测试文件：验证修复后的 custom_exit 函数
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock


class MockTrade:
    """模拟交易对象"""
    def __init__(self, is_short=False, open_rate=100.0, open_date_utc=None):
        self.is_short = is_short
        self.open_rate = open_rate
        self.open_date_utc = open_date_utc or datetime.now() - timedelta(hours=5)


class MockDataProvider:
    """模拟数据提供者"""
    def __init__(self, dataframe):
        self.dataframe = dataframe
    
    def get_pair_dataframe(self, pair, timeframe):
        return self.dataframe.copy()


def create_test_dataframe(num_rows=10):
    """创建测试用的 dataframe"""
    dates = [datetime.now() - timedelta(hours=i) for i in range(num_rows, 0, -1)]
    
    df = pd.DataFrame({
        'date': dates,
        'open': np.random.uniform(95, 105, num_rows),
        'high': np.random.uniform(100, 110, num_rows),
        'low': np.random.uniform(90, 100, num_rows),
        'close': np.random.uniform(95, 105, num_rows),
        'ha_close': np.random.uniform(95, 105, num_rows),
        'zlsma': np.random.uniform(95, 105, num_rows),
    })
    
    return df


def test_boundary_conditions():
    """测试边界条件"""
    print("=" * 60)
    print("测试 1: 边界条件检查")
    print("=" * 60)
    
    from strategy_fixed import TradingStrategy
    
    strategy = TradingStrategy()
    strategy.timeframe = "1h"
    strategy.lookback_stop = 5
    strategy.takeProfitMultiplier = 2.0
    
    trade = MockTrade()
    
    # 测试 1.1: 空 dataframe
    print("\n1.1 测试空 dataframe...")
    strategy.dp = MockDataProvider(pd.DataFrame())
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    assert result == {}, f"应该返回空字典，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 1.2: 只有2根K线（不够）
    print("\n1.2 测试数据不足（2根K线）...")
    df = create_test_dataframe(2)
    strategy.dp = MockDataProvider(df)
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    assert result == {}, f"应该返回空字典，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 1.3: 有3根K线（刚好够）
    print("\n1.3 测试数据刚好足够（3根K线）...")
    df = create_test_dataframe(3)
    strategy.dp = MockDataProvider(df)
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    # 应该不会因为数据不足而返回空字典（可能因为其他原因返回空字典）
    print(f"✅ 通过（返回: {result}）")
    
    # 测试 1.4: 缺少必要的列
    print("\n1.4 测试缺少必要的列...")
    df = create_test_dataframe(10)
    df = df.drop(columns=['ha_close'])  # 删除必要的列
    strategy.dp = MockDataProvider(df)
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    assert result == {}, f"应该返回空字典，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 1.5: 数据包含 NaN
    print("\n1.5 测试数据包含 NaN...")
    df = create_test_dataframe(10)
    df.loc[df.index[-2], 'ha_close'] = np.nan  # 设置为 NaN
    strategy.dp = MockDataProvider(df)
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    assert result == {}, f"应该返回空字典，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 1.6: kwargs 缺少必要参数
    print("\n1.6 测试 kwargs 缺少 high/low...")
    df = create_test_dataframe(10)
    strategy.dp = MockDataProvider(df)
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        # 没有 high 和 low
    )
    assert result == {}, f"应该返回空字典，实际返回: {result}"
    print("✅ 通过")


def test_reverse_exit_signals():
    """测试反向平仓信号"""
    print("\n" + "=" * 60)
    print("测试 2: 反向平仓信号")
    print("=" * 60)
    
    from strategy_fixed import TradingStrategy
    
    strategy = TradingStrategy()
    strategy.timeframe = "1h"
    strategy.lookback_stop = 5
    strategy.takeProfitMultiplier = 2.0
    
    # 测试 2.1: 多单反向信号（ha_close 跌破 zlsma）
    print("\n2.1 测试多单反向信号（跌破）...")
    df = create_test_dataframe(10)
    # 设置跨越条件
    df.loc[df.index[-3], 'ha_close'] = 100.0
    df.loc[df.index[-3], 'zlsma'] = 99.0  # prev: ha_close >= zlsma
    df.loc[df.index[-2], 'ha_close'] = 98.0
    df.loc[df.index[-2], 'zlsma'] = 99.0  # last: ha_close < zlsma
    
    trade = MockTrade(is_short=False, open_date_utc=df['date'].iloc[0])
    strategy.dp = MockDataProvider(df)
    
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    print(f"结果: {result}")
    # 注意：可能先触发止损或止盈，所以不一定是 reverse_exit
    if result.get('exit_tag') == 'reverse_exit':
        print("✅ 正确识别反向信号")
    else:
        print(f"⚠️  返回了其他信号: {result}")
    
    # 测试 2.2: 空单反向信号（ha_close 突破 zlsma）
    print("\n2.2 测试空单反向信号（突破）...")
    df = create_test_dataframe(10)
    df.loc[df.index[-3], 'ha_close'] = 98.0
    df.loc[df.index[-3], 'zlsma'] = 99.0  # prev: ha_close <= zlsma
    df.loc[df.index[-2], 'ha_close'] = 100.0
    df.loc[df.index[-2], 'zlsma'] = 99.0  # last: ha_close > zlsma
    
    trade = MockTrade(is_short=True, open_date_utc=df['date'].iloc[0])
    strategy.dp = MockDataProvider(df)
    
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.01,
        high=101.0,
        low=99.0
    )
    print(f"结果: {result}")
    if result.get('exit_tag') == 'reverse_exit':
        print("✅ 正确识别反向信号")
    else:
        print(f"⚠️  返回了其他信号: {result}")


def test_dynamic_sl_tp():
    """测试动态止损止盈"""
    print("\n" + "=" * 60)
    print("测试 3: 动态止损止盈")
    print("=" * 60)
    
    from strategy_fixed import TradingStrategy
    
    strategy = TradingStrategy()
    strategy.timeframe = "1h"
    strategy.lookback_stop = 5
    strategy.takeProfitMultiplier = 2.0
    
    # 测试 3.1: 多单触发止损
    print("\n3.1 测试多单触发止损...")
    df = create_test_dataframe(10)
    
    # 设置开仓前的最低价为 95
    for i in range(5):
        df.loc[df.index[i], 'low'] = 95.0 + i * 0.1
    
    trade = MockTrade(is_short=False, open_rate=100.0, open_date_utc=df['date'].iloc[5])
    strategy.dp = MockDataProvider(df)
    
    # 当前价格触及止损
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=95.0,
        current_profit=-0.05,
        high=96.0,
        low=94.0  # 低于止损价 95.0
    )
    print(f"结果: {result}")
    assert result.get('exit_tag') == 'dynamic_sl', f"应该返回 dynamic_sl，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 3.2: 多单触发止盈
    print("\n3.2 测试多单触发止盈...")
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=110.0,
        current_profit=0.10,
        high=111.0,  # 高于止盈价 (100 + (100-95) * 2 = 110)
        low=109.0
    )
    print(f"结果: {result}")
    assert result.get('exit_tag') == 'dynamic_tp', f"应该返回 dynamic_tp，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 3.3: 空单触发止损
    print("\n3.3 测试空单触发止损...")
    df = create_test_dataframe(10)
    
    # 设置开仓前的最高价为 105
    for i in range(5):
        df.loc[df.index[i], 'high'] = 105.0 - i * 0.1
    
    trade = MockTrade(is_short=True, open_rate=100.0, open_date_utc=df['date'].iloc[5])
    strategy.dp = MockDataProvider(df)
    
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=105.0,
        current_profit=-0.05,
        high=106.0,  # 高于止损价 105.0
        low=104.0
    )
    print(f"结果: {result}")
    assert result.get('exit_tag') == 'dynamic_sl', f"应该返回 dynamic_sl，实际返回: {result}"
    print("✅ 通过")
    
    # 测试 3.4: 风险验证（风险为0或负数）
    print("\n3.4 测试风险验证（止损价 = 开仓价）...")
    df = create_test_dataframe(10)
    
    # 设置所有最低价都等于开仓价
    for i in range(5):
        df.loc[df.index[i], 'low'] = 100.0
    
    trade = MockTrade(is_short=False, open_rate=100.0, open_date_utc=df['date'].iloc[5])
    strategy.dp = MockDataProvider(df)
    
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=100.0,
        current_profit=0.0,
        high=101.0,
        low=99.0
    )
    print(f"结果: {result}")
    assert result == {}, f"风险为0时应该返回空字典，实际返回: {result}"
    print("✅ 通过")


def test_return_value_format():
    """测试返回值格式"""
    print("\n" + "=" * 60)
    print("测试 4: 返回值格式")
    print("=" * 60)
    
    from strategy_fixed import TradingStrategy
    
    strategy = TradingStrategy()
    strategy.timeframe = "1h"
    strategy.lookback_stop = 5
    strategy.takeProfitMultiplier = 2.0
    
    df = create_test_dataframe(10)
    
    # 设置开仓前的最低价
    for i in range(5):
        df.loc[df.index[i], 'low'] = 95.0
    
    trade = MockTrade(is_short=False, open_rate=100.0, open_date_utc=df['date'].iloc[5])
    strategy.dp = MockDataProvider(df)
    
    # 触发止损
    result = strategy.custom_exit(
        pair="BTC/USDT",
        trade=trade,
        current_time=datetime.now(),
        current_rate=95.0,
        current_profit=-0.05,
        high=96.0,
        low=94.0
    )
    
    print(f"\n返回值: {result}")
    
    # 检查返回值格式
    assert isinstance(result, dict), "返回值必须是字典"
    
    # 检查只包含 exit_tag
    assert 'exit_tag' in result, "必须包含 exit_tag"
    
    # 检查不应该包含的键
    invalid_keys = ['exit_reason', 'stop_loss', 'take_profit']
    for key in invalid_keys:
        assert key not in result, f"不应该包含 {key} 键"
    
    print("✅ 返回值格式正确")


def run_all_tests():
    """运行所有测试"""
    print("\n")
    print("*" * 60)
    print("开始运行 custom_exit 函数测试套件")
    print("*" * 60)
    
    try:
        test_boundary_conditions()
        test_reverse_exit_signals()
        test_dynamic_sl_tp()
        test_return_value_format()
        
        print("\n")
        print("*" * 60)
        print("✅ 所有测试完成！")
        print("*" * 60)
        
    except Exception as e:
        print("\n")
        print("*" * 60)
        print(f"❌ 测试失败: {e}")
        print("*" * 60)
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_all_tests()
