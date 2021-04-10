# 获取NOAA开放数据

#### 介绍
使用Python脚本批量获取NOAA开放数据并做简单归并处理

#### 目录结构
```
├── LICENSE             开源协议
├── README.md           帮助文档
├── config.py           配置文件
├── noaa.db             数据库文件，因超重而未直接出现在仓库中
├── noaa.py             主程序，功能入口
├── noaa_doc            下载自NOAA官方网站的数据说明文档
│   ├── readme.pdf      提供了所有变量的英文名，与数据库字段名相同
│   ├── readme.txt
│   └── sample.csv
├── requirements.txt    正常运行该脚本需要安装的依赖库
└── toolbox.py          为实现主程序功能而撰写的辅助函数
```

#### 使用说明
1. 首先需要安装所有依赖项，让脚本能够跑起来。
   ```bash
   pip install -r requirements.txt
   ```
1. 受限于gitee的5G存储上限，我无法将数据库文件直接放在仓库当中，所以需要从百度网盘上下载我处理好的db文件。
    ```
   链接：https://pan.baidu.com/s/1Svf7vA2h0VvzpWj6s1o-mQ 
   提取码：1htq
   ```
   
   <font color=#FF0000>温馨提示：压缩包比较大，切割成了若干个卷，下载的时候要把所有的卷都下载下来哈。</font>
   
1. 使用老铁们学到的SQL语句尽情地探索该数据库文件吧（基于SQLite）。

#### 数据库表结构
数据库包含有两个表，名别是命名为`info`的站点信息表和命名为`data`的数据表，两个表的表结构概括如下：
- info表（地理位置信息是根据经纬度计算的，部分气象站未提供经纬度，则不会出现在info表中。）
  ```sql
  CREATE TABLE IF NOT EXISTS info(
                   station_id CHAR(12) NOT NULL,
                   name       VARCHAR(50),
                   latitude   FLOAT,
                   longitude  FLOAT,
                   country    VARCHAR(20),
                   province   VARCHAR(20),
                   city       VARCHAR(20),
                   district   VARCHAR(20),
                   PRIMARY KEY (station_id)
               );  
  ```

- data表
    ```sql
    CREATE TABLE IF NOT EXISTS data(
                   station    CHAR(12) NOT NULL,
                   date       DATE NOT NULL,
                   temp       FLOAT,
                   dewp       FLOAT,
                   slp        FLOAT,
                   stp        FLOAT,
                   visib      FLOAT,
                   wdsp       FLOAT,
                   mxspd      FLOAT,
                   gust       FLOAT,
                   max        FLOAT,
                   min        FLOAT,
                   prcp       FLOAT,
                   sndp       FLOAT,
                   frshtt     int,
                   PRIMARY KEY (station, date)
               );  
  ```

#### 简单使用示例
1. 检索气象站id为99999954777的所有历史数据，该气象站id未提供经纬度信息。
    ```python
   from noaa import NOAA
   app = NOAA()
   
    ```
1. 检索我国甘肃省所有气象站在2019年全年的观测数据。
   ```python
   from noaa import NOAA
   ```

#### 高级应用
前文所描述内容专供直接拿了数据就跑的老铁。如果想要更新数据集或者是对源代码比较感兴趣的老铁，可以仔细看看我的源代码。
下面提供了一个简单的路线图，大概描述了一下各个函数各自实现的功能，随便改改就能实现自己的需求了。
当然了，欢迎提Issues，有功夫我会更新源代码的。

- toolbox.BaiduMap.get_location(lat, lng)
  
   使用百度地图API的逆地理信息服务获取所提供经纬度的地理位置信息，`lat`为纬度，`lng`为经度。

- toolbox.extract_tar(file_path)

   解压缩tar.gz文件，使用tar.gz文件的文件名新建文件夹，将压缩文件中的所有文件解压到该文件夹当中。
  `file_path`为压缩包文件的路径。
  
- noaa.NOAA._download_tar_gz(url)

    下载单个tar.gz压缩包文件，`url`为压缩包文件的URL。

- noaa.NOAA.fetch_raw_data(url)

    url为tar.gz文件下载链接的汇总页，该函数从网页中抽取出所有下载链接并完成下载任务。
  
- noaa.NOAA._insert_single_csv(file_path)
    
    将单个csv文件中包含的所有数据插入到数据库当中
  
- noaa.NOAA.insert_raw_data()

    将解压出来的所有csv文件都插入到数据库当中

- noaa.NOAA.insert_station_info()

    从数据库当中检索出所有气象站id，然后更新其地理信息

- noaa.NOAA._insert_single_station(station_id)

    拿着`station_id`去NOAA官网提供的API上检索它的经纬度信息，
    然后使用百度地图API得到气象站的地理位置信息，最后把相关信息插入到数据库当中。