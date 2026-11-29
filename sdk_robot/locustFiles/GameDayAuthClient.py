# -*- coding: utf-8 -*-
# @File: game_day_authClient.py
# @Date: 2026/1/28 18:22
# @Email: <zhoulei@66y.com>
# @Describe: sdk 2025春节容灾演练压测脚本-authClient
"""
game_day_authClient.py - SDK authClient接口压测脚本（2025春节容灾演练专用）
功能概述：
1. 基于Locust框架实现authClient核心接口的性能压测
2. 模拟真实业务流程：手机号一键登录 → 实名认证 → 设备信息上报
3. 支持API请求加密、动态生成唯一参数（手机号、trace_id等）
4. 集成Redis生成唯一手机号，避免压测数据重复
"""
# 导入Locust核心模块：task装饰器（定义压测任务）、constant（固定等待时间）
from locust import task, constant
# 导入自定义的SDK游戏用户基类（包含加密请求、响应处理等能力）
from locustfiles.SdkGameUser import SdkGameUser

# 导入参数生成工具（生成trace_id、手机号、身份证号等）
from tools import param_helper
# 导入Redis工具类（生成唯一手机号）
from tools.redis_tool import RedisTool


class GameDayAuthClient(SdkGameUser):
    """
    authClient接口压测用户类（继承自SdkGameUser）
    适配2025春节容灾演练场景，模拟真实用户调用authClient核心接口
    """
    # 压测任务执行间隔：固定1秒（每执行完一次任务等待1秒）
    wait_time = constant(1)

    # 压测目标地址：SDK yace02内网IP
    host = "http://172.16.0.229:8081"

    # 应用配置：固定的app_id和app_secret（对应测试环境）
    app_id = "1007"
    app_secret = "p072359om63tue1"

    # 实例化Redis工具类（用于生成唯一手机号）
    redis = RedisTool()

    def __init__(self, environment):
        """
        初始化压测用户实例
        参数：
            environment: Locust运行环境对象（包含runner、stats等核心属性）
        """
        # 调用父类构造函数，初始化基础属性
        super().__init__(environment)

    def _build_headers(self, base_headers: dict) -> dict:
        """
        构建通用请求头（在基础头信息上添加时间戳和追踪ID）
        参数：
            base_headers (dict): 基础请求头字典
        返回：
            dict: 包含timestamp和trace_id的完整请求头
        """
        # 复制基础头信息，避免修改原字典
        headers = base_headers.copy()
        # 添加动态生成的时间戳（带随机毫秒）
        headers.update({
            "timestamp": param_helper.random_timestamp(),
            # 添加唯一追踪ID（用于请求链路追踪）
            "trace_id": param_helper.random_trace_id()
        })
        return headers

    # Client Header
    def _client_headers(self):
        """
        构建客户端（Client）侧的请求头（authClient接口专用）
        返回：
            dict: 包含app_id、version、Content-Type等的完整请求头
        """
        return self._build_headers({
            "app_id": self.app_id,          # 应用ID
            "version": "0.0.1",             # 客户端版本
            "Content-Type": "application/json"  # 请求体格式
        })

    # Server Header
    def _server_headers(self):
        """
        构建服务端（Server）侧的请求头（预留，当前未使用）
        返回：
            dict: 包含appSecret、clientIp等的服务端请求头
        """
        return {
            "Content-Type": "application/json",
            "app_id": self.app_id,
            "appSecret": self.app_secret,
            "clientIp": "127.0.0.1",
        }

    # 业务接口-登录（authClient核心接口）
    def login(self, login_type: int = 101, channel_appid: str = None, param_data: dict = None):
        """
        通用登录方法（authClient核心接口：accountLoginReq）
        参数：
            login_type (int): 登录类型（对应SDK的loginType），默认101，支持100（一键登录）/101/201
            channel_appid (str): 渠道ID，如"sdk_android_official_01"
            param_data (dict): 登录核心参数（如一键登录的code、carrier等）
        返回：
            dict: 登录成功返回result字段内容，失败返回空字典
        """
        # 开启API请求加密（请求体AES加密，响应体解密）
        self.is_api_encrypted = True
        # 登录接口URL
        url = "/authClient/v1/account/accountLoginReq"

        # 登录请求体（payload）
        payload = {
            "loginType": login_type,        # 登录类型
            "paramData": param_data,        # 登录核心参数
            "appId": self.app_id,           # 应用ID
            "os_name": "android",           # 操作系统类型
            "company_id": "01",             # 公司ID
            "channel_appid": channel_appid, # 渠道ID
            "sub_appid": "10071001",        # 子应用ID
            "app_channel": "sdk_android",   # 应用渠道
            # 日志信息（模拟真实客户端上报的设备/环境信息）
            "logInfo": {
                "country": "0",
                "account_type": "phone",
                "app_version": "0.0.1",
                "login_type": "phone_vc",
                "app_package": "com.ykss.bydwj",
                "is_jailbreak": 0,
                "build_serial": "unknown",
                "login_way": "manual",
                "cpu_abi": "arm64-v8a",
                "province": "0",
                "device_ua": "Mozilla/5.0 (Linux; Android 16; V2339FA Build/BP2A.250605.031.A3; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/138.0.7204.179 Mobile Safari/537.36",
                "app_pkg": "10071001_official_00_1",
                "app_id": self.app_id,
                "login_id": "55427195-452a-4c8c-9069-fee0be69be2c",
                "device_id": "3CQgna9PbTcmtdE9kV5s7g",
                "device_ip": "10.20.4.226",
                "app_channel": channel_appid,
                "login_num": 1,
                "device_id_obj": {
                    "deviceid": "3CQgna9PbTcmtdE9kV5s7g",
                    "oaid": "818162298a70db0919f713ae80285dd8c2120b9e66f66f69f619b39756439a83",
                    "buildserial": "unknown",
                    "devicebrand": "vivo",
                    "model": "V2339FA",
                    "tdid": "B1F1347C7940B583EC2AD891E2CCDCDD5F5C04FC",
                    "cdid": "81000019bdb245dd968eaa167c000003",
                    "device_ua": "Mozilla/5.0 (Linux; Android 16; V2339FA Build/BP2A.250605.031.A3; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/138.0.7204.179 Mobile Safari/537.36",
                },
                "region": "CN",
                "device_model": "V2339FA",
                "city": "内网IP",
                "sub_appid": "10071001",
                "platform": "mobile",
                "rom": "vivo-OriginOS 6",
                "channel_appid": "sdk_android_official_01",
                "os_api": 36,
                "sdk_version": "0.26.0",
                "oaid": "818162298a70db0919f713ae80285dd8c2120b9e66f66f69f619b39756439a83",
                "trace_id": "81000019bfd6f1f4f9bb06eeea400000",
                "company_id": "yiquwan",
                "app_pkg_default": "10071001_official_00_1",
                "os_version": "16",
                "time_zone": "Asia/Shanghai",
                "environment": "QA",
                "device_brand": "vivo",
                "os_name": "android",
                "network_type": "wifi",
                "android_id": "12d0cd1400280e03"
            }
        }

        # 发送加密的POST请求（使用自定义的rest_request方法）
        with self.rest_request("POST", url, json=payload, headers=self._client_headers()) as resp:
            # 处理响应（解密+校验errorCode）
            result = self.handle_response(resp)
            # 校验业务返回码，非0则标记为失败
            if result.get("errorCode") != 0:
                resp.failure(f"{login_type}方式登录失败: {result}")
                return {}

        # 返回登录结果中的result字段（包含token、sdkOpenId等关键信息）
        return result.get('result', {})

    # 业务接口，实名认证（使用手机号一键登录的token，authClient非核心接口）
    def realNameAuth(self, token, channel_appid):
        """
        实名认证接口（realNameAuthReq）
        参数：
            token (str): 登录成功返回的token
            channel_appid (str): 渠道ID
        返回：
            bool: 认证成功返回True，失败返回False
        """
        # 开启API请求加密
        self.is_api_encrypted = True
        # 实名认证接口URL
        url = "/authClient/v1/verify/realNameAuthReq"
        payload = {
            "appId": self.app_id,           # 应用ID
            "os_name": "android",           # 操作系统
            "channel_appid": channel_appid, # 渠道ID
            "company_id": "01",             # 公司ID
            "idCard": param_helper.generate_id_card(),  # 随机生成身份证号
            "idName": param_helper.genrate_name(),      # 随机生成姓名
            "logInfo": {                    # 日志信息
                "verify_page": 2,
                "verify_type": 1
            },
            "token": token                  # 登录token
        }

        # 发送实名认证请求
        with self.rest_request("POST", url, json=payload, headers=self._client_headers()) as resp:
            # 处理响应
            result = self.handle_response(resp)
            # 校验业务返回码
            if result.get("errorCode") != 0:
                resp.failure(f"实名认证错误: {result}")
                return False
        return True

    # 获取Device信息
    def reportDeviceInfo(self):
        """
        设备信息上报接口（reportClient/deviceInfo/get）
        返回：
            bool: 上报成功返回True，失败返回False
        """
        # 开启API请求加密
        self.is_api_encrypted = True
        # 设备信息接口URL（独立的上报服务地址）
        url = "http://172.16.0.229:8085/reportClient/v1/deviceInfo/get"
        payload = {
            "appId": self.app_id,           # 应用ID
            "os_name": "android",           # 操作系统
            "company_id": "01",             # 公司ID
            "param_data": {                 # 设备参数
                "buildserial": "MIG2304123456789",
                "devicebrand": "Xiaomi",
                "model": "Xiaomi 14 Pro",
                "oaid": "7a65d432-1cba-9876-5432-10abcdef9876",
                "vaid": "23456789-abcd-ef01-2345-6789abcdef01"
            }
        }

        # 发送设备信息请求
        with self.rest_request("POST", url, json=payload, headers=self._client_headers()) as resp:
            # 处理响应
            result = self.handle_response(resp)
            # 校验业务返回码
            if result.get("errorCode") != 0:
                resp.failure(f"获取Device信息错误: {result}")
                return False
        return True

    @task  # Locust任务装饰器，标记为压测核心任务
    def game_day_authClient(self):
        """
        容灾演练核心压测任务：模拟完整业务流程
        流程：生成唯一手机号 → 手机一键登录 → 实名认证 → 设备信息上报
        """
        # 1. 生成不重复的手机号（基于Redis原子自增，前缀194）
        phone = self.redis.gen_phone_number(redis_key="global:phone_number_client_20260128", prefix="194")

        # 2. 定义渠道ID
        channel_appid = 'sdk_android_official_01'

        # 3. 构造手机一键登录参数（code格式：6位随机数_手机号，carrier=2）
        param_data = {"code": f"{param_helper.random_digits_str(6)}_{phone}", "carrier": 2}
        # 调用登录接口（登录类型100：手机一键登录）
        result = self.login(login_type=100, channel_appid=channel_appid, param_data=param_data)

        # 4. 提取登录结果中的关键参数
        token = result.get('token', None)          # 登录token
        sdk_openid = result.get('sdkOpenId', None) # SDK唯一用户ID

        # 登录失败则终止当前任务
        if not token or not sdk_openid:
            return

        # 5. 执行实名认证（使用登录返回的token）
        real_name = self.realNameAuth(token=token, channel_appid=channel_appid)
        # 实名认证失败则终止当前任务
        if not real_name:
            return

        # 6. 执行设备信息上报
        report_device = self.reportDeviceInfo()