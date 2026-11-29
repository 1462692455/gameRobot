#!/bin/sh
# 脚本解释器声明：使用/bin/sh执行（兼容POSIX标准）

# 设置系统字符编码为UTF-8，避免中文乱码
export LANG=zh_CN.UTF-8

# 定义脚本执行日志文件路径：记录容器启动全流程
LOG_FILE="/var/log/protocol_start.log"

# 定义Docker构建失败日志路径：存储镜像构建错误详情
BUILD_LOG="/tmp/docker_build_error.log"

# 清空旧的构建失败日志（避免历史错误干扰）
: > "$BUILD_LOG"

# 日志记录函数：格式化时间戳并写入日志文件
# 参数：$1 - 要记录的日志内容
log_message() {
    echo "$(date "+%Y-%m-%d %H:%M:%S") $1" >> "$LOG_FILE"
}

# 质效平台通知接口（只读变量，防止被修改）
readonly NOTIFY_API="https://test-quality-data.youxinhuyu.cn/api/safe/protocol/status/set"

# 通知质效平台函数：更新容器启动状态
# 参数：
#   $1 - web_id：质效平台数据主键ID
#   $2 - job_status：任务状态（2=成功，3=失败）
notify_quality_platform() {
    local web_id=$1
    local job_status=$2
    # 构造JSON请求体
    local post_data="{\"web_id\":\"$web_id\",\"job_status\":\"$job_status\"}"
    # 发送POST请求（-s：静默模式，-X：请求方法，-H：请求头，-d：请求体）
    curl -s -X POST "$NOTIFY_API" -H "Content-Type: application/json" -d "$post_data"
}

# 记录脚本启动（分隔符区分每次执行）
echo "=====================【启动协议测试服务容器】====================" >> "$LOG_FILE"

# 登录游酷私有Docker仓库：通过标准输入传递密码（避免明文暴露）
echo "rt-CwyysvwsiFqJNetSWpgML3bjPuKz1Hxl" | docker login repo.ykss.com.cn -u zhoulei --password-stdin

# ====================== 接收外部传入参数 ======================
PROJECT_NAME="$1"       # 项目名称（如lele_netpackets）
WEB_PORT="$2"           # Web服务端口
AGENT_PORT="$3"         # Agent代理端口
PROTO_BRANCH="$4"       # 协议仓库分支
CONTAINER_NAME="$5"     # Docker容器名称
WEB_ID="$6"             # 质效平台数据主键ID

# 参数验证：检查必填参数是否完整
if [ -z "$PROJECT_NAME" ] || [ -z "$WEB_PORT" ] || [ -z "$AGENT_PORT" ] || [ -z "$PROTO_BRANCH" ] || [ -z "$CONTAINER_NAME" ] || [ -z "$WEB_ID" ]; then
    log_message "错误：缺少必要参数"
    exit 1  # 参数不全，退出脚本（退出码1表示错误）
fi

# 记录参数信息（便于问题排查）
log_message "项目名称：$PROJECT_NAME"
log_message "web 端口：$WEB_PORT"
log_message "agent 端口：$AGENT_PORT"
log_message "协议仓库分支：$PROTO_BRANCH"
log_message "容器名称：$CONTAINER_NAME"
log_message "质效平台数据主键id：$WEB_ID"

# ====================== 环境变量/路径配置 ======================
# 获取脚本所在目录（工作目录）
WORKDIR=$(cd "$(dirname "$0")"; pwd)

# 定义命令路径（避免环境变量问题）
GIT_CMD=/usr/bin/git                  # Git命令路径
PROTOC_CMD=/usr/local/bin/protoc      # Protobuf编译工具路径
PYTHON3_CMD="$WORKDIR/venv/bin/python3"  # 虚拟环境Python路径

# 项目相关目录
PROJECT_DIR="$WORKDIR/projects/$PROJECT_NAME"  # 项目根目录
PROTO_DIR="$PROJECT_DIR/proto"                 # Protobuf文件目录

# ====================== 协议仓库映射配置 ======================
# 协议仓库名称映射（项目名→仓库名）
declare -A PROTO_GIT_NAME_MAP=(
    ["lele_netpackets"]="yk_leleproto"
    ["bydk_netpackets"]="F20_Common"
    ["yldr_netpackets"]="yk_yuleproto"
    ["p8_netpackets"]="p8_proto"
    ["p007_netpackets"]="jupiter_proto"
)

# 协议仓库Git地址映射（项目名→Git仓库地址）
declare -A PROTO_GIT_REPO_MAP=(
    ["lele_netpackets"]="git@git.66y.com:leleproto/yk_leleproto.git"
    ["bydk_netpackets"]="git@git.66y.com:fish20/F20_Common.git"
    ["yldr_netpackets"]="git@git.66y.com:yuleserver/yk_yuleproto.git"
    ["p8_netpackets"]="git@git.66y.com:yuleserver/p8_proto.git"
    ["p007_netpackets"]="git@jupiter.git.ykss.com.cn:jupiter/jupiter_proto.git"
)

# 安全项目名称映射（项目名→安全测试标识）
declare -A SECURITY_PROJECT_MAP=(
    ["lele_netpackets"]="lele"
    ["bydk_netpackets"]="bydk"
    ["yldr_netpackets"]="yldr"
    ["p007_netpackets"]="007"
    ["p8_netpackets"]="p8"
)

# 根据项目名称获取映射值
PROTO_GIT_NAME="${PROTO_GIT_NAME_MAP[$PROJECT_NAME]}"       # 协议仓库名称
PROTO_GIT_REPO="${PROTO_GIT_REPO_MAP[$PROJECT_NAME]}"       # Git仓库地址
PROTO_GIT_PATH="$WORKDIR/$PROTO_GIT_NAME"                   # 协议仓库本地路径
SECURITY_PROJECT="${SECURITY_PROJECT_MAP[$PROJECT_NAME]:-default_project}"  # 安全项目名称（默认值default_project）

# 记录映射信息
log_message "协议仓库名称：$PROTO_GIT_NAME"
log_message "协议仓库路径：$PROTO_GIT_PATH"
log_message "Git 仓库地址：$PROTO_GIT_REPO"
log_message "安全项目名称：$SECURITY_PROJECT"

# ====================== 拉取协议测试项目代码 ======================
cd "$WORKDIR" || { log_message "无法进入工作目录"; exit 1; }

# 拉取远程仓库最新代码
if ! $GIT_CMD fetch origin; then
    log_message "拉取协议测试项目远程仓库失败"
    exit 1
fi

# 重置代码到远程master分支（强制覆盖本地修改）
$GIT_CMD reset --hard origin/master || { log_message "协议测试项目代码重置失败"; exit 1; }
$GIT_CMD clean -fd  # 清理未跟踪文件/目录
log_message "拉取最新的项目代码成功"

# ====================== 拉取/更新协议仓库代码 ======================
if [ -d "$PROTO_GIT_PATH" ]; then
    # 协议仓库已存在：更新代码
    log_message "协议仓库已存在：$PROTO_GIT_PATH"
    cd "$PROTO_GIT_PATH" || { log_message "无法进入协议仓库目录"; exit 1; }

    # 获取远程分支信息
    $GIT_CMD fetch origin

    # 检查指定分支是否存在
    if $GIT_CMD rev-parse --verify --quiet "origin/$PROTO_BRANCH"; then
        # 分支存在：切换并拉取最新代码
        if ! $GIT_CMD checkout -f "$PROTO_BRANCH" || ! $GIT_CMD pull origin "$PROTO_BRANCH"; then
            log_message "更新协议仓库失败"
            exit 1
        fi
    else
        # 分支不存在：创建新分支
        log_message "分支 $PROTO_BRANCH 不存在，创建新分支"
        if ! $GIT_CMD checkout -b "$PROTO_BRANCH"; then
            log_message "创建新分支失败"
            exit 1
        fi
    fi
else
    # 协议仓库不存在：克隆仓库
    log_message "协议仓库不存在：$PROTO_GIT_PATH，开始拉取..."
    if ! $GIT_CMD clone "$PROTO_GIT_REPO" "$PROTO_GIT_PATH"; then
        log_message "克隆协议仓库失败"
        exit 1
    fi

    cd "$PROTO_GIT_PATH" || { log_message "无法进入协议仓库目录"; exit 1; }

    # 检查分支是否存在
    $GIT_CMD fetch origin
    if $GIT_CMD rev-parse --verify --quiet "origin/$PROTO_BRANCH"; then
        # 分支存在：切换到该分支
        if ! $GIT_CMD checkout "$PROTO_BRANCH"; then
            log_message "切换到分支 $PROTO_BRANCH 失败"
            exit 1
        fi
    else
        # 分支不存在：创建新分支
        log_message "分支 $PROTO_BRANCH 不存在，创建新分支"
        if ! $GIT_CMD checkout -b "$PROTO_BRANCH"; then
            log_message "创建新分支失败"
            exit 1
        fi
    fi
fi

# ====================== 复制并处理Protobuf文件 ======================
# 确保proto目录存在
mkdir -p "$PROTO_DIR"

# 清空旧的proto文件（避免残留）
rm -f "$PROTO_DIR"/*.proto

# 复制proto文件到项目目录（不同项目路径不同）
if [ "$PROJECT_NAME" = "lele_netpackets" ]; then
    cp -r ./*.proto "$PROTO_DIR/"  # lele项目proto文件在根目录
else
    cp -r ./proto/*.proto "$PROTO_DIR/"  # 其他项目proto文件在proto子目录
fi
log_message "将协议仓库内的proto复制到项目目录: $PROTO_DIR"

# 进入proto目录处理文件
cd "$PROTO_DIR" || { log_message "无法进入proto目录"; exit 1; }

# 执行proto文件修改脚本（适配测试需求）
if ! $PYTHON3_CMD ./modifyProto.py; then
    log_message "执行modifyProto.py脚本失败"
    exit 1
fi
log_message "执行modifyProto.py脚本成功"

# ====================== 生成Protobuf Python文件 ======================
log_message "开始生成pb文件..."

# 删除旧的pb2文件（避免版本冲突）
find "$PROJECT_DIR" -type f -name '*_pb2.py' -delete

# 编译所有proto文件为Python文件
for proto_file in "$PROTO_DIR"/*.proto; do
    if ! $PROTOC_CMD --proto_path="$PROTO_DIR" --python_out="$PROJECT_DIR" "$proto_file"; then
        log_message "生成pb文件失败: $proto_file"
        # 注释掉的通知逻辑（保留原代码）
        # notify_quality_platform "$WEB_ID" "3"
        # exit 1
    fi
done
log_message "pb文件生成结束"

# 执行导出定义脚本（生成协议常量/枚举等）
if ! $PYTHON3_CMD ./exportDefines.py; then
    log_message "执行exportDefines.py脚本失败"
    exit 1
fi
log_message "执行exportDefines.py脚本成功"

# ====================== 构建并启动Docker容器 ======================
# 返回工作目录
cd "$WORKDIR" || { log_message "无法返回工作目录"; exit 1; }
log_message "当前所在目录为：$(pwd)"

# 定义镜像名称和标签（分支名中的/替换为_，避免Docker标签非法）
IMAGE_NAME="${CONTAINER_NAME}"
TAG="${PROTO_BRANCH//\//_}"

# 停止并删除已有容器（避免端口冲突）
if docker ps -a --format "{{.Names}}" | grep -wq "${CONTAINER_NAME}"; then
    docker stop "${CONTAINER_NAME}" && docker rm "${CONTAINER_NAME}"
    log_message "已停止并删除容器 ${CONTAINER_NAME}"
fi

# 清理未使用的镜像（释放磁盘空间）
docker image prune -a -f
log_message "已清理未使用的镜像"

# 构建Docker镜像
DOCKERFILE_PATH="$WORKDIR/Dockerfile"
log_message "Dockerfile目录：$DOCKERFILE_PATH"
# 使用BUILDKIT构建，禁用缓存，错误输出重定向到BUILD_LOG
if ! DOCKER_BUILDKIT=1 docker build --no-cache -t "${IMAGE_NAME}:${TAG}" -f "${DOCKERFILE_PATH}" . 2> "$BUILD_LOG"; then
    # 读取构建失败原因
    ERROR_REASON=$(cat "$BUILD_LOG")
    log_message "构建镜像失败，原因如下：\n${ERROR_REASON}"
    # 通知质效平台构建失败
    notify_quality_platform "$WEB_ID" "3"
    exit 1
fi
log_message "镜像：${IMAGE_NAME}:${TAG} build 完毕"

# 启动Docker容器
if ! docker run -d \
    -e SecurityProject="$SECURITY_PROJECT" \  # 安全项目名称
    -e WEB_PORT="$WEB_PORT" \                # Web端口
    -e AGENT_PORT="$AGENT_PORT" \            # Agent端口
    -p "$WEB_PORT:$WEB_PORT" \               # 映射Web端口
    -p "$AGENT_PORT:$AGENT_PORT" \           # 映射Agent端口
    --name "$CONTAINER_NAME" \               # 容器名称
    "${IMAGE_NAME}:${TAG}"; then             # 镜像名称:标签
    log_message "启动容器失败"
    # 通知质效平台启动失败
    notify_quality_platform "$WEB_ID" "3"
    exit 1
fi
log_message "容器：${CONTAINER_NAME} 协议测试服务部署完毕"

# 通知质效平台构建成功
notify_quality_platform "$WEB_ID" "2"

# 脚本执行完毕
log_message "脚本执行完毕"
exit 0  # 正常退出（退出码0）