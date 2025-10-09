时间 BeginPeriod(1) + 多段 Spin → 1 μs 级
Windows 默认时钟粒度 15.6 ms；先把全局粒度降到 1 ms，再分段 Spin：
```
import ctypes, time
winmm = ctypes.windll.winmm
winmm.timeBeginPeriod(1)          # 全局 1 ms 粒度

def us_delay(us):
    target = time.perf_counter() + us * 1e-6
    while time.perf_counter() < target:
        pass

# 5 ms = 5000 μs，误差 ≈ ±5 μs
us_delay(5000)
winmm.timeEndPeriod(1)
```

测试sleep的实际时间波动情况
```
import time, statistics

durations = []
for i in range(100):
    t0 = time.perf_counter()
    time.sleep(0.27)          # 1 ms
    dt = time.perf_counter() - t0
    durations.append(dt * 1000)  # 转成 ms

print(f"样本数: {len(durations)}")
print(f"最小抖动: {min(durations):.3f} ms")
print(f"最大抖动: {max(durations):.3f} ms")
print(f"平均值: {statistics.mean(durations):.3f} ms")
print(f"标准差: {statistics.stdev(durations):.3f} ms")
```
