from noaa import NOAA
app = NOAA()
df = app.fetch_station_data('58424099999', '1993-01-01', '1993-12-31')
if df is not None and not df.empty:
    print(f"成功！获取到 {len(df)} 条数据")
    print(df.head())
else:
    print("失败：无法获取数据")