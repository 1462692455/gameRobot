#!/bin/bash

# ========== 启动 Locust 主节点 ==========
echo "启动 Locust 主节点..."
osascript -e 'tell application "Terminal"
    do script "cd '$(pwd)' && locust -f locustfiles --class-picker --master"
    set title of window 1 to "Locust Master"
end tell'

# 等待主节点启动
sleep 3

# ========== 启动 worker 1 ==========
echo "启动工作节点 1..."
osascript -e 'tell application "Terminal"
    do script "cd '$(pwd)' && locust -f locustfiles --worker --master-host=localhost"
    set title of window 1 to "Locust Worker 1"
end tell'

# ========== 启动 worker 2 ==========
echo "启动工作节点 2..."
osascript -e 'tell application "Terminal"
    do script "cd '$(pwd)' && locust -f locustfiles --worker --master-host=localhost"
    set title of window 1 to "Locust Worker 2"
end tell'

echo ""
echo "✅ 集群启动完成！"
echo "🌐 访问地址：http://localhost:8089"