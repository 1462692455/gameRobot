# -*- coding: utf-8 -*-
"""
协议请求-响应映射字典生成脚本
功能：
1. 自动遍历游戏协议定义（Defines.PACKET_DEFINE），生成请求与响应的映射关系
2. 区分Req→Res（常规响应）和Req→Sync（同步通知）两种映射类型
3. 过滤指定的无需映射的协议（如StandUpReq、FireBulletReq）
4. 将映射关系写入reqResDic.py文件，供业务代码调用
"""
import os  # 操作系统模块，用于处理文件路径

# 导入游戏协议定义模块（核心数据源）
from yldr_netpackets import Defines

# 初始化输出内容列表（分两部分存储：RES_TO_REQ 和 REQ_TO_RES）
l_output = []  # 存储 RES_TO_REQ 字典内容
l_output2 = []  # 存储 REQ_TO_RES 字典内容

# 1. 写入文件头部注释（说明文件生成规则）
l_output.append("# code automatically generated\n")  # 自动生成标记
l_output.append("# 收包对应发包, 发包对应收包定义\n")  # 字典用途说明
l_output.append("RES_TO_REQ = {}\n")  # 初始化 RES_TO_REQ 字典（响应→请求）

# 2. 初始化 REQ_TO_RES 字典（请求→响应），空行分隔提升可读性
l_output2.append("\n\n\nREQ_TO_RES = {}\n")

# 3. 获取所有协议名称列表（从协议定义中提取）
p_list = list(Defines.PACKET_DEFINE.keys())

# 4. 遍历所有协议，生成映射关系
for key in Defines.PACKET_DEFINE.keys():
    # 过滤无需生成映射的协议（业务规则：这两个请求无对应的响应/同步包）
    if key in ["CatchFish_StandUpReq", "CatchFish_FireBulletReq"]:
        continue

    # 仅处理以"Req"结尾的请求协议
    if key[-3:] == "Req":
        # 提取协议前缀（去掉末尾的"Req"）
        packetname = key[:-3]
        # 构造对应的响应协议名称（Req→Res）
        respacket = packetname + "Res"
        # 构造对应的同步协议名称（Req→Sync）
        sycpacket = packetname + "Sync"

        # 优先匹配 Res 响应协议
        if respacket in p_list:
            # 写入 RES_TO_REQ 映射：响应包 → 请求包
            l_output.append('RES_TO_REQ["{0}"] = "{1}"\n'.format(respacket, key))
            # 写入 REQ_TO_RES 映射：请求包 → 响应包
            l_output2.append('REQ_TO_RES["{0}"] = "{1}"\n'.format(key, respacket))
        # 其次匹配 Sync 同步协议（无Res时）
        elif sycpacket in p_list:
            # 写入 RES_TO_REQ 映射：同步包 → 请求包
            l_output.append('RES_TO_REQ["{0}"] = "{1}"\n'.format(sycpacket, key))
            # 写入 REQ_TO_RES 映射：请求包 → 同步包
            l_output2.append('REQ_TO_RES["{0}"] = "{1}"\n'.format(key, sycpacket))

# 5. 确定输出文件路径（与当前脚本同目录下的reqResDic.py）
script_path = os.path.abspath(__file__)  # 获取当前脚本的绝对路径
script_dir = os.path.dirname(script_path)  # 获取当前脚本所在目录
filename = script_dir + os.sep + "reqResDic.py"  # 拼接输出文件路径（兼容不同系统的路径分隔符）

# 6. 将生成的内容写入文件
# 以UTF-8编码打开文件（覆盖写入）
pyscript = open(filename, "w", encoding="utf-8")
pyscript.writelines(l_output)  # 写入 RES_TO_REQ 部分
pyscript.writelines(l_output2)  # 写入 REQ_TO_RES 部分
pyscript.close()  # 关闭文件句柄