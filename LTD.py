from noaa import NOAA
import pandas as pd

# 初始化 NOAA 工具类
app = NOAA()

# --------------------------
# 步骤 1：获取 1993 年全年数据
# --------------------------
station_id = '58424099999'
df_1993 = app.fetch_station_data(
    station_id=station_id,
    start_date='1993-01-01',  # 明确起始日期为 1993 年 1 月 1 日
    end_date='1993-12-31'  # 明确结束日期为 1993 年 12 月 31 日
)

# 检查数据获取情况
print(f"1993 年数据共 {len(df_1993)} 条")
if not df_1993.empty:
    print("前 5 行数据：")
    print(df_1993.head())
else:
    print("未获取到 1993 年有效数据，请检查站点 ID 或数据库内容")
    # 若数据为空，后续计算无法进行，可根据实际需求决定是否终止程序
    # exit()

# --------------------------
# 步骤 2：计算极端低温天数
# --------------------------
# 极端低温阈值（题目给定）
extreme_low_temp_threshold = 39.2

# 确保 'TEMP' 列存在且为数值类型（若数据有异常，可提前清洗）
if 'TEMP' not in df_1993.columns:
    print("数据中缺少 'TEMP' 列，无法计算极端低温天数")
else:
    # 筛选出日平均气温 < 阈值的记录
    extreme_low_days = df_1993[df_1993['TEMP'] < extreme_low_temp_threshold]

    # 统计极端低温天数
    count = len(extreme_low_days)
    print(f"站点 {station_id} 1993 年极端低温天数（日平均气温 < {extreme_low_temp_threshold}）：{count} 天")

    # 可选：将极端低温日期数据保存，方便后续分析
    extreme_low_days.to_csv('58424099999_1993_extreme_low_days.csv', index=False)