#!/bin/sh
# 脚本功能：批量删除指定名称的Docker容器，并清理未被使用的悬空镜像
# 适用场景：自动化部署/测试环境清理，快速回收Docker资源

# 设置脚本执行的字符编码为UTF-8，避免中文日志乱码
export LANG=zh_CN.UTF-8

# 定义shell执行日志文件路径（固定存储到系统日志目录）
LOG_FILE="/var/log/yldr_robot.log"

# 写入日志分隔符，标记「删除容器」操作开始（便于日志检索）
echo "=====================【删除容器】====================" >> $LOG_FILE

# 日志写入函数：统一格式化日志（时间戳 + 消息内容）
# 参数：$1 - 要写入的日志消息
log_message() {
    # 拼接时间戳（格式：年-月-日 时:分:秒）+ 消息内容，追加到日志文件
    echo "$(date "+%Y-%m-%d %H:%M:%S") $1" >> "$LOG_FILE"
}

# 获取脚本所在的工作目录（cd到脚本目录并打印绝对路径）
# 避免脚本在不同目录执行时路径异常
WORKDIR=$(cd "$(dirname "$0")";pwd)

# 获取脚本入参：容器名称前缀（执行脚本时传入的第一个参数）
CONTAINER_NAME="$1"
# 记录入参日志，便于排查参数传递问题
log_message "容器名称参数： $CONTAINER_NAME"

# 拼接完整的容器名称（固定后缀_standalone，适配业务容器命名规范）
CONTAINER_COMPLETE="${CONTAINER_NAME}_standalone"
# 记录完整容器名日志，便于定位具体操作的容器
log_message "完整的容器名称： $CONTAINER_COMPLETE"

# 删除已有的目标容器（先检查存在性，避免操作不存在的容器报错）
# 步骤1：检查容器是否存在（docker ps -a列出所有容器，--format只显示名称，grep -w精准匹配）
if docker ps -a --format "{{.Names}}" | grep -wq "${CONTAINER_COMPLETE}"; then
    # 步骤2：停止运行中的容器（确保容器正常退出，避免强制删除导致数据异常）
    docker stop "${CONTAINER_COMPLETE}"
    log_message "开始停止 ${CONTAINER_COMPLETE}容器..."
    # 步骤3：删除已停止的容器（释放容器占用的资源）
    docker rm "${CONTAINER_COMPLETE}"
    log_message "已删除 ${CONTAINER_COMPLETE}容器！"
fi

# 清理未被使用的Docker镜像（释放磁盘空间）
# 参数说明：
# -a：删除所有未被使用的镜像（包括悬空镜像）
# -f：强制删除，无需交互式确认
output=$(docker image prune -af)

# 判断镜像清理结果，写入对应日志
if [[ "$output" == *"Deleted"* ]]; then
  log_message "删除了未被使用的镜像"
else
  log_message "当前镜像都被引用，没有被删除的镜像"
fi

# 脚本正常退出（返回码0表示执行成功）
exit 0