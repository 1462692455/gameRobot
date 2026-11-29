# 基础镜像：使用官方Python 3.12 slim版本（轻量级，仅包含核心运行环境）
FROM python:3.12-slim

# 镜像元信息：维护者邮箱（便于问题追溯）
LABEL maintainer="zhoulei@66y.com"
# 镜像元信息：基础版本说明（明确基于哪个Python版本构建）
LABEL version="python:3.12-slim"

# 设置容器内的工作目录（后续指令均基于此目录执行）
WORKDIR /src

# ========== 时区配置 ==========
# 定义时区环境变量为上海时区（解决容器内时间与本地不一致问题）
ENV TZ=Asia/Shanghai
# 链接时区文件到系统localtime，并写入时区配置（双重保障时区生效）
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# ========== 系统依赖安装 ==========
# 1. 替换debian软件源为阿里云镜像（加速国内环境的包下载）
# 2. 更新软件包索引
# 3. 安装编译依赖包（非交互式安装，避免手动确认）：
#    - gcc/build-essential：编译Python C扩展依赖
#    - libffi-dev/libssl-dev：SSL/加密相关依赖
#    - vim：容器内临时编辑文件（可选，便于调试）
# 4. 清理apt缓存（减小镜像体积）
# 5. 删除apt列表文件（进一步减小镜像体积）
RUN sed -i "s@http://deb.debian.org/debian@http://mirrors.aliyun.com/debian@g" /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gcc build-essential libffi-dev libssl-dev vim \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ========== PIP源配置 ==========
# 1. 创建pip配置目录（/root/.pip）
# 2. 写入pip.conf配置文件，使用阿里云PyPI镜像源：
#    - trusted-host：信任阿里云镜像源（避免HTTPS证书问题）
#    - index-url：指定阿里云PyPI镜像地址（加速Python包下载）
# 3. 升级pip到最新版本（解决旧版本pip的兼容性问题）
RUN mkdir -p /root/.pip \
    && echo "[global]" >> /root/.pip/pip.conf \
    && echo "trusted-host=mirrors.aliyun.com" >> /root/.pip/pip.conf \
    && echo "index-url=http://mirrors.aliyun.com/pypi/simple/" >> /root/.pip/pip.conf \
    && python3 -m pip install --upgrade pip

# ========== Python依赖安装 ==========
# 拷贝项目依赖清单文件到工作目录（/src）
COPY requirements.txt .
# 安装依赖包：
# --no-cache-dir：不缓存安装包（减小镜像体积）
# -r requirements.txt：按清单安装所有依赖
RUN pip install --no-cache-dir -r requirements.txt

# ========== 项目代码拷贝 ==========
# 拷贝启动脚本到系统可执行目录（便于容器启动时调用）
COPY start.sh /usr/local/bin/start.sh
# 拷贝当前目录所有项目代码到容器工作目录（/src）
COPY . .

# 赋予启动脚本可执行权限（确保容器能执行start.sh）
RUN chmod +x /usr/local/bin/start.sh

# ========== 容器启动指令 ==========
# 容器启动时执行的默认命令（运行启动脚本）
CMD ["/usr/local/bin/start.sh"]