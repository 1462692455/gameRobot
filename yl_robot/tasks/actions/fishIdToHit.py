# -*- coding: utf-8 -*-
"""
文件名称：fishIdToHit.py
功能说明：
1. 捕鱼游戏中鱼ID与击打请求协议的映射配置表
2. 用于根据不同的鱼ID，自动匹配对应的击打请求数据包类型
3. 该配置由Excel配置表自动生成，请勿手动修改
"""

# fish hit id automatically generated
# 鱼id hit表定义：键=鱼的唯一ID，值=对应的击打请求协议名
EXCEL_ID_TO_HIT_MES = {}

# 教头林冲相关鱼ID映射（不同数值对应林冲鱼的不同形态/等级）
EXCEL_ID_TO_HIT_MES[5097] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 基础形态
EXCEL_ID_TO_HIT_MES[5197] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 进阶形态1
EXCEL_ID_TO_HIT_MES[5297] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 进阶形态2
EXCEL_ID_TO_HIT_MES[5397] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 进阶形态3
EXCEL_ID_TO_HIT_MES[5497] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 进阶形态4
EXCEL_ID_TO_HIT_MES[5597] = "CatchFish_HitLinChongFishReq"  # 教头林冲 - 终极形态