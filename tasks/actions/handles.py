# -*- coding: utf-8 -*-
"""
协议响应处理模块
功能：
1. 处理各类游戏协议的响应数据包，更新玩家状态
2. 管理捕鱼游戏中的鱼信息（出生、死亡、逃脱、过期清理）
3. 处理登录、房间、活动等核心业务逻辑
4. 实现特殊鱼（Bingo猪、世界BOSS）的奖励领取逻辑
"""
from venv import logger  # 日志模块（注意：实际应使用logging，此处保留原代码）

import gevent  # 协程库，处理异步任务（如延迟领取奖励）
import time  # 时间相关操作，用于时间戳计算、过期判断
import json  # JSON数据解析（处理活动信息）
from . import utils  # 工具模块（未直接使用，保留导入）
from .fishIdToHit import EXCEL_ID_TO_HIT_MES  # 鱼配置ID映射表（未直接使用，保留导入）

# 房间IP映射字典：外网IP → 内网IP（用于游戏服务器连接）
room_id_dic = {"101.42.33.149": "10.3.1.15", "81.70.240.237": "10.3.1.48"}


# # todo...根据回包判断是否走加密，更改player的字段
# def Common_RsaExchangeKeyRes(player, res_packet):
#     '''
#         21:24:50: recvPacket: Common_RsaExchangeKeyRes
#          {
#             "errCode": 0
#         }
#     '''
#     # 回包无法匹配到，是哪个req发送的 ，需要关联req的秘钥判断
#
#     ''' 通用处理 '''
#     # 如果服务器开关打开，但errCode不是0，表示压测失败，需要重新压测
#     if res_packet.obj.errCode != 0:
#         logger.error(f"交换秘钥失败！Common_RsaExchangeKeyRes.errCode={res_packet.obj.errCode}")
#
#         raise Exception(f"交换秘钥失败！Common_RsaExchangeKeyRes.errCode={res_packet.obj.errCode}")
#     else:
#         logger.info(f"交换成功~~~Common_RsaExchangeKeyRes.errCode={res_packet.obj.errCode}")


def Login_LoginRes(player, res_packet):
    """
    处理登录响应（Login_LoginRes）
    功能：更新玩家核心基础信息，包括UID、时间差、VIP等级及对应的冲击技能等级

    参数说明：
    :param player: 玩家对象（存储状态的核心载体）
    :param res_packet: 响应数据包对象，包含登录返回的信息
    """
    # 保存玩家唯一标识UID
    player["uid"] = res_packet.obj.info.uid
    # 计算服务器与客户端的时间差（毫秒），用于后续时间同步
    player["serverClientTimeDiff"] = int(time.time() * 1000) - int(res_packet.obj.serverTimeStamp)
    # 保存VIP等级
    player['vipLevel'] = res_packet.obj.info.vipLevel

    # 根据VIP等级设置冲击技能等级（业务规则）
    if player['vipLevel'] >= 4 and player['vipLevel'] < 8:
        player["shock_level"] = 1  # 冲击等级1
        player['shock_level_skillid'] = 100001  # 对应技能ID
    elif player['vipLevel'] >= 8 and player['vipLevel'] < 10:
        player["shock_level"] = 2
        player['shock_level_skillid'] = 100002
    elif player['vipLevel'] >= 10 and player['vipLevel'] < 11:
        player["shock_level"] = 3
        player['shock_level_skillid'] = 100003
    elif player['vipLevel'] >= 11:
        player["shock_level"] = 4
        player['shock_level_skillid'] = 100004

    # 保存玩家最大炮倍（捕鱼游戏核心参数）
    player["maxBattery"] = res_packet.obj.maxBattery


def Login_BackLoginRes(player, res_packet):
    """
    处理后台登录响应（Login_BackLoginRes）
    功能：重新登录时更新玩家UID和服务器-客户端时间差

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象
    """
    player["uid"] = res_packet.obj.uid  # 更新UID
    # 重新计算时间差（确保时间同步）
    player["serverClientTimeDiff"] = int(time.time() * 1000) - int(res_packet.obj.serverTimeStamp)


def Login_RegistRes(player, res_packet):
    """
    处理注册响应（Login_RegistRes）
    功能：注册成功后保存玩家UID

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象
    """
    player["uid"] = res_packet.obj.uid


def Room_EnterRoomRes(player, res_packet):
    """
    处理进入房间响应（Room_EnterRoomRes）
    功能：获取游戏服务器IP/端口，建立游戏连接并启动游戏数据接收协程

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含游戏服务器IP和端口
    """
    # 映射游戏服务器IP（外网→内网），无映射则使用原IP
    if res_packet.obj.ip in room_id_dic:
        player["game_ip"] = room_id_dic[res_packet.obj.ip]
    else:
        player["game_ip"] = res_packet.obj.ip

    # 保存游戏服务器端口
    player["game_port"] = res_packet.obj.port

    # 连接游戏服务器
    player.connectGame(player["game_ip"], player["game_port"])
    # 启动游戏数据接收协程（异步接收游戏服务器消息）
    player["receive_game_greenlet"] = gevent.spawn(utils.recGameCoroutine, player)
    # player["heartbeat_game_greenlet"] = gevent.spawn(utils.heartbeatGameCoroutine, player)


#  进入房间之后请求鱼信息
def CatchFish_FishInfoRes(player, res_packet):
    """
    处理鱼信息响应（CatchFish_FishInfoRes）
    功能：初始化房间内鱼的信息，记录鱼配置ID、鱼实例ID及过期时间

    参数说明：
    :param player: 玩家对象（normal_fish_ids存储鱼信息）
    :param res_packet: 响应数据包对象，包含房间内所有鱼的列表
    """
    for fish in res_packet.obj.fishes:
        # 设置鱼的过期时间（当前时间+60秒），避免内存中残留无效鱼信息
        expired_time = time.perf_counter() + 60
        # 存储格式：{excelId: [fishId, expired_time]}
        player["normal_fish_ids"][fish.excelId] = [fish.fishId, expired_time]

    # 日志输出房间鱼表（便于调试）
    logger.info(f"房间鱼表：{player['normal_fish_ids']}")


# 出生鱼同步协议
def CatchFish_FishBornSync(player, res_packet):
    """
    处理鱼出生同步（CatchFish_FishBornSync）
    功能：新增出生鱼的信息，更新鱼实例ID和过期时间，记录最后出生的鱼配置ID

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含新出生的鱼列表
    """
    for fish in res_packet.obj.fishes:
        # 设置60秒过期时间
        expired_time = time.perf_counter() + 60
        # 更新鱼信息（覆盖/新增）
        player["normal_fish_ids"][fish.excelId] = [fish.fishId, expired_time]
        # 记录最后出生的鱼配置ID（用于后续操作，如打炮）
        player["last_fish_excelid"] = fish.excelId


# 当鱼死亡时（普通鱼），从player["normal_fish_ids"]中删除对应的鱼信息
def CatchFish_FishDeadSync(player, res_packet):
    """
    处理普通鱼死亡同步（CatchFish_FishDeadSync）
    功能：从内存中删除死亡鱼的信息（根据鱼实例ID匹配）

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含死亡鱼的实例ID
    """
    keys = []
    # 遍历鱼列表，找到匹配死亡鱼ID的配置ID
    for k, v in player["normal_fish_ids"].items():
        if v == res_packet.obj.fishId:
            keys.append(k)

    # 批量删除死亡鱼的信息（避免遍历时修改字典）
    for k in keys:
        del player["normal_fish_ids"][k]


def CatchFish_SitDownRes(player, res_packet):
    """
    处理坐下响应（CatchFish_SitDownRes）
    功能：更新玩家坐下后的核心状态，包括时间差、鱼信息、道具技能等级、房间位置等

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含坐下后的房间状态
    """
    # 更新服务器-客户端时间差（如果返回当前时间）
    if res_packet.obj.HasField('currentTime'):
        player["serverClientTimeDiff"] = int(time.time() * 1000) - int(res_packet.obj.currentTime)

    # 初始化房间内鱼信息（简化存储：仅记录鱼实例ID）
    for fish in res_packet.obj.fishes:
        player["normal_fish_ids"][fish.excelId] = fish.fishId

    # 更新道具技能等级信息
    if res_packet.obj.HasField('itemSkillLevelInfo'):
        for item in res_packet.obj.itemSkillLevelInfo.levels:
            player['itemSkillLevelInfo'][item.itemId] = item.level

    # 更新玩家房间内状态（炮倍、战神ID、位置）
    for unit in res_packet.obj.units:
        if unit.userInfo.uid == player["uid"]:
            player['batteryCurMul'] = unit.batteryCurMul  # 当前炮倍
            player['warGodId'] = unit.warGodId  # 战神ID
            player['room_position'] = unit.position  # 房间位置

    # 更新神器能量进度
    if res_packet.obj.HasField('energyProgress'):
        player['artifact_energyProgress'] = res_packet.obj.energyProgress


# 处理特殊鱼（如 Bingo 猪、世界 BOSS）死亡时的删除逻辑，与普通鱼类似，但额外包含领取奖励的逻辑
def CatchFish_Special_DeadSync(player, res_packet):
    """
    处理特殊鱼死亡同步（CatchFish_Special_DeadSync）
    功能：
    1. 删除死亡特殊鱼的信息
    2. 根据特殊鱼类型异步领取对应奖励（Bingo猪/世界BOSS）

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含特殊鱼死亡信息和协议名称
    """
    # 第一步：删除死亡特殊鱼的信息（逻辑同普通鱼）
    keys = []
    for k, v in player["normal_fish_ids"].items():
        if v == res_packet.obj.fishId:
            keys.append(k)

    for k in keys:
        del player["normal_fish_ids"][k]

    # 第二步：根据特殊鱼类型处理奖励领取
    # Bingo猪死亡：分步骤领取奖励（延迟执行，模拟真实玩家操作）
    if res_packet.getname() == "CatchFish_BingoPigFishDeadSync":
        def getBingoPigAward(player):
            # 领取击杀伤害奖励
            player.sendPacket("CatchFish_BingoPigFishKillDamageAwardReq", {"code": 1})
            gevent.sleep(4)  # 延迟4秒
            # 领取Bingo猪活动结算奖励
            player.sendPacket("ActPro_BingoPigActSettlementReq", {"ver": 1})
            gevent.sleep(8)  # 延迟8秒
            # 领取Bingo猪阵营奖励
            player.sendPacket("ActPro_BingoPigActRecvCampAwardReq", {"ver": 1})

        # 启动协程执行奖励领取（非阻塞）
        gevent.spawn(getBingoPigAward, player)

    # 世界BOSS死亡：领取击杀伤害奖励
    if res_packet.getname() == "CatchFish_WorldBossFishDeadSync":
        def getWorldBossAward(player):
            player.sendPacket("CatchFish_WorldBossFishKillDamageAwardReq", {"code": 1})

        gevent.spawn(getWorldBossAward, player)


def Room_SrvListRes(player, res_packet):
    """
    处理房间服务器列表响应（Room_SrvListRes）
    功能：保存可用的房间服务器ID列表

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含服务器ID列表
    """
    player["room_srv_list"] = []
    for item in res_packet.obj.items:
        player["room_srv_list"].append(item.serverId)


def Room_SrvListRoomRes(player, res_packet):
    """
    处理房间列表响应（Room_SrvListRoomRes）
    功能：保存可用的房间ID列表

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含房间ID列表
    """
    player["room_id_list"] = []
    for item in res_packet.obj.items:
        player["room_id_list"].append(item.roomId)


def Room_JoinRoomRes(player, res_packet):
    """
    处理加入房间响应（Room_JoinRoomRes）
    功能：获取游戏服务器IP/端口，建立游戏连接并启动数据接收+心跳协程

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含游戏服务器IP和端口
    """
    # IP映射（外网→内网）
    if res_packet.obj.ip in room_id_dic:
        player["game_ip"] = room_id_dic[res_packet.obj.ip]
    else:
        player["game_ip"] = res_packet.obj.ip

    # 保存端口
    player["game_port"] = res_packet.obj.port

    # 连接游戏服务器
    player.connectGame(player["game_ip"], player["game_port"])
    # 启动游戏数据接收协程
    player["receive_game_greenlet"] = gevent.spawn(utils.recGameCoroutine, player)
    # 启动游戏心跳协程（维持游戏连接）
    player["heartbeat_game_greenlet"] = gevent.spawn(utils.heartbeatGameCoroutine, player)


def CatchFish_AllItemCountRes(player, res_packet):
    """
    处理道具数量响应（CatchFish_AllItemCountRes）
    功能：更新玩家所有道具的数量

    参数说明：
    :param player: 玩家对象（itemCount存储道具数量）
    :param res_packet: 响应数据包对象，包含道具列表和数量
    """
    for item in res_packet.obj.items:
        player["itemCount"][item.excelId] = item.count


def CatchFish_UsePropItemSync(player, res_packet):
    """
    处理使用道具同步（CatchFish_UsePropItemSync）
    功能：更新玩家使用道具后的技能计数和道具剩余数量

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含使用道具的玩家UID、道具ID、数量等
    """
    # 仅处理当前玩家的道具使用事件
    if res_packet.obj.uid == player["uid"]:
        # 获取疯狂技能计数数组长度
        field_length = len(res_packet.obj.crazyTypeInfo.skillCntArr)
        # 保存前3个技能计数（业务规则）
        if field_length == 3:
            player['skillCntArr_1'] = res_packet.obj.crazyTypeInfo.skillCntArr[0]
            player['skillCntArr_2'] = res_packet.obj.crazyTypeInfo.skillCntArr[1]
            player['skillCntArr_3'] = res_packet.obj.crazyTypeInfo.skillCntArr[2]

        # 更新道具剩余数量
        player["itemCount"][res_packet.obj.itemId] = res_packet.obj.itemCount


def CatchFish_UseCrazyskillSync(player, res_packet):
    """
    处理使用疯狂技能同步（CatchFish_UseCrazyskillSync）
    功能：更新玩家使用疯狂技能后的技能计数

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含技能计数数组
    """
    # 仅处理当前玩家的技能使用事件
    if res_packet.obj.uid == player["uid"]:
        field_length = len(res_packet.obj.skillCntArr)
        # 保存前3个技能计数
        if field_length == 3:
            player['skillCntArr_1'] = res_packet.obj.skillCntArr[0]
            player['skillCntArr_2'] = res_packet.obj.skillCntArr[1]
            player['skillCntArr_3'] = res_packet.obj.skillCntArr[2]


# Bingo猪逃脱时删除
def CatchFish_BingoPigFishEscapeSync(player, res_packet):
    """
    处理Bingo猪逃脱同步（CatchFish_BingoPigFishEscapeSync）
    功能：
    1. 删除逃脱Bingo猪的信息
    2. 异步领取Bingo猪逃脱后的奖励（延迟执行）

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含逃脱鱼的实例ID
    """
    # 第一步：删除逃脱鱼的信息
    keys = []
    for k, v in player["normal_fish_ids"].items():
        if v == res_packet.obj.fishId:
            keys.append(k)
    for k in keys:
        del player["normal_fish_ids"][k]

    # 第二步：异步领取逃脱奖励
    def getBingoPigAward2(player):
        gevent.sleep(5)  # 延迟5秒
        player.sendPacket("ActPro_BingoPigActSettlementReq", {"ver": 1})  # 结算奖励
        gevent.sleep(4)  # 延迟4秒
        player.sendPacket("ActPro_BingoPigActRecvCampAwardReq", {"ver": 1})  # 阵营奖励

    gevent.spawn(getBingoPigAward2, player)


# 处理特殊鱼逃脱时的删除逻辑（类似死亡，鱼从场景中消失）
def CatchFish_WorldBossFishEscapeSync(player, res_packet):
    """
    处理世界BOSS逃脱同步（CatchFish_WorldBossFishEscapeSync）
    功能：删除逃脱世界BOSS的信息

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含逃脱鱼的实例ID
    """
    keys = []
    for k, v in player["normal_fish_ids"].items():
        if v == res_packet.obj.fishId:
            keys.append(k)
    for k in keys:
        del player["normal_fish_ids"][k]


def CatchFish_PacketMessageSync(player, res_packet):
    """
    处理数据包消息同步（CatchFish_PacketMessageSync）
    功能：更新玩家的神器能量进度

    参数说明：
    :param player: 玩家对象
    :param res_packet: 响应数据包对象，包含神器信息列表
    """
    if len(res_packet.obj.artifactInfos) > 0:
        for artifactInfo in res_packet.obj.artifactInfos:
            # 仅更新当前玩家的神器能量
            if artifactInfo.uid == player["uid"]:
                player['artifact_energyProgress'] = artifactInfo.energyProgress
                break


def ActivityNew_ActGeneralRes(player, res_packet):
    """
    处理通用活动响应（ActivityNew_ActGeneralRes）
    功能：解析天神活动信息，根据天神等级设置神器等级

    参数说明：
    :param player: 玩家对象（holyBeastStart_level存储天神等级，artifact_level存储神器等级）
    :param res_packet: 响应数据包对象，包含活动JSON内容
    """
    # 仅处理登录大厅预加载的天神信息（msg_2_1312_3为固定标识）
    if res_packet.obj.actmsgcode == "msg_2_1312_3":
        # 解析JSON格式的活动内容
        content = json.loads(res_packet.obj.content)
        if 'data' in content and 'infoArr' in content['data']:
            # 遍历天神信息，存储天神等级（格式：401→等级，402→等级...）
            for info in content['data']['infoArr']:
                num_str = str(info[0])
                player['holyBeastStart_level'][int(num_str[:3])] = int(num_str[-2:])

        # 根据天神等级设置神器等级（业务规则）
        # 4个天神均达到对应等级，解锁神器等级
        if (player['holyBeastStart_level'][401] >= 1 and
                player['holyBeastStart_level'][402] >= 1 and
                player['holyBeastStart_level'][403] >= 1 and
                player['holyBeastStart_level'][404] >= 1):
            player['artifact_level'] = 1

        if (player['holyBeastStart_level'][401] >= 3 and
                player['holyBeastStart_level'][402] >= 3 and
                player['holyBeastStart_level'][403] >= 3 and
                player['holyBeastStart_level'][404] >= 3):
            player['artifact_level'] = 2

        if (player['holyBeastStart_level'][401] >= 6 and
                player['holyBeastStart_level'][402] >= 6 and
                player['holyBeastStart_level'][403] >= 6 and
                player['holyBeastStart_level'][404] >= 6):
            player['artifact_level'] = 3

        if (player['holyBeastStart_level'][401] >= 10 and
                player['holyBeastStart_level'][402] >= 10 and
                player['holyBeastStart_level'][403] >= 10 and
                player['holyBeastStart_level'][404] >= 10):
            player['artifact_level'] = 4


# 通用处理 鱼死亡、逃离 -> 删除'
def common_delete_fish_id(player, res_name, res_packet):
    """
    通用鱼信息删除函数
    功能：
    1. 校验死亡协议的完整性（必需字段）
    2. 根据鱼实例ID匹配鱼配置ID
    3. 从内存中删除对应鱼的信息
    4. 异常捕获，避免单个鱼处理失败影响整体流程

    参数说明：
    :param player: 玩家对象
    :param res_name: 响应协议名称（用于日志）
    :param res_packet: 响应数据包对象，包含鱼死亡信息
    """
    # 完整死亡协议必需的字段列表（缺一不可）
    required_fields = ['fishId', 'curBatteryMult', 'items', 'fishDeadOpt', 'awardCoin']

    try:
        # 第一步：校验必需字段是否存在
        for field in required_fields:
            if not (hasattr(res_packet.obj, field) and res_packet.obj.HasField(field)):
                logger.info(f"消息{res_name}缺少必需字段{field}，跳过处理")
                return  # 缺少任一字段直接返回

        logger.info(f"处理完整的死亡同步协议：{res_name}, 死亡同步包内容：{res_packet.obj}")

        # 第二步：获取鱼实例ID
        fish_id = res_packet.obj.fishId
        fish_excel_id = None

        # 第三步：尝试直接获取鱼配置ID（部分协议直接返回）
        try:
            if hasattr(res_packet.obj, 'fishExcelId') and res_packet.obj.HasField('fishExcelId'):
                fish_excel_id = res_packet.obj.fishExcelId
        except:
            pass

        # 第四步：未直接获取则通过鱼实例ID匹配配置ID
        if fish_excel_id is None:
            for excel_id, value_list in player["normal_fish_ids"].items():
                if len(value_list) > 0 and value_list[0] == fish_id:
                    fish_excel_id = excel_id
                    logger.info(f"通过fishID:{fish_id}, 匹配到对应的fishExcelId：{fish_excel_id}")
                    break

        # 第五步：删除匹配到的鱼信息
        if fish_excel_id is not None and fish_excel_id in player["normal_fish_ids"]:
            del player["normal_fish_ids"][fish_excel_id]
            logger.info(f"删除fishExcelId={fish_excel_id}（对应fishId={fish_id}）")

    except Exception as e:
        # 异常捕获，记录详细日志（包含鱼ID和异常栈）
        logger.error(
            f"common_delete_fish_id函数：处理消息{res_name}时异常（fishId={getattr(res_packet.obj, 'fishId', '未知')}），异常信息：{e}",
            exc_info=True
        )


def set_fish_leave_time(player):
    """
    鱼信息过期清理函数
    功能：自动删除存活超过40秒的鱼信息（特殊鱼除外），避免内存泄漏

    参数说明：
    :param player: 玩家对象（normal_fish_ids存储鱼信息）
    """
    # 特殊鱼列表：不参与过期清理（可单独设置存活时间）
    special_list = []
    current_time = time.perf_counter()  # 当前高精度时间
    to_delete = []  # 待删除的鱼配置ID列表

    # 遍历所有鱼信息，判断是否过期
    for fish_excel_id, value_list in player["normal_fish_ids"].items():
        # 特殊鱼跳过检查
        if fish_excel_id in special_list:
            continue

        # 反推鱼的真实出生时间（原过期时间-60秒）
        original_expired_time = value_list[1]
        born_time = original_expired_time - 60

        # 计算鱼的存活时间
        survival_time = current_time - born_time
        # 存活超过40秒标记为过期
        is_expired = survival_time > 40

        if is_expired:
            to_delete.append(fish_excel_id)  # 加入待删除列表

    # 批量删除过期鱼信息并记录日志
    for excel_id in to_delete:
        if excel_id in player["normal_fish_ids"]:
            del player["normal_fish_ids"][excel_id]
            logger.info(f"鱼{excel_id}因存活超过40秒，已被自动删除")


# 协议处理映射字典：协议名称 → 处理函数
# 核心作用：根据响应协议名称，自动调用对应的处理函数
HANDLES = {
    "Login_LoginRes": Login_LoginRes,
    "Login_RegistRes": Login_RegistRes,
    "CatchFish_FishInfoRes": CatchFish_FishInfoRes,
    "CatchFish_FishBornSync": CatchFish_FishBornSync,
    "CatchFish_FishDeadSync": CatchFish_FishDeadSync,
    "Room_EnterRoomRes": Room_EnterRoomRes,
    "CatchFish_SitDownRes": CatchFish_SitDownRes,
    "Login_BackLoginRes": Login_BackLoginRes,
    "Room_SrvListRes": Room_SrvListRes,
    "Room_SrvListRoomRes": Room_SrvListRoomRes,
    "Room_JoinRoomRes": Room_JoinRoomRes,
    "CatchFish_AllItemCountRes": CatchFish_AllItemCountRes,
    "CatchFish_UsePropItemSync": CatchFish_UsePropItemSync,
    "CatchFish_UseCrazyskillSync": CatchFish_UseCrazyskillSync,
    "CatchFish_BingoPigFishEscapeSync": CatchFish_BingoPigFishEscapeSync,
    "CatchFish_WorldBossFishEscapeSync": CatchFish_WorldBossFishEscapeSync,
    "CatchFish_PacketMessageSync": CatchFish_PacketMessageSync,
    "ActivityNew_ActGeneralRes": ActivityNew_ActGeneralRes
}


def xxx():

    return HANDLES
