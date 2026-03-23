import pandas as pd
import numpy as np

def haversine(lon1, lat1, lon2, lat2):
    """
    计算两点间的大圆距离（公里）
    """
    R = 6371  # 地球半径，单位公里
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arcsin(np.sqrt(a))
    return R * c

# 目标点（上海农商银行长宁区）
target_lon = 121.424756
target_lat = 31.220489

# 读取气象站数据
df = pd.read_csv('stations.csv')

# 剔除经纬度缺失的行
df = df.dropna(subset=['LATITUDE', 'LONGITUDE'])

# 计算距离（公里）
df['distance_km'] = df.apply(
    lambda row: haversine(target_lon, target_lat, row['LONGITUDE'], row['LATITUDE']),
    axis=1
)

# 按距离排序，取最近5个
top_stations = df.nsmallest(5, 'distance_km')[['STATION_ID', 'STATION', 'LATITUDE', 'LONGITUDE', 'distance_km']]

print("距离目标点最近的5个气象站：")
print(top_stations.to_string(index=False))