# 导入gevent协程库，用于实现协程级别的休眠（非阻塞休眠）
import gevent

"""
客户端闲置状态处理类
功能说明：
1. 实现客户端的闲置休眠逻辑，让协程暂停指定时长
2. 用于模拟玩家无操作的闲置状态（如等待、暂停、间隔操作）
3. 基于gevent.sleep实现非阻塞休眠，不影响其他协程执行
"""
class idle():
    # 初始化方法，接收player对象（存储客户端核心状态、协程配置等）
    def __init__(self, player):
        self.player = player  # 保存player对象，便于后续扩展闲置状态的业务逻辑

    """
    执行闲置休眠操作
    参数：
        second：休眠时长（单位：秒），默认值0（无休眠）
    功能：
        让当前协程休眠指定秒数，模拟客户端闲置/等待状态
    """
    def run(self, second = 0):
        # 协程休眠指定时长（非阻塞，其他协程可正常执行）
        # 区别于time.sleep：gevent.sleep是协程休眠，不会阻塞整个线程
        gevent.sleep(second)