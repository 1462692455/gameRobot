#!/bin/bash

# ===================== 系统参数配置 =====================
# 调整系统最大文件打开数限制，避免高并发压测时出现"too many open files"错误
ulimit -n 100000

# ===================== 启动Master节点 =====================
# 打印启动提示，便于查看执行日志
echo "启动 Locust master..."
# nohup：让进程在后台运行，即使终端关闭也不终止
# locust 核心参数说明：
# -f locustfiles：指定压测脚本所在目录（或具体脚本文件）
# --web-port=8089：Locust Web管理界面端口
# --master-bind-port=5557：Master节点绑定的端口（用于和Worker通信）
# --class-picker：启用测试类选择功能（Web界面可选择要运行的压测类）
# --master：以Master模式启动
# > master.log 2>&1：将标准输出和错误输出重定向到master.log日志文件
# &：将进程放入后台运行
nohup locust -f locustfiles --web-port=8089 --master-bind-port=5557 --class-picker --master > master.log 2>&1 &

# ===================== 等待Master就绪 =====================
# 休眠4秒，确保Master节点完全启动后再启动Worker，避免Worker连接失败
sleep 4

# ===================== 启动Worker节点 =====================
# 循环启动6个Worker节点（循环范围{1..6}对应6个Worker）
for i in {1..6}; do
  # 打印当前启动的Worker序号，便于日志排查
  echo "启动 Locust worker $i..."
  # locust Worker参数说明：
  # --master-port=5557：指定Master节点的通信端口（需和Master的--master-bind-port一致）
  # --worker：以Worker模式启动
  # --master-host=localhost：指定Master节点的IP/主机名（本地部署填localhost）
  # > worker_$i.log：每个Worker生成独立的日志文件，便于区分不同Worker的运行日志
  nohup locust -f locustfiles --web-port=8089 --master-port=5557 --worker --master-host=localhost > worker_$i.log 2>&1 &
  # 每个Worker启动后休眠1秒，避免瞬间启动过多进程导致系统资源占用过高
  sleep 1
done

# ===================== 启动完成提示 =====================
echo "所有 Locust 节点已启动。"