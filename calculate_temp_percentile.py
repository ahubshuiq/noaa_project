import pandas as pd

# 读取CSV文件
# 替换为你的CSV文件实际路径
file_path = "58424099999_1973-1992.csv"
df = pd.read_csv(file_path)

# 检查数据是否读取成功
print(f"数据共 {len(df)} 行，包含的列：{df.columns.tolist()}")

# 提取日平均气温列（TEMP）
# 注意：需确保CSV中气温列的表头为'TEMP'（与你的数据一致）
temp_data = df['TEMP']

# 计算第10百分位数（极端低温阈值T_i^10）
# interpolation='lower'表示当百分位数位于两个数据点之间时，取较小的值
t_i_10 = temp_data.quantile(0.10, interpolation='lower')

print(f"日平均气温的第10百分位数（T_i^10）为：{t_i_10}")
