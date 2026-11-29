# -*- coding: utf-8 -*-
# @File: redis_tool.py
# @Date: 2025/12/16 19:02
# @Email: <zhoulei@66y.com>
# @Describe: Redis工具类，提供队列操作、集合操作、唯一ID生成等功能
"""
redis_tool.py - Redis操作工具类
功能概述：
1. 基于Redis实现去重队列（List+Set），支持手机号等数据的入队/出队操作
2. 提供Redis集合的基础操作（添加、随机获取）
3. 生成全局唯一的user_id和手机号（基于Redis原子自增）
4. 支持连接池配置，优化高并发场景下的Redis连接性能
"""
import redis  # Redis Python客户端


class RedisTool:
    """
    Redis操作工具类
    核心能力：
    - 去重队列操作（List存储顺序，Set保证唯一性）
    - 全局唯一ID生成（原子自增）
    - 手机号生成（前缀+自增后缀）
    """

    def __init__(
            self,
            host: str = "127.0.0.1",
            port: int = 6379,
            db: int = 0,
            password: str = None,
            key: str = "phone_queue",
            decode_responses: bool = True,
            max_connections: int = 5000,
    ):
        """
        初始化Redis工具类，创建Redis连接池和客户端
        参数：
            host (str): Redis服务器地址，默认127.0.0.1
            port (int): Redis端口，默认6379
            db (int): Redis数据库编号，默认0
            password (str): Redis密码，默认None（无密码）
            key (str): 队列基础键名，默认"phone_queue"
            decode_responses (bool): 是否自动解码响应为字符串，默认True
            max_connections (int): 连接池最大连接数，默认5000
        属性初始化：
            self.key: 队列基础键名
            self.user_id_key: 生成user_id的Redis键名
            self.phone_number_key: 生成手机号的Redis键名
            self.redis: Redis客户端实例（带连接池）
        """
        # 队列基础键名（用于拼接队列和集合键名）
        self.key = key
        # 生成user_id的Redis自增键（固定命名）
        self.user_id_key = "global:user_id_2026010722"
        # 生成手机号的Redis自增键（固定命名）
        self.phone_number_key = "global:phone_number_2026010722"

        # 创建Redis连接池（高并发场景推荐使用连接池）
        pool = redis.ConnectionPool(
            host=host,
            port=port,
            db=db,
            password=password,
            max_connections=max_connections,  # 连接池最大连接数
            decode_responses=decode_responses  # 响应自动解码为字符串
        )

        # 初始化Redis客户端（使用连接池）
        self.redis = redis.Redis(
            connection_pool=pool,  # 关联连接池
            decode_responses=decode_responses
        )

    def push(self, phone: str) -> int:
        """
        推送单个手机号到队列（入队），插入前自动去重
        实现逻辑：
        1. 先将手机号添加到Set集合（sadd），返回1表示新添加，0表示已存在
        2. 仅当新添加时，才将手机号添加到List队列（rpush）
        参数：
            phone (str): 要入队的手机号
        返回：
            int: 队列当前长度（新插入成功）/ None（已存在，未插入）
        """
        # sadd返回1表示元素不存在，添加成功；返回0表示已存在
        if self.redis.sadd(f"{self.key}_set", phone):
            # 入队（从列表右侧添加），返回当前队列长度
            return self.redis.rpush(self.key, phone)

    def pop(self, timeout: int = 0) -> str | None:
        """
        从队列弹出一个手机号（出队），并从去重集合中移除
        参数：
            timeout (int): 阻塞超时时间（秒）
                - 0：非阻塞，立即返回（默认）
                - >0：阻塞等待，超时后返回None
        返回：
            str | None: 弹出的手机号，队列为空时返回None
        """
        if timeout > 0:
            # 阻塞式出队（blpop：从列表左侧弹出，队列为空时阻塞）
            result = self.redis.blpop(self.key, timeout=timeout)
            # blpop返回(键名, 值)元组，超时返回None
            phone = result[1] if result else None
        else:
            # 非阻塞式出队（lpop：从列表左侧弹出，队列为空返回None）
            phone = self.redis.lpop(self.key)

        # 弹出成功且去重集合存在时，从集合中移除该手机号
        if phone and self.redis.exists(f"{self.key}_set"):
            self.redis.srem(f"{self.key}_set", phone)

        return phone

    def add_to_set(self, value: str) -> bool:
        """
        添加元素到去重集合（仅添加不存在的元素）
        参数：
            value (str): 要添加的元素（如手机号）
        返回：
            bool: True表示添加成功（元素不存在），False表示元素已存在
        """
        # sadd返回1表示添加成功，0表示已存在
        return self.redis.sadd(f"{self.key}_set", value) == 1

    def get_random_from_set(self) -> str | None:
        """
        从去重集合中随机获取一个元素（不删除）
        用途：随机选取已存在的元素，不影响集合和队列
        返回：
            str | None: 随机元素，集合为空时返回None
        """
        return self.redis.srandmember(f"{self.key}_set")

    def gen_user_id(self) -> int:
        """
        生成全局唯一user_id（基于Redis原子自增）
        特性：
        - 纯数字，保证递增且唯一
        - Redis incr操作是原子的，支持高并发
        - 返回int64范围内的整数，安全可靠
        返回：
            int: 自增后的user_id
        """
        # incr：原子自增，不存在则创建并初始化为1，存在则+1
        return self.redis.incr(self.user_id_key)

    def gen_phone_number(self, redis_key: str | None = None, prefix: str = "185"):
        """
        生成唯一手机号（前缀+8位自增后缀）
        实现逻辑：
        1. 基于Redis自增键生成序号
        2. 序号取模1亿，保证后缀为8位
        3. 拼接前缀和补零后的后缀，生成11位手机号
        参数：
            redis_key (str | None): 自定义Redis自增键，默认使用类内置的phone_number_key
            prefix (str): 手机号前缀（前3位），默认"185"
        返回：
            str: 11位唯一手机号
        异常：
            RuntimeError: Redis incr操作失败时抛出
        """
        # 使用自定义键或默认键
        phone_key = redis_key or self.phone_number_key

        try:
            # 原子自增获取序号
            seq = self.redis.incr(phone_key)
        except Exception as e:
            # 包装异常信息，便于定位问题
            raise RuntimeError(f"Redis INCR 失败，key={phone_key}") from e

        # 序号取模1亿，保证后缀为8位（00000000 - 99999999）
        suffix = seq % 100_000_000
        # 补零到8位，拼接前缀生成11位手机号
        return f"{prefix}{suffix:08d}"