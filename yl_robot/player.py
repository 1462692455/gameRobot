# -*- coding: UTF-8 -*-
from gevent import monkey;

monkey.patch_all()
import time
import tasks
import logging
import random
import gevent
from locust.exception import InterruptTaskSet

logging.basicConfig(level=logging.DEBUG, format='%(asctime)s: %(message)s', datefmt='%H:%M:%S')


class player:
    def __init__(self, host="", loadtest=False, environment=None):
        self.__loadtest = loadtest
        self.__data = {}
        self.__action = {}
        self.__logger = logging.getLogger()
        self.__taskqueue = []
        self.__taskqueueindex = 0
        self.__taskqueuetimestamp = 0
        self.__data['host'] = host
        self.__data['locust_env'] = environment
        self.__data["hall_socket"] = None
        self.__data["game_socket"] = None
        self.__data["hall_inputbuf"] = b''
        self.__data["game_inputbuf"] = b''
        self.__data[
            "hall_sendpackets"] = []  # [(sendpacket_name,sendpacket,"hall",time.time(), time.perf_counter(),exception)]
        self.__data[
            "game_sendpackets"] = []  # [(sendpacket_name,sendpacket,"game",time.time(), time.perf_counter(),exception)]
        self.__data["hall_waitpacket"] = None
        self.__data["game_waitpacket"] = None
        self.__data["heartbeat_on"] = True
        self.__data["heartbeat_greenlet"] = None
        self.__data["heartbeat_game_on"] = True
        self.__data["heartbeat_game_greenlet"] = None
        self.__data["receive_hall_on"] = True
        self.__data["receive_hall_greenlet"] = None
        self.__data["receive_game_on"] = True

        self.__data['leave_room'] = True

        self.__data["receive_game_greenlet"] = None
        self.__data["account"] = ""
        self.__data["uid"] = 0
        self.__data["hall_ip"] = ""
        self.__data["hall_port"] = 0
        self.__data["game_ip"] = ""
        self.__data["game_port"] = 0
        self.__data["password"] = "16d7a4fca7442dda3ad93c9a726597e4"  # test1234
        self.__data["serverClientTimeDiff"] = 0
        self.__data["normal_fish_ids"] = {}  # {fishId:excelId} # use CatchFish_BulletHitFishReq
        self.__data["special_fish_ids"] = {}  # {fishId:excelId} # not use CatchFish_BulletHitFishReq
        self.__data["special_fish_excelid"] = {}  # {excelId:{"hitPacket":"CatchFish_HitCrabFishReq","fishId":10000004}}
        self.__data['batteryCurMul'] = 0  # 玩家当前炮倍数
        self.__data['fish_id_hundred'] = 0  # 当前渔场鱼的百分位值表示:0,1,2,3,4,5
        self.__data['room_bulletId'] = 1000  # 渔场子弹起始id
        self.__data['room_position'] = 0  # 玩家渔场座位信息
        self.__data['itemCount'] = {}  # 物品数量表 {itemId:count}
        self.__data['last_shock_time'] = 0  # 上次使用狂暴道具时间
        self.__data['shock_level'] = 0  # 玩家可以使用的最高狂暴等级
        self.__data['shock_level_skillid'] = 1  # 玩家可以使用的最高狂暴等级的技能id

    def loadtest(self):
        return self.__loadtest

    def log(self, message):
        self.__logger.debug(message)

    def quit(self):
        self.taskqueue_cleanup()
        self.__data["heartbeat_on"] = False
        if self.__data["heartbeat_greenlet"] is not None:
            self.__data["heartbeat_greenlet"].kill()
            self.__data["heartbeat_greenlet"] = None
        self.__data["heartbeat_game_on"] = False
        if self.__data["heartbeat_game_greenlet"] is not None:
            self.__data["heartbeat_game_greenlet"].kill()
            self.__data["heartbeat_game_greenlet"] = None
        self.__data["receive_game_on"] = False
        if self.__data["receive_game_greenlet"] is not None:
            self.__data["receive_game_greenlet"].kill()
            self.__data["receive_game_greenlet"] = None
        self.__data["receive_hall_on"] = False
        if self.__data["receive_hall_greenlet"] is not None:
            self.__data["receive_hall_greenlet"].kill()
            self.__data["receive_hall_greenlet"] = None
        gevent.sleep(1)
        if self.__data['game_socket'] != None:
            self.__data['game_socket'].close()
            self.__data['game_socket'] = None
        if self.__data['hall_socket'] != None:
            self.__data['hall_socket'].close()
            self.__data['hall_socket'] = None
        self.__action = {}
        self.__data["normal_fish_ids"] = {}
        self.__data["special_fish_ids"] = {}
        self.__data["special_fish_excelid"] = {}

    def __getitem__(self, name):
        if name in self.__data and self.__data[name] != None:
            return self.__data[name]
        else:
            return None

    def __setitem__(self, name, value):
        self.__data[name] = value
        return self.__data[name]

    def __getattr__(self, name):
        if name in self.__action:
            func = self.__action[name].run
        elif name in tasks.__all__:
            self.__action[name] = eval('tasks.%s(self)' % (name))
            func = self.__action[name].run
        elif name in tasks.actions.__all__:
            self.__action[name] = eval('tasks.actions.%s(self)' % (name))
            func = self.__action[name].run
        else:
            if self.loadtest():
                request_meta = {
                    "request_type": "internal",
                    "name": "script_error",
                    "start_time": time.time(),
                    "response_length": 0,
                    "response": None,
                    "context": {},
                    "exception": Exception("player action: " + name + " not defined!"),
                    "response_time": 0
                }
                self.__data['locust_env'].events.request.fire(**request_meta)
                raise InterruptTaskSet("Task failed due to an error")
            else:
                raise Exception("player action: " + name + " not defined!")

        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
            except Exception as e:
                if self.loadtest():
                    request_meta = {
                        "request_type": "internal",
                        "name": "error",
                        "start_time": time.time(),
                        "response_length": 0,
                        "response": None,
                        "context": {},
                        "exception": e,
                        "response_time": 0
                    }
                    self.__data['locust_env'].events.request.fire(**request_meta)
                    raise InterruptTaskSet("Task failed due to an error")
                else:
                    raise
            return result

        return wrapper

    def taskqueue_append(self, taskname, duration_time, *args):
        self.__taskqueue.append((taskname, duration_time, args))

    def taskqueue_cleanup(self):
        self.__taskqueue = []
        self.__taskqueueindex = 0
        self.__taskqueuetimestamp = 0

    def taskqueue_freeze(self, taskname, *args):
        self.__taskqueue.append((taskname, -1, args))

    def taskqueue_execute(self):
        if len(self.__taskqueue) == 0:
            return
        elif len(self.__taskqueue) == 1:
            result = self.__getattr__(self.__taskqueue[0][0])(*self.__taskqueue[0][2])
            return result
        else:
            result = self.__getattr__(self.__taskqueue[self.__taskqueueindex][0])(
                *self.__taskqueue[self.__taskqueueindex][2])
            queuelen = len(self.__taskqueue)
            if queuelen == 0:
                return
            if self.__taskqueue[self.__taskqueueindex][1] > 0:  # execute for duration_time
                if self.__taskqueuetimestamp == 0:  # execute first time
                    self.__taskqueuetimestamp = time.perf_counter()
                else:
                    total_time = int(time.perf_counter() - self.__taskqueuetimestamp)
                    if total_time >= self.__taskqueue[self.__taskqueueindex][1]:  # queue index + 1
                        if self.__taskqueueindex >= (queuelen - 1):
                            self.__taskqueueindex = 0
                        else:
                            self.__taskqueueindex += 1
                        self.__taskqueuetimestamp = 0
            elif self.__taskqueue[self.__taskqueueindex][1] < 0:  # freeze to action
                taskname = self.__taskqueue[self.__taskqueueindex][0]
                taskargs = self.__taskqueue[self.__taskqueueindex][2]
                self.taskqueue_cleanup()
                self.__taskqueue.append((taskname, 0, taskargs))
            else:  # execute once
                if self.__taskqueueindex >= (queuelen - 1):
                    self.__taskqueueindex = 0
                else:
                    self.__taskqueueindex += 1
            return result