#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
独立脚本：将本地CSV文件导入到NOAA数据库
处理格式如45032099999_TA KWU LING_CHINA_(114.15,22.5333333).csv的文件
"""

import os
import re
import sqlite3
import pandas as pd
import logging
from datetime import datetime

# 配置
DB_NAME = "noaa.db"  # 数据库文件路径
CSV_DIR = "2023/2023"  # CSV文件所在目录
LOG_FILE = "local_import.log"  # 日志文件

# 配置日志
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_tables(conn):
    """创建数据库表（如果不存在）"""
    cursor = conn.cursor()

    # 创建info表
    cursor.execute("""CREATE TABLE IF NOT EXISTS info 
               (
                   station_id CHAR(12) NOT NULL,
                   name       VARCHAR(50),
                   latitude   FLOAT,
                   longitude  FLOAT,
                   country    VARCHAR(20),
                   province   VARCHAR(20),
                   city       VARCHAR(20),
                   district   VARCHAR(20),
                   PRIMARY KEY (station_id)
               );""")

    # 创建data表
    cursor.execute("""CREATE TABLE IF NOT EXISTS data
               (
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
               );""")

    conn.commit()


def parse_filename(filename):
    """
    从文件名解析站点信息
    格式: 45032099999_TA KWU LING_CHINA_(114.15,22.5333333).csv
    """
    try:
        # 移除扩展名
        name_without_ext = os.path.splitext(filename)[0]

        # 使用正则表达式提取信息
        pattern = r'^(\d+)_(.+?)_(.+?)_\(([\d.]+),([\d.]+)\)$'
        match = re.match(pattern, name_without_ext)

        if not match:
            return None

        station_id = match.group(1)
        name = match.group(2).replace('_', ' ')
        country = match.group(3)
        longitude = float(match.group(4))
        latitude = float(match.group(5))

        return {
            'station_id': station_id,
            'name': name,
            'country': country,
            'latitude': latitude,
            'longitude': longitude
        }
    except Exception as e:
        logger.error(f"解析文件名 {filename} 失败: {str(e)}")
        return None


def import_csv_file(conn, csv_path):
    """导入单个CSV文件到数据库"""
    filename = os.path.basename(csv_path)
    logger.info(f"开始处理文件: {filename}")
    print(f"处理文件: {filename}")

    # 解析文件名获取站点信息
    station_info = parse_filename(filename)
    if not station_info:
        logger.warning(f"文件名格式不正确，跳过: {filename}")
        print(f"  文件名格式不正确，跳过")
        return False

    station_id = station_info['station_id']

    try:
        # 读取CSV文件，自动识别分隔符（解决核心问题）
        # 支持空格、制表符、逗号等多种分隔符，并忽略分隔符后的空格
        df = pd.read_csv(
            csv_path,
            sep=None,  # 自动识别分隔符
            engine='python',  # 使用python引擎以支持更灵活的分隔符识别
            skipinitialspace=True,  # 忽略分隔符后的空格
            encoding='utf-8'  # 指定编码，防止中文乱码
        )

        # 处理列名：去除首尾空格并转为大写，确保与所需列名匹配
        df.columns = df.columns.str.strip().str.upper()

        # 检查必要的列是否存在
        required_columns = ['STATION', 'DATE', 'TEMP', 'DEWP', 'SLP', 'STP',
                            'VISIB', 'WDSP', 'MXSPD', 'GUST', 'MAX', 'MIN',
                            'PRCP', 'SNDP', 'FRSHTT']

        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            raise ValueError(f"缺少必要的列: {', '.join(missing)}")

        cursor = conn.cursor()

        # 插入或更新站点信息
        cursor.execute("""
            INSERT OR IGNORE INTO info 
            (station_id, name, latitude, longitude, country)
            VALUES (?, ?, ?, ?, ?)
        """, (
            station_info['station_id'],
            station_info['name'],
            station_info['latitude'],
            station_info['longitude'],
            station_info['country']
        ))

        # 处理气象数据
        data_df = df[required_columns].copy()

        # 重命名列以匹配数据库
        data_df.columns = [
            'station', 'date', 'temp', 'dewp', 'slp', 'stp',
            'visib', 'wdsp', 'mxspd', 'gust', 'max', 'min',
            'prcp', 'sndp', 'frshtt'
        ]

        # 转换日期格式为YYYY-MM-DD
        data_df['date'] = pd.to_datetime(data_df['date']).dt.strftime('%Y-%m-%d')

        # 处理无效值（999.9表示无数据）
        float_columns = ['temp', 'dewp', 'slp', 'stp', 'visib', 'wdsp',
                         'mxspd', 'gust', 'max', 'min', 'prcp', 'sndp']
        data_df[float_columns] = data_df[float_columns].replace(999.9, None)

        # 批量插入数据
        batch_size = 1000
        total_rows = len(data_df)
        inserted = 0

        for i in range(0, total_rows, batch_size):
            batch = data_df[i:i + batch_size]
            values = [tuple(row) for _, row in batch.iterrows()]

            cursor.executemany("""
                INSERT OR IGNORE INTO data 
                (station, date, temp, dewp, slp, stp, visib, wdsp,
                 mxspd, gust, max, min, prcp, sndp, frshtt)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, values)

            inserted += len(batch)
            logger.info(f"文件 {filename} 已插入 {inserted}/{total_rows} 行数据")

        conn.commit()
        logger.info(f"成功导入文件 {filename}，共 {inserted} 行数据")
        print(f"  成功导入 {inserted} 行数据")
        return True

    except Exception as e:
        conn.rollback()
        logger.error(f"处理文件 {filename} 时出错: {str(e)}", exc_info=True)
        print(f"  处理失败: {str(e)}")
        return False


def main():
    """主函数"""
    start_time = datetime.now()
    logger.info("====== 开始导入本地CSV文件 ======")
    print("开始导入本地CSV文件...")

    # 检查CSV目录是否存在
    if not os.path.exists(CSV_DIR):
        logger.error(f"CSV目录不存在: {CSV_DIR}")
        print(f"错误: CSV目录不存在 - {CSV_DIR}")
        return

    # 连接数据库
    try:
        conn = sqlite3.connect(DB_NAME)
        logger.info(f"成功连接到数据库: {DB_NAME}")

        # 确保表结构存在
        create_tables(conn)

        # 获取所有CSV文件
        csv_files = [
            os.path.join(CSV_DIR, f)
            for f in os.listdir(CSV_DIR)
            if f.endswith('.csv')
        ]

        if not csv_files:
            logger.info("未找到任何CSV文件")
            print("未找到任何CSV文件")
            conn.close()
            return

        logger.info(f"找到 {len(csv_files)} 个CSV文件")
        print(f"找到 {len(csv_files)} 个CSV文件，开始处理...")

        # 逐个导入文件
        success_count = 0
        for csv_file in csv_files:
            if import_csv_file(conn, csv_file):
                success_count += 1

        # 完成处理
        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(f"====== 导入完成 ======")
        logger.info(f"总文件数: {len(csv_files)}, 成功导入: {success_count}, 耗时: {elapsed:.2f}秒")
        print(f"\n导入完成:")
        print(f"总文件数: {len(csv_files)}")
        print(f"成功导入: {success_count}")
        print(f"耗时: {elapsed:.2f}秒")

    except Exception as e:
        logger.error(f"数据库操作出错: {str(e)}", exc_info=True)
        print(f"数据库操作出错: {str(e)}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()
            logger.info("数据库连接已关闭")


if __name__ == "__main__":
    main()
