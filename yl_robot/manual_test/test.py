import os
import sys

import gevent

# ========== 路径配置（解决模块导入问题） ==========
# 获取当前脚本所在目录的绝对路径（manual_test/test目录）
current_dir = os.path.dirname(os.path.abspath(__file__))
# 获取上级目录（manual_test目录，将其加入Python路径）
parent_dir = os.path.dirname(current_dir)
# 将上级目录添加到系统路径，确保能导入自定义的player模块
sys.path.append(parent_dir)

# 导入gevent猴子补丁，替换标准库为协程版本（支持异步操作）
from gevent import monkey

monkey.patch_all()

# 导入自定义玩家类（封装游戏客户端核心逻辑：登录、发包、退出等）
from player import player

# ========== 全局变量初始化 ==========
# （注释备用）存储玩家UID的列表
uidList = []

# 存储「账号名: UID」的字典（核心存储结构，便于通过账号名快速查找UID）
uidListDict = {}

# ========== 批量创建并登录玩家账号 ==========
# 循环创建51个玩家账号（i从1到51，对应账号Bossa1~Bossa51）
# 调试用注释：for i in range(1, 2): 仅创建1个账号用于测试
for i in range(1, 52):
    # 1. 初始化玩家客户端对象
    client = player()
    # 2. 生成账号名（格式：Bossa+数字，如Bossa1、Bossa2）
    name = f"Bossa{i}"
    # 3. 执行登录操作（连接指定服务器）
    # 主压测服：10.3.1.16:5000（启用）
    client.login(name, "10.3.1.16", 5000)
    # 备用测试服：154.8.156.130:5000（注释）
    # client.login(name, "154.8.156.130", 5000)

    # ========== 道具添加逻辑（注释备用） ==========
    # 批量添加道具（黑客指令，仅测试环境可用）
    # 1. 添加金币（1000京，itemId=1代表金币）
    # client.sendPacketAndWaitRes("Login_HackAddItemReq", {"itemId": 1, "count": "10000000000000000000"}) # 1000京

    # 2. 添加其他道具（锁定/电击/加倍卡，设置为最高数量）
    # prop_list = [
    #     "100",  # 锁定道具ID
    #     "102",  # 电击道具ID
    #     "755"   # 加倍卡道具ID
    # ]
    # for prop in prop_list:
    #     # 发送添加道具请求，数量设为9999999999（接近上限）
    #     client.sendPacketAndWaitRes("Login_HackAddItemReq", {"itemId": prop, "count": "9999999999"})
    #     gevent.sleep(1)  # 休眠1秒，避免发包过快被服务器限制

    # ========== UID收集 ==========
    # （注释备用）将UID添加到列表
    # uidList.append(client['uid'])
    # 将「账号名: UID」存入字典（核心存储方式）
    uidListDict[name] = client['uid']

    # （注释）退出登录（当前逻辑保持登录状态，便于后续操作）
    # client.quit()

# ========== 结果输出 ==========
# （注释备用）打印UID列表长度
# print("长度", len(uidList))
# 打印字典长度（验证创建的账号数量）
print("长度", len(uidListDict))
# 打印完整的「账号名: UID」字典（便于手动核对/使用）
print(uidListDict)