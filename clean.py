import pandas as pd

# ========== 文件路径 ==========
bank_info_file = "经纬度.xlsx"
spei_file = "banks_spei_1993_2023_two_locations_2.csv"
output_file = "banks_with_spei_2.csv"

# ========== 1. 读取银行信息，提取年份 ==========
df_banks = pd.read_excel(bank_info_file)
# 假设第一列是 Shortbnm，第二列是 Accper（日期格式如 2007-12-31）
# 提取年份
df_banks['year'] = pd.to_datetime(df_banks['Accper']).dt.year

# 保留需要的列：银行名称、年份（以及其他可能需要的列，如原始经纬度等）
# 这里保留所有列，后续合并时会带上
print("银行信息示例：")
print(df_banks.head())

# ========== 2. 读取 SPEI 结果 ==========
df_spei = pd.read_csv(spei_file)
print("\nSPEI 结果示例：")
print(df_spei.head())

# 检查必要列是否存在
required_cols = ['bank_name', 'location', 'year', 'spei_3year']
for col in required_cols:
    if col not in df_spei.columns:
        raise ValueError(f"SPEI 结果文件中缺少列：{col}")

# ========== 3. 将 SPEI 数据按位置展开为宽格式 ==========
# 每个银行-年份对应一行，包含 loc1 和 loc2 的 spei_3year
df_spei_wide = df_spei.pivot_table(
    index=['bank_name', 'year'],
    columns='location',
    values='spei_3year',
    aggfunc='first'  # 如果存在重复，取第一个值（正常情况下不应重复）
).reset_index()

# 重命名列，使其更清晰
df_spei_wide.columns.name = None  # 去掉列名索引
df_spei_wide.rename(columns={'loc1': 'spei_loc1', 'loc2': 'spei_loc2'}, inplace=True)

print("\nSPEI 宽表示例：")
print(df_spei_wide.head())

# ========== 4. 合并银行信息与 SPEI 数据 ==========
# 按银行名称和年份进行左连接，保留银行信息中的所有行
df_merged = pd.merge(
    df_banks,
    df_spei_wide,
    left_on=['Shortbnm', 'year'],
    right_on=['bank_name', 'year'],
    how='left'
)

# 删除多余的 bank_name 列（如果有）
if 'bank_name' in df_merged.columns:
    df_merged.drop(columns=['bank_name'], inplace=True)

# 调整列顺序，将 spei 列放在后面
cols = [col for col in df_merged.columns if not col.startswith('spei_')] + \
       [col for col in df_merged.columns if col.startswith('spei_')]
df_merged = df_merged[cols]

# ========== 5. 输出结果 ==========
df_merged.to_csv(output_file, index=False, encoding='utf-8-sig')
print(f"\n合并完成，结果已保存至：{output_file}")
print("最终数据预览：")
print(df_merged.head())