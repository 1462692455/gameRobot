@echo off
:: 关闭命令行回显，让执行过程更简洁
:: 启动Locust主节点（master），并打开新的cmd窗口保持运行
:: 参数说明：
:: -f locustfiles  指定测试脚本所在目录（locustfiles）
:: --class-picker  启用类选择器（可以选择要运行的测试类）
:: --master        以主节点模式运行
start cmd.exe /k locust -f locustfiles --class-picker --master

:: 延迟1秒，确保主节点完全启动后再启动工作节点（避免连接失败）
:: /t 1  指定延迟时间为1秒
:: /nobreak  禁止用户按任意键跳过延迟
timeout /t 1 /nobreak

:: 启动Locust工作节点（worker），连接本地主节点，打开新的cmd窗口保持运行
:: 参数说明：
:: --worker        以工作节点模式运行
:: --master-host=localhost  指定主节点的地址为本地（localhost）
start cmd.exe /k locust -f locustfiles --worker --master-host=localhost