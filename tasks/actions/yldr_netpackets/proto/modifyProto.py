# -*- coding: utf-8 -*-
# 导入os模块，用于文件路径处理和目录遍历
import os

# 排除文件列表：这些proto文件不需要添加package声明（基础/通用协议文件）
exclude_files = ["Const.proto", "Common.proto", "Error.proto", "OP.proto"]

"""
批量修改proto文件的核心函数
功能说明：
1. 遍历指定目录下所有.proto文件（排除指定文件）
2. 为每个proto文件在第一个message/enum定义前添加package声明
3. package名称为proto文件名（去除后缀）
参数：
    folder_path：要遍历的根目录路径
"""


def modify_all_files(folder_path):
    # 递归遍历指定目录下的所有文件和子目录
    # root：当前遍历的目录路径
    # dirs：当前目录下的子目录列表
    # files：当前目录下的文件列表
    for root, dirs, files in os.walk(folder_path):
        # 遍历当前目录下的所有文件
        for file in files:
            # 筛选条件：.proto后缀 且 不在排除列表中
            if file.endswith('.proto') and file not in exclude_files:
                # 提取proto文件名（去除.proto后缀）作为package名
                proto = file.split(".")[0]
                # 构造package声明行（格式：package 文件名;）
                package = "package " + proto + ";\n"
                # 拼接当前文件的完整路径
                file_path = os.path.join(root, file)

                # 以只读模式打开proto文件，读取所有行
                with open(file_path, 'r', encoding="utf-8") as protofile:
                    lines = protofile.readlines()

                # 遍历文件的每一行，寻找第一个message或enum定义
                for index, line in enumerate(lines):
                    # 匹配以message或enum开头的行（忽略首尾空白）
                    if line.strip().startswith('message ') or line.strip().startswith('enum '):
                        # 检查当前行的上一行是否已经是package声明
                        if not lines[index - 1].startswith('package '):
                            # 在第一个message/enum前插入package声明
                            lines.insert(index, package)
                        # 找到第一个目标行并处理后，立即退出循环（只添加一次package）
                        break

                # 以写入模式打开文件，将修改后的内容写回
                with open(file_path, 'w', encoding="utf-8") as protofile:
                    protofile.writelines(lines)


# 获取当前脚本文件的绝对路径
current_file_path = os.path.abspath(__file__)
# 获取当前脚本所在的目录路径（作为遍历的根目录）
folder_path = os.path.dirname(current_file_path)
# 执行批量修改proto文件的函数
modify_all_files(folder_path)