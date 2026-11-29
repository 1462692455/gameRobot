"""
当前包的对外暴露接口定义
功能说明：
1. 定义__all__列表，指定from package import *时可导入的模块/类名
2. 仅暴露周版本压测相关的核心用例，隐藏内部实现细节
"""

# __all__列表：控制包的公有接口，仅暴露以下指定的压测用例类/模块
__all__ = [
    # 周版本服务器压测用例1（基础功能压测）
    "ServerWeeklyVersionStressTest_one",
    # 周版本服务器压测用例2（高并发场景压测）
    "ServerWeeklyVersionStressTest_two",
    # 周版本服务器压测用例3（房间活动专属压测）
    "ServerWeeklyVersionStressTest_roomAct",
]  # 周版本压测用例集合