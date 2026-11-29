# -*- coding: utf-8 -*-
import random

# 导入gevent猴子补丁，替换标准库为协程版本（支持Locust的协程并发模型）
from gevent import monkey;

monkey.patch_all()
import os
import sys
# 导入Locust核心类：User（压测用户基类）、events（Locust生命周期事件）
from locust import User, events
# 导入Locust运行器类：区分本地/主节点/工作节点模式
from locust.runners import LocalRunner, MasterRunner, WorkerRunner

# ========== 路径配置（解决模块导入问题） ==========
# 获取当前脚本所在目录的绝对路径
current_dir = os.path.dirname(os.path.abspath(__file__))
# 获取上级目录（将项目根目录加入Python路径）
parent_dir = os.path.dirname(current_dir)
# 将上级目录加入sys.path，确保能导入自定义的player模块
sys.path.append(parent_dir)
# 导入自定义玩家类（封装游戏客户端核心逻辑：登录、发包、任务队列等）
from player import player


# ========== 分布式节点配置函数 ==========
"""
接收主节点发送的工作节点配置信息
参数说明：
    environment：Locust环境对象（存储全局配置/状态）
    msg：主节点发送的消息体
    **kwargs：额外参数
功能：为每个工作节点设置「总节点数」和「节点ID」，用于分布式账号分配
"""


def setup_worker_count_and_id(environment, msg, **kwargs):
    environment.worker_total_count = msg.data[0]  # 工作节点总数
    environment.my_worker_id = msg.data[1]  # 当前节点的唯一ID（从0开始）


# ========== Locust初始化事件监听 ==========
@events.init.add_listener
def on_locust_init(environment, **_kwargs):
    """
    Locust初始化时执行（全局只执行一次）
    功能：为非主节点注册「worker_count_and_id」消息处理器，接收主节点的节点配置
    """
    # 非主节点（本地/工作节点）才需要注册消息处理器
    if not isinstance(environment.runner, MasterRunner):
        # 检查是否已注册该消息类型，避免重复注册
        if "worker_count_and_id" not in environment.runner.custom_messages:
            # 注册消息处理器：收到"worker_count_and_id"消息时执行setup_worker_count_and_id
            environment.runner.register_message("worker_count_and_id", setup_worker_count_and_id)


# ========== 压测启动事件监听 ==========
@events.test_start.add_listener
def on_test_start(environment, **_kwargs):
    """
    压测开始时执行（全局只执行一次）
    功能：初始化账号索引，并向所有工作节点发送「总节点数+节点ID」配置
    """
    # 初始化账号索引（用于分布式场景下的账号分配，避免不同节点重复使用账号）
    environment.my_account_index = 0

    # 非工作节点（主节点/本地节点）负责发送配置消息
    if not isinstance(environment.runner, WorkerRunner):
        # 本地模式（无主从）：只有1个节点，ID为0
        if isinstance(environment.runner, LocalRunner):
            worker = environment.runner
            # 向本地节点发送配置：(总节点数=1, 节点ID=0)
            environment.runner.send_message("worker_count_and_id", (1, 0), worker.client_id)
        # 分布式主节点模式：给每个工作节点分配唯一ID
        else:
            # 获取所有已连接的工作节点客户端
            workers = environment.runner.clients.values()
            # 获取工作节点总数
            worker_count = environment.runner.worker_count
            # 遍历工作节点，依次分配ID（0,1,2...）
            for i, worker in enumerate(workers):
                # 向每个工作节点发送配置：(总节点数, 节点ID)
                environment.runner.send_message("worker_count_and_id", (worker_count, i), worker.id)


# ========== 游戏压测用户核心类 ==========
class GameUser(User):
    # 标记为抽象类（Locust不会直接实例化，需被子类继承使用）
    abstract = True

    # ========== 服务器配置 ==========
    # 本地测试服（注释）
    # host = "192.168.1.128"
    # 云压测服-Hall服务器IP（核心配置，所有虚拟用户连接该IP）
    host = "10.3.1.16"

    def __init__(self, environment):
        """
        虚拟用户初始化（每个虚拟用户创建时执行）
        功能：初始化玩家客户端、生成唯一机器人账号、设置连接类型（TCP/WebSocket）
        """
        # 调用父类User的初始化方法
        super().__init__(environment)

        # 1. 初始化玩家客户端对象（核心逻辑封装）
        # 参数说明：
        #   host：服务器IP（类属性）
        #   loadtest=True：标记为压测模式（区分正常运行/压测）
        #   environment：Locust环境对象（传递全局配置）
        self.client = player(host=self.host, loadtest=True, environment=environment)

        # 2. 生成唯一的机器人账号（分布式场景下避免账号冲突）
        # 账号规则：前缀 + 起始号 + 总节点数*账号索引 + 节点ID
        # 示例：robot1000（节点0）、robot1001（节点1）、robot1002（节点0下一个用户）
        self.robot_account = self.account_prefix + str(
            self.account_start + environment.worker_total_count * environment.my_account_index + environment.my_worker_id
        )
        # 账号索引自增（当前节点下创建下一个用户时使用）
        environment.my_account_index += 1

        # 3. 随机设置连接类型（TCP/WebSocket混合模式）
        # connect_type取值：
        #   "mix"：随机选择TCP/WSS；"ws"：强制WSS；"s"：强制TCP
        if (self.connect_type == "mix" and random.choice([True, False])) or self.connect_type == "ws":
            self.client["using_websocket"] = True  # 使用WebSocket连接
        else:
            self.client["using_websocket"] = False  # 使用TCP连接

    @classmethod
    def json(cls):
        """
        类方法：返回压测基础配置（供外部调用/配置加载）
        功能：统一管理核心配置参数，避免硬编码
        """
        return {
            "host_port": 5000,  # Hall服务器端口
            "account_start": 1000,  # 机器人账号起始编号
            "account_prefix": "robot",  # 机器人账号前缀
            "connect_type": "mix",  # 连接类型（s=TCP, ws=WebSocket, mix=混合）
        }