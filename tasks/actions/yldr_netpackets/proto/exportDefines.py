# -*- coding: utf-8 -*-
# 导入os模块，用于文件路径处理
import os
import os.path

"""
工具函数：删除字符串中的换行符和首尾空白
参数：
    line：原始字符串（通常为文件读取的一行内容）
返回：
    str：去除首尾空白和换行符后的干净字符串
"""
def deleteNewline(line):
    l = line.strip()          # 去除字符串首尾的空白字符（空格、制表符、换行符等）
    l = l.strip('\n')        # 额外去除换行符（兼容部分特殊场景）
    return l

# 打开OP.proto协议定义文件（只读模式，UTF-8编码）
# OP.proto：存储网络协议名与协议ID映射的原始配置文件
f = open("OP.proto",'r',encoding="utf-8")
# 读取文件所有行到列表中
ls = f.readlines()

# 初始化协议名→ID映射的输出内容列表（最终写入Defines.py）
l_output = []
# 添加自动生成代码的注释头
l_output.append("# code automatically generated\n")
l_output.append("# 网络协议定义\n")
l_output.append("PACKET_DEFINE = {}\n")  # 定义协议名到ID的映射字典

# 初始化协议ID→名映射的输出内容列表
id_output = []
id_output.append("ID_DEFINE = {}\n")  # 定义协议ID到名的映射字典

# 游戏相关协议文件前缀列表（用于分类输出）
GameFiles = ["CatchFish","Game","Treasure"]
# 按协议文件前缀分组的输出内容映射（key=前缀，value=对应行列表）
outPutMap = {}

# 遍历OP.proto文件的每一行内容
for line in ls:
    # 清理当前行的空白和换行符
    h_l = deleteNewline(line)
    # 跳过空行或注释行（以//开头的行）
    if len(h_l)<=0 or h_l[0:2] == "//":
        continue