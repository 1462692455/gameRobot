#!/bin/sh
# 脚本功能：根据指定模式（master/worker/standalone）启动Locust压测进程
# 依赖环境变量：SCENARIO_FILE、LOCUST_MODE、WEB_PORT、MASTER_BIND_PORT、MASTER_HOST、MASTER_PORT

# 定义Locust核心命令（基础执行命令）
LOCUST_CMD="locust"

# 基础启动参数：指定压测脚本文件（SCENARIO_FILE为外部传入的环境变量）
LOCUST_OPTS="-f $SCENARIO_FILE"

# 读取Locust运行模式（master/worker/standalone），来自外部环境变量
LOCUST_MODE="$LOCUST_MODE"

# 打印当前Locust运行模式，便于日志排查
echo "=> Locust mode： $LOCUST_MODE"

# 根据不同模式拼接对应的启动参数
if [ "$LOCUST_MODE" = "master" ]; then
  # ====================== Master模式（主节点） ======================
  # --class-picker：Web UI中显示可选择的任务类（便于手动选择压测任务）
  # --master：以主节点模式启动
  # --web-port $WEB_PORT：指定Web UI端口（外部环境变量）
  # --master-bind-port $MASTER_BIND_PORT：主节点绑定的端口（供worker连接）
  LOCUST_OPTS="$LOCUST_OPTS --class-picker --master --web-port $WEB_PORT --master-bind-port $MASTER_BIND_PORT"
elif [ "$LOCUST_MODE" = "worker" ]; then
  # ====================== Worker模式（工作节点） ======================
  # --worker：以工作节点模式启动
  # --master-host $MASTER_HOST：指定主节点IP/主机名（外部环境变量）
  # --master-port $MASTER_PORT：指定主节点端口（外部环境变量）
  LOCUST_OPTS="$LOCUST_OPTS --worker --master-host $MASTER_HOST --master-port $MASTER_PORT"
elif [ "$LOCUST_MODE" = "standalone" ]; then
  # ====================== Standalone模式（单机模式） ======================
  # --web-port $WEB_PORT：指定Web UI端口
  # --class-picker：Web UI中显示可选择的任务类
  LOCUST_OPTS="$LOCUST_OPTS --web-port $WEB_PORT --class-picker"
fi

# 打印启动提示
echo "=> Starting locust"
# 打印最终执行的完整命令（便于调试和日志审计）
echo "$LOCUST_CMD $LOCUST_OPTS"

# 执行Locust启动命令（拼接后的完整参数）
$LOCUST_CMD $LOCUST_OPTS