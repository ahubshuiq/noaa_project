import os
import numpy as np
import pandas as pd
from datetime import datetime
from scipy.special import ndtri
from lmoments3 import distr
from noaa import NOAA

# ========== 配置参数 ==========
RADIUS_KM = 100  # 搜索半径（公里）
START_YEAR, END_YEAR = 1993, 2023
SPEI_THRESHOLD = -2.0  # 极端干旱阈值
DATA_CACHE_DIR = "noaa_cache"  # 缓存文件夹
os.makedirs(DATA_CACHE_DIR, exist_ok=True)

app = NOAA()


# ========== 工具函数 ==========
def haversine(lon1, lat1, lon2, lat2):
    """计算两点间球面距离（公里）"""
    R = 6371
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    return R * c


def safe_convert_temp(temp_f):
    """NOAA TEMP 始终为华氏度，直接转换为摄氏度"""
    return (temp_f - 32) * 5 / 9


def safe_convert_prcp(prcp_inch):
    """英寸转毫米（若数值<50认为是英寸）"""
    if prcp_inch < 50:
        return prcp_inch * 25.4
    return prcp_inch


def fetch_station_data_cached(station_id, year):
    """获取某站点某年的数据，优先读缓存"""
    cache_file = os.path.join(DATA_CACHE_DIR, f"{station_id}_{year}.csv")
    if os.path.exists(cache_file):
        return pd.read_csv(cache_file, parse_dates=['DATE'])
    try:
        df = app.fetch_station_data(station_id, f"{year}-01-01", f"{year}-12-31")
        if df is not None and not df.empty:
            df.to_csv(cache_file, index=False)
            return df
        else:
            return None
    except Exception as e:
        print(f"下载站点 {station_id} {year} 失败：{e}")
        return None


def heat_index(temp_c):
    if temp_c <= 0:
        return 0
    return (temp_c / 5) ** 1.514


def calc_pet(temp_c, I, month, year, lat):
    """单月 PET 计算（mm）"""
    year = int(year);
    month = int(month)
    if temp_c <= 0:
        return 0
    a = 6.75e-7 * I ** 3 - 7.71e-5 * I ** 2 + 1.79e-2 * I + 0.49
    pet_unadj = 16 * (10 * temp_c / I) ** a
    # 日照时数调整
    doy = (datetime(year, month, 15) - datetime(year, 1, 1)).days + 1
    decl = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    lat_rad = np.radians(lat)
    cos_omega = -np.tan(lat_rad) * np.tan(decl)
    cos_omega = np.clip(cos_omega, -1, 1)
    omega = np.arccos(cos_omega)
    day_hrs = 24 * omega / np.pi
    days_in_month = (datetime(year, month + 1, 1) - datetime(year, month, 1)).days if month < 12 else 31
    adj_factor = (day_hrs / 12) * (days_in_month / 30)
    return pet_unadj * adj_factor


def fit_loglogistic_pwm(data):
    try:
        params = distr.glo.lmom_fit(data)
        return params
    except Exception as e:
        print(f"拟合失败：{e}，改用 z-score")
        return None


def calc_spei_from_balance(balance_array, target_index=-1):
    """输入水分盈亏数组，返回指定位置值的 SPEI"""
    data = balance_array[~np.isnan(balance_array)]
    if len(data) < 12:
        return np.nan
    params = fit_loglogistic_pwm(data)
    if params is None:
        mean = np.mean(data)
        std = np.std(data, ddof=1)
        if std == 0:
            return 0
        return (data[target_index] - mean) / std
    else:
        cdf_val = distr.glo.cdf(data[target_index], **params)
        cdf_val = np.clip(cdf_val, 1e-10, 1 - 1e-10)
        spei = ndtri(cdf_val)
        return spei


def compute_spei_for_location(lon, lat, bank_name=""):
    """
    对给定经纬度计算 1993-2023 年 SPEI 序列
    返回 DataFrame: ['year', 'spei_3year', 'extreme_drought']
    """
    print(f"\n========== 处理银行: {bank_name} (经度={lon:.4f}, 纬度={lat:.4f}) ==========")

    # ---------- 1. 筛选周边 50 公里内的气象站 ----------
    stations_df = pd.read_csv('stations.csv', dtype={'STATION_ID': str})
    stations_df['STATION_ID'] = stations_df['STATION_ID'].str.replace(r'\.0$', '', regex=True)
    stations_df = stations_df.dropna(subset=['LATITUDE', 'LONGITUDE'])
    stations_df['distance_km'] = stations_df.apply(
        lambda row: haversine(lon, lat, row['LONGITUDE'], row['LATITUDE']),
        axis=1
    )
    near_stations = stations_df[stations_df['distance_km'] <= RADIUS_KM].copy()
    near_stations = near_stations.sort_values('distance_km')

    if len(near_stations) == 0:
        print(f"警告：{bank_name} 周边 {RADIUS_KM} 公里内无气象站，跳过")
        return None

    station_info = near_stations[['STATION_ID', 'LATITUDE', 'LONGITUDE', 'distance_km']].copy()
    station_info['weight'] = 1 / (station_info['distance_km'] ** 2 + 1e-9)

    # ---------- 2. 获取所有站点的日数据 ----------
    all_dates = pd.date_range(f"{START_YEAR}-01-01", f"{END_YEAR}-12-31", freq='D')
    daily_data = {date.date(): {} for date in all_dates}
    any_data = False

    for idx, row in station_info.iterrows():
        sid = row['STATION_ID']
        year_count = 0
        for year in range(START_YEAR, END_YEAR + 1):
            df_year = fetch_station_data_cached(sid, year)
            if df_year is None or df_year.empty:
                continue
            year_count += 1
            any_data = True
            if 'TEMP' not in df_year.columns or 'PRCP' not in df_year.columns:
                continue
            df_year['TEMP_C'] = df_year['TEMP'].apply(safe_convert_temp)
            df_year['PRCP_MM'] = df_year['PRCP'].apply(safe_convert_prcp)
            for _, row_day in df_year.iterrows():
                date_ts = pd.to_datetime(row_day['DATE'])
                date_key = date_ts.date()
                if date_key in daily_data:
                    daily_data[date_key][sid] = {
                        'TEMP_C': row_day['TEMP_C'],
                        'PRCP_MM': row_day['PRCP_MM']
                    }
        print(f"  站点 {sid} 获取 {year_count} 年数据")

    if not any_data:
        print(f"警告：{bank_name} 所有站点均无数据，跳过")
        return None

    # ---------- 3. 反距离权重插值得到目标点日序列 ----------
    target_daily = []
    weights = station_info.set_index('STATION_ID')['weight'].to_dict()
    days_with_data = 0

    for date_ts in all_dates:
        date_key = date_ts.date()
        records = daily_data.get(date_key, {})
        if not records:
            target_daily.append({'DATE': date_ts, 'TEMP_C': np.nan, 'PRCP_MM': np.nan})
            continue
        valid_stations = []
        valid_weights = []
        for sid, rec in records.items():
            if sid in weights and not np.isnan(rec['TEMP_C']) and not np.isnan(rec['PRCP_MM']):
                valid_stations.append(rec)
                valid_weights.append(weights[sid])
        if not valid_stations:
            target_daily.append({'DATE': date_ts, 'TEMP_C': np.nan, 'PRCP_MM': np.nan})
            continue
        days_with_data += 1
        total_weight = sum(valid_weights)
        temp_avg = sum(w * s['TEMP_C'] for w, s in zip(valid_weights, valid_stations)) / total_weight
        prcp_avg = sum(w * s['PRCP_MM'] for w, s in zip(valid_weights, valid_stations)) / total_weight
        target_daily.append({'DATE': date_ts, 'TEMP_C': temp_avg, 'PRCP_MM': prcp_avg})

    print(f"  插值完成：{days_with_data} / {len(all_dates)} 天有有效数据")
    target_df = pd.DataFrame(target_daily)

    # ---------- 4. 计算月降水量、月平均气温 ----------
    target_df['year'] = target_df['DATE'].dt.year
    target_df['month'] = target_df['DATE'].dt.month
    monthly = target_df.groupby(['year', 'month']).agg(
        prcp=('PRCP_MM', 'sum'),
        temp=('TEMP_C', 'mean')
    ).reset_index()

    if monthly['prcp'].isnull().all() or monthly['temp'].isnull().all():
        print(f"警告：{bank_name} 月聚合后数据为空，跳过")
        return None

    # ---------- 5. 计算年热量指数 I 和 PET ----------
    monthly['heat'] = monthly['temp'].apply(heat_index)
    yearly_heat = monthly.groupby('year')['heat'].sum().reset_index()
    yearly_heat.rename(columns={'heat': 'I'}, inplace=True)
    monthly = monthly.merge(yearly_heat, on='year', how='left')

    monthly['pet'] = monthly.apply(
        lambda row: calc_pet(row['temp'], row['I'], row['month'], row['year'], lat),
        axis=1
    )
    monthly['balance'] = monthly['prcp'] - monthly['pet']

    # ---------- 6. 构建月度水分盈亏序列，计算 3 年尺度 SPEI ----------
    monthly = monthly.sort_values(['year', 'month'])
    monthly['ym'] = monthly['year'].astype(str) + '-' + monthly['month'].astype(str).str.zfill(2)
    balance_ts = monthly.set_index('ym')['balance']

    years = range(START_YEAR, END_YEAR + 1)
    spei_list = []
    for year in years:
        needed = [f"{y}-{m:02d}" for y in [year - 2, year - 1, year] for m in range(1, 13)]
        avail = [ym for ym in needed if ym in balance_ts.index]
        if len(avail) < 36:
            spei_list.append({'year': year, 'spei_3year': np.nan, 'extreme_drought': np.nan})
            continue
        bal = balance_ts.loc[avail].values
        spei = calc_spei_from_balance(bal, target_index=-1)
        drought = 1 if spei <= SPEI_THRESHOLD else 0
        spei_list.append({'year': year, 'spei_3year': spei, 'extreme_drought': drought})

    spei_df = pd.DataFrame(spei_list)
    return spei_df


if __name__ == "__main__":
    input_file = "经纬度.xlsx"
    df_banks = pd.read_excel(input_file)
    print("Excel 列名：", df_banks.columns.tolist())

    # 请根据实际列名修改
    bank_name_col = 'Shortbnm'
    lon1_col = '经度1'
    lat1_col = '纬度1'
    lon2_col = '经度2'
    lat2_col = '纬度2'

    location_pairs = [
        ('loc1', lon1_col, lat1_col),
        ('loc2', lon2_col, lat2_col)
    ]

    unique_banks = df_banks.drop_duplicates(subset=[bank_name_col]).copy()
    all_results = []

    for idx, row in unique_banks.iterrows():
        bank = row[bank_name_col]
        print(f"\n处理银行: {bank}")

        for loc_label, lon_col, lat_col in location_pairs:
            lon = row.get(lon_col) if lon_col in row.index else None
            lat = row.get(lat_col) if lat_col in row.index else None
            print(f"  尝试读取 {loc_label}: lon={lon}, lat={lat}")

            if pd.isna(lon) or pd.isna(lat):
                print(f"  位置 {loc_label} 经纬度缺失，跳过")
                continue

            print(f"  正在计算 {loc_label}...")
            spei_df = compute_spei_for_location(lon, lat, bank_name=f"{bank}_{loc_label}")

            if spei_df is not None:
                print(f"    {loc_label} 计算成功，获取到 {len(spei_df)} 年数据")
                spei_df.insert(0, 'bank_name', bank)
                spei_df.insert(1, 'location', loc_label)
                all_results.append(spei_df)
            else:
                print(f"    {loc_label} 计算失败（返回 None）")

    if all_results:
        final_df = pd.concat(all_results, ignore_index=True)
        final_df = final_df.sort_values(['bank_name', 'location', 'year']).reset_index(drop=True)
        output_file = "banks_spei_1993_2023_two_locations_2.csv"
        final_df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"\n所有结果已保存至 {output_file}")
        print("示例输出：")
        print(final_df.head(10))
    else:
        print("未生成任何有效结果。")
#
# # ========== 主程序：批量处理所有农商行（每个银行两套经纬度） ==========
# if __name__ == "__main__":
#     # 读取银行经纬度 Excel 文件
#     input_file = "经纬度.xlsx"
#     df_banks = pd.read_excel(input_file)
#     print("Excel 列名：", df_banks.columns.tolist())
#
#     # ===== 请根据实际列名修改以下变量 =====
#     bank_name_col = 'Shortbnm'  # 银行名称列
#     lon1_col = '经度1'  # 第一组经度列名
#     lat1_col = '纬度1'  # 第一组纬度列名
#     lon2_col = '经度2'  # 第二组经度列名
#     lat2_col = '纬度2'  # 第二组纬度列名
#     # ====================================
#
#     # 定义两组经纬度的标签和列名对
#     location_pairs = [
#         ('loc1', lon1_col, lat1_col),
#         ('loc2', lon2_col, lat2_col)
#     ]
#
#     # 提取唯一的银行（按银行名称去重，保留第一行数据）
#     unique_banks = df_banks.drop_duplicates(subset=[bank_name_col]).copy()
#
#     all_results = []  # 收集所有银行所有位置的结果
#
#     for idx, row in unique_banks.iterrows():
#         bank = row[bank_name_col]
#         print(f"\n处理银行: {bank}")
#
#         for loc_label, lon_col, lat_col in location_pairs:
#             # 获取经纬度值（若列不存在则返回 None）
#             lon = row.get(lon_col) if lon_col in row.index else None
#             lat = row.get(lat_col) if lat_col in row.index else None
#
#             # 检查经纬度是否有效
#             if pd.isna(lon) or pd.isna(lat):
#                 print(f"  位置 {loc_label} 经纬度缺失，跳过")
#                 continue
#
#             print(f"  位置 {loc_label}: 经度={lon:.4f}, 纬度={lat:.4f}")
#
#             # 调用核心函数计算 SPEI（函数定义保持不变）
#             spei_df = compute_spei_for_location(lon, lat, bank_name=f"{bank}_{loc_label}")
#
#             if spei_df is not None:
#                 # 添加银行名称和位置标识列
#                 spei_df.insert(0, 'bank_name', bank)
#                 spei_df.insert(1, 'location', loc_label)
#                 all_results.append(spei_df)
#
#     # 合并所有结果
#     if all_results:
#         final_df = pd.concat(all_results, ignore_index=True)
#         final_df = final_df.sort_values(['bank_name', 'location', 'year']).reset_index(drop=True)
#         output_file = "banks_spei_1993_2023_two_locations_1.csv"
#         final_df.to_csv(output_file, index=False, encoding='utf-8-sig')
#         print(f"\n所有结果已保存至 {output_file}")
#         print("示例输出：")
#         print(final_df.head(10))
#     else:
#         print("未生成任何有效结果。")