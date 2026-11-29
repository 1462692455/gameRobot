"""
handle_parameter.py - 通用参数处理工具库
功能概述：
1. 生成各类随机参数（手机号、姓名、身份证号、字符串、数字等）
2. 提供数据转换功能（MD5哈希、时间戳生成等）
3. 支持线程安全的自增序号生成，满足性能测试中的参数唯一性需求
"""
import hashlib          # MD5哈希算法
import string           # 字符集常量（字母、数字等）
import random           # 随机数生成
import time             # 时间处理
import itertools        # 迭代器工具（未使用，保留导入）
import threading        # 线程处理（线程局部变量）
from datetime import datetime, timedelta  # 日期时间处理

from faker import Faker  # 第三方伪数据生成库


def random_n_digit_int(n: int) -> int:
    """
    生成指定位数的随机整数（保证位数准确，如3位则范围100-999）
    参数：
        n (int): 生成整数的位数，必须 >= 1
    返回：
        int: 指定位数的随机整数
    异常：
        ValueError: 当n < 1时抛出
    """
    if n < 1:
        raise ValueError("位数 n 必须 >= 1")

    # 计算最小值（如n=3则为100）和最大值（如n=3则为999）
    min_value = 10 ** (n - 1)
    max_value = 10 ** n - 1
    return random.randint(min_value, max_value)


def random_phone():
    """
    生成符合中国格式的随机手机号（11位）
    实现：基于Faker第三方库生成真实格式的手机号
    返回：
        str: 11位数字组成的手机号字符串
    """
    # 初始化Faker，指定中文环境
    fake = Faker('zh_CN')
    # 生成随机手机号
    phone_number = fake.phone_number()
    return str(phone_number)


def md5_transform(mid):
    """
    将任意数据转换为MD5哈希值（32位十六进制字符串）
    参数：
        mid (any): 需要转换的数据（会先转为字符串）
    返回：
        str: 小写的32位MD5哈希十六进制字符串
    """
    # 创建MD5哈希对象
    md5 = hashlib.md5()
    # 更新哈希对象（需编码为UTF-8字节）
    md5.update(str(mid).encode('utf-8'))
    # 返回十六进制表示
    return md5.hexdigest()


def random_hex_code(length=32):
    """
    生成指定长度的随机十六进制字符串（0-9, a-f）
    用途：生成验证码、密钥、唯一标识等
    参数：
        length (int, optional): 生成字符串的长度，默认32位
    返回：
        str: 随机十六进制字符串（小写）
    """
    # 十六进制字符集（0-9, a-f）
    hex_chars = string.hexdigits[:16]
    # 随机选择指定长度的字符并拼接
    return ''.join(random.choice(hex_chars) for _ in range(length))


def random_string(length=16):
    """
    生成指定长度的随机字符串（小写字母+数字）
    用途：生成随机用户名、密码、设备ID等
    参数：
        length (int, optional): 生成字符串的长度，默认16位
    返回：
        str: 由小写字母和数字组成的随机字符串
    """
    # 字符集：小写字母 + 数字
    chars = string.ascii_lowercase + string.digits
    # 随机选择指定长度的字符（choices支持重复选择）
    return ''.join(random.choices(chars, k=length))


def random_bool(proportion=0.99):
    """
    按指定概率随机返回布尔值（默认99%返回True）
    用途：模拟接口请求中的布尔参数，控制不同分支的执行概率
    参数：
        proportion (float, optional): 返回True的概率（0-1之间），默认0.99
    返回：
        bool: True 或 False
    """
    # random.random()生成0-1之间的随机浮点数
    return random.random() < proportion


def random_timestamp():
    """
    生成带随机毫秒扩展的时间戳字符串（非标准格式）
    实现：当前毫秒级时间戳 + 随机3位数字（100-999）
    用途：生成唯一的时间相关参数，避免重复
    返回：
        str: 拼接后的时间戳字符串（如"1735689600123456"）
    """
    # 获取当前毫秒级时间戳
    timestamp = int(time.time() * 1000)
    # 生成100-999之间的随机数
    zet = random.randint(100, 999)
    # 拼接为字符串返回
    str_time = str(timestamp) + str(zet)
    return str_time


def generate_timestamp():
    """
    生成标准的毫秒级时间戳（13位整数）
    用途：接口请求中的标准时间戳参数
    返回：
        int: 当前时间的毫秒级时间戳
    """
    return int(datetime.now().timestamp() * 1000)


def genrate_name():
    """
    生成随机中文姓名（支持单姓/复姓，1-2个字的名字）
    实现：
    1. 15%概率生成复姓（如欧阳、司马），85%概率生成单姓
    2. 名字随机1-2个字，从常用汉字库中选择
    返回：
        str: 随机中文姓名（2-4个字）
    """
    # 单字字库（常见百家姓）
    xing_single = [
        "赵", "钱", "孙", "李", "周", "吴", "郑", "王", "冯", "陈", "褚", "卫",
        "蒋", "沈", "韩", "杨", "朱", "秦", "尤", "许", "何", "吕", "施", "张",
        "孔", "曹", "严", "华", "金", "魏", "陶", "姜", "戚", "谢", "邹", "喻",
        "柏", "水", "窦", "章", "云", "苏", "潘", "葛", "奚", "范", "彭", "郎",
        "鲁", "韦", "昌", "马", "苗", "凤", "花", "方", "俞", "任", "袁", "柳",
        "鲍", "史", "唐", "费", "廉", "岑", "薛", "雷", "贺", "倪", "汤", "滕",
        "殷", "罗", "毕", "郝", "邬", "安", "常", "乐", "于", "时", "傅", "皮",
        "卞", "齐", "康", "伍", "余", "元", "卜", "顾", "孟", "平", "黄", "和",
        "穆", "萧", "尹", "姚", "邵", "湛", "汪", "祁", "毛", "禹", "狄", "米",
        "贝", "明", "臧", "计", "伏", "成", "戴", "谈", "宋", "茅", "庞", "熊",
        "纪", "舒", "屈", "项", "祝", "董", "梁", "杜"
    ]

    # 复姓字库（少见复姓）
    xing_double = [
        "欧阳", "司马", "上官", "夏侯", "诸葛", "东方", "独孤", "南宫",
        "慕容", "公孙", "轩辕", "令狐", "宇文", "长孙", "司徒"
    ]

    # 名字字库（常用名用字，包含男女通用字）
    ming_chars = list(
        "伟刚勇毅俊峰强军平保东文辉力明永健世广志义兴良海山仁波宁贵福生龙元全国胜"
        "学祥才发武新利清飞彬富顺信子杰涛昌成康星光天达安岩中茂进林有坚和彪博诚"
        "先敬震振壮会思群豪心邦承乐绍功松善厚庆磊民友裕河哲江超浩亮政谦亨奇固"
        "之轮翰朗伯宏言若鸣朋斌梁栋维启克伦翔旭鹏泽晨辰士以建家致树炎德行时泰"
        "盛雄琛钧冠策腾楠榕风航弘秀娟英华慧巧美娜静淑惠珠翠雅芝玉萍红娥玲芬芳"
        "燕彩春菊兰凤洁梅琳素云莲真环雪荣爱妹霞香月莺媛艳瑞凡佳嘉琼勤珍贞莉桂"
        "娣叶璧璐娅琦晶妍茜秋珊莎锦黛青倩婷姣婉娴瑾颖露瑶怡婵雁蓓纨仪荷丹蓉眉"
        "君琴蕊薇菁梦岚苑婕馨瑗琰韵融园艺咏卿聪澜纯毓悦昭冰爽琬茗羽希宁欣飘育"
        "滢馥筠柔竹霭凝晓欢霄枫芸菲寒伊亚宜可姬舒影荔枝思丽宸睿泽轩铭辰昊煜"
    )

    # 15%概率选择复姓，85%概率选择单姓
    if random.random() < 0.15:
        surname = random.choice(xing_double)
    else:
        surname = random.choice(xing_single)

    # 随机选择名字长度（1或2个字）
    name_length = random.choice([1, 2])
    # 从名字字库中随机选择指定长度的字
    name = "".join(random.choices(ming_chars, k=name_length))

    # 拼接姓氏和名字返回
    return surname + name


def generate_id_card():
    """
    生成符合规则的随机中国大陆身份证号（18位）
    实现逻辑：
    1. 随机选择地区编码（省级/市级）
    2. 随机生成1950-2010年间的出生日期
    3. 线程安全的自增顺序号（000-999循环）
    4. 计算并添加校验位，保证身份证号格式合法
    返回：
        str: 18位符合规则的身份证号字符串
    """
    # 地区编码库（部分省市的行政区域代码）
    area_codes = [
        "110000", "120000", "310000", "500000",
        "440100", "440300", "441900", "442000",
        "320100", "320500", "320600", "320800",
        "330100", "330200", "330300", "330400",
        "370100", "370200", "370600", "371000",
        "510100", "510700", "511300",
        "420100", "420500",
        "430100", "430600",
        "350100", "350200",
        "410100", "410300",
        "340100", "340200",
    ]

    # 身份证校验位计算的权重和映射表（国家标准）
    weight = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_map = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']

    # 线程局部变量：每个线程独立维护一个计数器，避免多线程冲突
    thread_local = threading.local()
    # 初始化线程计数器（首次调用时）
    if not hasattr(thread_local, "counter"):
        thread_local.counter = 0

    # 随机选择地区编码
    area = random.choice(area_codes)

    # 随机生成出生日期（1950-01-01 至 2010-12-31）
    start_date = datetime(1950, 1, 1)
    end_date = datetime(2010, 12, 31)
    delta_days = (end_date - start_date).days
    birth_date = start_date + timedelta(days=random.randint(0, delta_days))
    # 格式化为YYYYMMDD字符串
    birth = birth_date.strftime("%Y%m%d")

    # 自增顺序号（000-999循环，保证线程安全）
    seq = thread_local.counter
    thread_local.counter += 1
    # 格式化为3位字符串（不足补0），超过999则循环
    seq_code = f"{seq % 1000:03d}"

    # 拼接身份证号前17位（地区+生日+顺序号）
    id17 = area + birth + seq_code

    # 计算校验位
    total = sum(int(id17[i]) * weight[i] for i in range(17))
    check = check_map[total % 11]

    # 返回完整的18位身份证号
    return id17 + check