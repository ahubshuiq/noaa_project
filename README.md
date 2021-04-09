# 获取NOAA开放数据

#### 介绍
使用Python脚本批量获取NOAA开放数据并做简单归并处理

#### 目录结构
```
├── LICENSE
├── README.md
├── config.py           配置文件
├── error.log           错误日志
├── noaa.db             数据库文件，体积过大并未直接出现在仓库中
├── noaa.py             主程序，提供所有功能入口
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
    - 全世界所有气象站的历史信息（最后更新日期：2021-04-08）
    
    - 中国所有气象站的历史信息（最后更新日期：2021-04-08）