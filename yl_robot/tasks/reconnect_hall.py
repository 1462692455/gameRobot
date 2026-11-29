# 导入gevent协程库，用于启动收包/心跳协程
import gevent
# 导入动作工具模块（包含大厅收包、心跳协程等核心工具）
from .actions import utils
# 导入AES密钥生成函数（加密协商用，当前逻辑注释未启用）
from .actions.utils import gen_aes_key_and_iv

"""
大厅服务器重连核心类
功能说明：
1. 实现大厅服务器断开后的重新连接流程，恢复大厅的网络连接和核心协程
2. 包含「重建连接→启动收包协程→启动心跳协程」三大核心步骤
3. 预留RSA+AES加密协商逻辑（注释状态），可按需启用
"""


class reconnect_hall():
    # 初始化方法，接收player对象（存储大厅IP/端口、连接状态、协程等核心信息）
    def __init__(self, player):
        self.player = player  # 保存player对象引用，操作大厅连接相关资源

    """
    执行大厅服务器重连的核心方法
    流程：
    1. 重建大厅TCP/WebSocket连接（复用已保存的hall_ip/hall_port）
    2. 启动大厅收包协程（异步接收服务器下发的数据包）
    3. （可选）执行RSA+AES加密协商（当前注释，适配新加密逻辑）
    4. 启动大厅心跳协程（维持连接，防止被服务器踢下线）
    """

    def run(self):
        # 1. 重建大厅服务器连接（复用player中已保存的大厅IP和端口）
        self.player.connectHall(self.player["hall_ip"], self.player["hall_port"])

        # 2. 启动大厅收包协程（异步处理服务器下发的所有数据包）
        # gevent.spawn：创建并启动协程，参数为「协程函数 + 函数参数」
        self.player["receive_hall_greenlet"] = gevent.spawn(utils.recHallCoroutine, self.player)

        # ========== 加密协商逻辑（预留，当前注释） ==========
        # 适配RSA+AES新加密方式的重连流程，需满足两个条件：
        # 1. hall_rsa_encrypted字段存在（已初始化加密参数）
        # 2. game_ase_status为True（启用新加密）
        # if self.player["hall_rsa_encrypted"] and self.player["game_ase_status"]:
        #     # 重新生成RSA加密的AES密钥、IV，覆盖原有加密参数
        #     self.player["hall_rsa_encrypted"]['rsa_key'], self.player["hall_rsa_encrypted"]['aes_key'], \
        #     self.player["hall_rsa_encrypted"]['aes_iv'] = gen_aes_key_and_iv()
        #     # 发送RSA密钥交换请求，阻塞等待响应（确保加密协商完成）
        #     self.player.sendPacketAndWaitRes("Common_RsaExchangeKeyReq",
        #                                      {
        #                                          "key": self.player["hall_rsa_encrypted"]['rsa_key']
        #                                      }
        #                                      )
        #     # 休眠1秒，确保加密协商响应处理完成
        #     gevent.sleep(1)

        # 3. 启动大厅心跳协程（定时发送心跳包，维持大厅连接）
        self.player["heartbeat_greenlet"] = gevent.spawn(utils.heartbeatCoroutine, self.player)