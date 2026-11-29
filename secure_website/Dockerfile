# 基础镜像：使用官方Python 3.12 slim版本（轻量级，仅含核心依赖）
FROM python:3.12-slim

# 镜像元数据：维护者信息
LABEL maintainer="zhoulei@66y.com"
# 镜像元数据：版本标识（对应基础镜像版本）
LABEL version="python:3.12-slim"

# 设置工作目录：后续命令均在/src目录下执行
WORKDIR /src

# 配置时区：设置为上海时区（解决容器内时间与本地不一致问题）
ENV TZ=Asia/Shanghai
# 链接时区文件 + 写入时区配置到/etc/timezone
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 系统配置：切换debian源 + 安装编译依赖
# 1. sed替换debian官方源为清华源（加速国内下载）
# 2. apt-get update：更新软件包索引
# 3. DEBIAN_FRONTEND=noninteractive：非交互模式（避免安装时弹出配置提示）
# 4. apt-get install：安装编译所需依赖（gcc/构建工具/ffi/ssl开发库）
# 5. --no-install-recommends：仅安装必需依赖（减小镜像体积）
# 6. apt-get clean + rm -rf：清理apt缓存（减小镜像体积）
RUN sed -i "s@http://deb.debian.org/debian@https://mirrors.tuna.tsinghua.edu.cn/debian@g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gcc build-essential libffi-dev libssl-dev \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Python配置：设置pip源 + 升级pip
# 1. 创建pip配置目录
# 2. 写入pip.conf：使用腾讯云pip源（加速Python包下载）
# 3. 升级pip到最新版本
# 4. ulimit：解除系统资源限制（核心文件/内存/栈/CPU时间）
RUN mkdir -p /root/.pip \
    && echo "[global]" >> /root/.pip/pip.conf \
    && echo "trusted-host=mirrors.cloud.tencent.com" >> /root/.pip/pip.conf \
    && echo "index-url=https://mirrors.cloud.tencent.com/pypi/simple" >> /root/.pip/pip.conf \
    && python3 -m pip install --upgrade pip \
    && ulimit -c -m -s -t unlimited

# 安装Python依赖：
# 1. 拷贝requirements.txt到工作目录
# 2. pip install：安装依赖（--no-cache-dir：不缓存安装包，减小镜像体积）
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# 拷贝项目文件：
# 1. 拷贝启动脚本start.sh到/usr/local/bin（系统可执行路径）
# 2. 拷贝当前目录所有文件到工作目录/src
COPY start.sh /usr/local/bin/start.sh
COPY . .

# 赋予启动脚本可执行权限
RUN chmod +x /usr/local/bin/start.sh

# 容器启动命令：执行start.sh脚本（容器启动时默认运行）
CMD ["/usr/local/bin/start.sh"]