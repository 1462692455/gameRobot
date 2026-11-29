# -*- coding: utf-8 -*-
# 导入随机模块（用于版本号/房间ID/用户分组随机选择）
import random
# 导入Locust核心模块：constant（固定等待时间）、task（压测任务装饰器）
from locust import constant, task
# 导入自定义游戏用户类（封装了登录、任务队列、房间操作等核心逻辑）
from locustfiles.GameUser import GameUser

"""
分支服-上周版本压测脚本
功能说明：
1. 模拟分支服玩家行为，分为「大厅活动参与」和「捕鱼房间打鱼」两类用户
2. 适配指定版本号、服务器IP等动态参数，支持BOSS鱼优先击打策略
3. 基于Locust框架实现分布式压测，控制用户行为间隔为0.5秒
"""


class branchServerThisWeekVersion(GameUser):
    # 设置用户行为间隔为固定0.5秒（constant：固定等待，模拟玩家操作频率）
    wait_time = constant(0.5)

    """
    每个虚拟用户启动时执行的初始化逻辑（Locust生命周期方法）
    流程：登录服务器 → 初始化任务队列 → 按用户ID分组分发不同压测任务
    """

    def on_start(self):
        # 1. 随机选择版本号（模拟不同版本客户端接入，可选值：20301231/20251127）
        vs = random.choice([20301231, 20251127])

        # 2. 执行登录操作（注释行：旧版本登录逻辑；启用行：新版本登录逻辑）
        # self.client.login(self.robot_account, self.host, self.host_port, 20251023)
        self.client.login(
            self.robot_account,  # 机器人账号（从GameUser继承）
            self.host,  # 服务器IP（Locust配置传入）
            self.host_port,  # 服务器端口（Locust配置传入）
            vs,  # 版本号（随机选择的分支服版本）
            "1.1.18.85",  # 分支服专属IP（固定值）
            False  # 是否启用加密（False=不加密）
        )

        # 3. 任务队列添加初始闲置任务（idle：闲置，参数0=延迟0秒，5=闲置5秒）
        self.client.taskqueue_append("idle", 0, 5)

        # 4. 按用户ID取模分组（将用户分为「大厅活动组」和「打鱼房间组」）
        user_id = self.client['uid'] % 10  # UID取模10，得到0-9的分组标识

        # 5. 分组1：UID取模为0/1/2/4的用户 → 参与大厅活动
        if user_id in [0, 1, 2, 4]:
            # 向任务队列添加4个大厅活动回放任务（按录制的操作步骤执行）
            self.client.taskqueue_append("playback", 0, "ServerWeeklyVersionStressTest_one")
            self.client.taskqueue_append("playback", 0, "ServerWeeklyVersionStressTest_two")
            self.client.taskqueue_append("playback", 0, "ServerWeeklyVersionStressTest_three")
            self.client.taskqueue_append("playback", 0, "ServerWeeklyVersionStressTest_chunJieAct")

        # 6. 分组2：其他UID用户 → 进入捕鱼房间打鱼
        else:
            # 随机选择捕鱼房间ID（模拟玩家选择不同场次，可选值：13/14/21/22/25/26/27/30）
            room_id = random.choice([13, 14, 21, 22, 25, 26, 27, 30])
            # 注释行：旧版本进入房间逻辑；启用行：新版本进入房间逻辑
            # self.client.taskqueue_append("enterRoom", 0, room_id, 20251023, 1)
            self.client.taskqueue_append(
                "enterRoom",  # 任务类型：进入房间
                0,  # 延迟0秒执行
                room_id,  # 目标房间ID（随机选择）
                vs,  # 版本号（与登录一致）
                1,  # 进入房间模式（1=正常进入）
                "1.1.18.85",  # 分支服IP
                False  # 是否加密
            )
            # 添加房间内活动回放任务（执行录制的房间内操作）
            self.client.taskqueue_append("playback", 0, "ServerWeeklyVersionStressTest_roomAct")

            ''' 打鱼任务参数说明（新增BOSS优先击打策略）：
            hitAllFish：击打所有鱼任务
            参数依次为：
                seconds=400 → 持续打鱼400秒
                mul=0 → 倍率（0=使用默认倍率）
                level=3 → 炮台等级（3级）
                is_boss_fish=1 → 优先击打BOSS鱼（1=开启，0=关闭）
                boss_priority=[7,6,5,4] → BOSS优先级（7最高，4最低）
                bulletExcelId=0 → 炮台ID（0=使用已穿戴的炮台/武神）
                timeLimitBattery=0 → 限时炮台（0=不使用）
            '''
            self.client.taskqueue_append("hitAllFish", 0, 400, 0, 3, 1, [7, 6, 5, 4], 0, 0)
            # 添加退出房间任务（打鱼结束后退出）
            self.client.taskqueue_append("quitRoom", 0)

    """
    每个虚拟用户停止时执行的清理逻辑（Locust生命周期方法）
    功能：安全退出服务器，释放连接/资源
    """

    def on_stop(self):
        self.client.quit()  # 执行退出操作（关闭连接、清理协程等）

    """
    核心压测任务（Locust task装饰器，无权重则默认均等执行）
    功能：循环执行任务队列中的所有任务，模拟玩家持续操作
    """

    @task
    def loadtest_task(self):
        self.client.taskqueue_execute()  # 执行任务队列中的下一个任务