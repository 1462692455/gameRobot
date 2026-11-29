#!/bin/sh
# 脚本功能：自动化部署Locust压测容器，包含「代码拉取→旧容器清理→镜像构建→容器启动→平台通知」全流程
# 适用场景：压测服务自动化部署，适配质效平台状态同步，支持单机压测模式

# 设置脚本字符编码为UTF-8，避免中文日志/参数乱码
export LANG=zh_CN.UTF-8

# ========== 日志/错误文件配置 ==========
# 定义脚本执行日志文件路径（统一存储系统日志目录）
LOG_FILE="/var/log/yldr_robot.log"
# 定义Docker镜像构建失败的错误日志路径（临时文件，用于定位构建失败原因）
BUILD_LOG="/tmp/docker_build_error.log"
# 清空旧的构建错误日志（避免残留旧日志干扰排查）
: > "$BUILD_LOG"

# ========== 外部接口配置 ==========
# 质效平台状态通知API（用于同步压测服务部署状态）
readonly NOTIFY_API="https://test-quality-data.youxinhuyu.cn/api/stress/robot/status/set"

# 写入日志分隔符，标记「启动容器」操作开始（便于日志检索）
echo "=====================【启动容器】====================" >> $LOG_FILE

# ========== Docker私有仓库登录 ==========
# 登录游酷私有Docker仓库（密码通过管道传递，避免明文暴露）
# -u：用户名 zhoulei；--password-stdin：从标准输入读取密码
echo "rt-CwyysvwsiFqJNetSWpgML3bjPuKz1Hxl" | docker login repo.ykss.com.cn -u zhoulei --password-stdin

# ========== 工具函数定义 ==========
# 日志写入函数：统一格式化日志（时间戳 + 消息内容）
# 参数：$1 - 要写入的日志消息
log_message() {
    echo "$(date "+%Y-%m-%d %H:%M:%S") $1" >> "$LOG_FILE"
}

# 质效平台通知函数：同步压测服务部署状态到web平台
# 参数：
#   $1 - web_id：质效平台数据主键ID（标识当前压测任务）
#   $2 - job_status：任务状态（2=部署成功，3=部署失败）
notify_quality_platform() {
    local web_id="$1"          # 接收第一个参数：平台主键ID
    local job_status="$2"      # 接收第二个参数：任务状态码

    # 构造JSON请求体（格式化参数，避免语法错误）
    local payload=$(printf '{"id":"%s","job_status":"%s"}' "$web_id" "$job_status")

    # 发送POST请求到质效平台API（静默执行，仅记录错误）
    # -sS：静默模式，仅输出错误；-H：指定Content-Type；-d：传递JSON数据
    curl -sS -X POST "$NOTIFY_API" \
        -H "Content-Type: application/json" \
        -d "$payload" || log "通知质效平台失败：id=$web_id job_status=$job_status"
}

# ========== 基础路径/工具配置 ==========
# 获取脚本所在的工作目录（cd到脚本目录并打印绝对路径，避免路径异常）
WORKDIR=$(cd "$(dirname "$0")";pwd)
# 定义git工具的绝对路径（避免环境变量问题导致git命令找不到）
GIT_CMD=/usr/bin/git

# ========== 入参解析 ==========
# 第一个参数：Locust Web UI端口（如8089）
WEB_PORT="$1"
log_message "web 端口参数： $WEB_PORT"
# 第二个参数：容器名称前缀（用于拼接完整容器名）
CONTAINER_NAME="$2"
log_message "容器名称参数： $CONTAINER_NAME"
# 第三个参数：质效平台数据主键ID（用于状态通知）
WEB_ID="$3"
log_message "质效平台数据主键id参数： $WEB_ID"

# ========== 代码拉取 ==========
# 进入工作目录并拉取最新代码（确保使用最新压测脚本）
cd "$WORKDIR" && $GIT_CMD pull
log_message "$WORKDIR项目 git pull 成功"

# ========== 容器名称拼接 ==========
# 拼接完整容器名（固定后缀_standalone，适配业务命名规范）
CONTAINER_COMPLETE="${CONTAINER_NAME}_standalone"
log_message "完整的容器名称： $CONTAINER_COMPLETE"

# ========== 旧容器清理 ==========
# 检查并删除已存在的目标容器（避免端口/名称冲突）
# docker ps -a --format "{{.Names}}"：列出所有容器名称；grep -wq：精准匹配容器名
if docker ps -a --format "{{.Names}}" | grep -wq "${CONTAINER_COMPLETE}"; then
    docker stop "${CONTAINER_COMPLETE}"  # 停止运行中的容器
    log_message "开始停止 ${CONTAINER_COMPLETE}容器..."
    docker rm "${CONTAINER_COMPLETE}"    # 删除已停止的容器
    log_message "已删除 ${CONTAINER_COMPLETE}容器！"
fi

# ========== 无用镜像清理 ==========
# 删除未被使用的镜像和悬空镜像（释放磁盘空间）
# -a：删除所有未使用镜像；-f：强制删除，无需确认
output=$(docker image prune -af)
# 判断清理结果并记录日志
if [[ "$output" == *"Deleted"* ]]; then
  log_message "删除了未被使用的镜像"
else
  log_message "当前镜像都被引用，没有被删除的镜像"
fi

# ========== 镜像构建准备 ==========
# 记录当前工作目录（便于排查路径问题）
CURRENT_DIR=$(pwd)
log_message "当前所在目录为：$CURRENT_DIR"

# 定义镜像名称和标签（用WEB_ID区分不同压测任务的镜像）
IMAGE_NAME="yldr_robot_${WEB_ID}"
TAG="latest"

# 定义Dockerfile路径（基于工作目录）
DOCKERFILE_PATH="$WORKDIR/Dockerfile"
log_message "Dockerfile目录：$DOCKERFILE_PATH"

# ========== 镜像构建 ==========
# 构建Docker镜像（使用BuildKit，不缓存，确保基于最新代码）
# DOCKER_BUILDKIT=1：启用新版构建工具；--no-cache：不使用缓存；-t：打标签；-f：指定Dockerfile路径
# 2> "$BUILD_LOG"：将构建错误输出重定向到错误日志文件
if ! DOCKER_BUILDKIT=1 docker build --no-cache -t "${IMAGE_NAME}:${TAG}" -f "${DOCKERFILE_PATH}" . 2> "$BUILD_LOG"; then
    # 构建失败：读取错误日志并记录
    ERROR_REASON=$(cat "$BUILD_LOG")
    log_message "构建镜像失败，原因如下：\n${ERROR_REASON}"
    # 通知质效平台部署失败（状态码3）
    notify_quality_platform "$WEB_ID" "3"
    exit 1  # 脚本异常退出（返回码1）
fi

# 构建成功：记录日志
log_message "镜像：${IMAGE_NAME}:${TAG} build 完毕"

# ========== 容器启动 ==========
# 后台启动Docker容器（单机压测模式）
# 参数说明：
# -d：后台运行；-v：挂载工作目录到容器内/src（实时同步代码）；
# -e：设置环境变量（LOCUST_MODE=standalone 单机模式，SCENARIO_FILE=压测脚本目录，WEB_PORT=Web端口）；
# -p：端口映射（宿主机端口:容器端口）；--name：容器名称；&：后台执行
docker run -d \
    -v $WORKDIR:/src \
    -e LOCUST_MODE=standalone \
    -e SCENARIO_FILE=/src/locustfiles \
    -e WEB_PORT=$WEB_PORT \
    -p $WEB_PORT:$WEB_PORT \
    --name $CONTAINER_COMPLETE \
    ${IMAGE_NAME}:${TAG} &

# 记录容器启动成功日志
log_message "容器：${CONTAINER_COMPLETE} 单机压测服务部署完毕"

# ========== 平台通知 ==========
# 通知质效平台部署成功（状态码2）
notify_quality_platform "$WEB_ID" "2"

# 脚本正常退出（返回码0）
exit 0