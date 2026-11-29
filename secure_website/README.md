README.md
# 安全测试网站
用于捕获项目的客户端到服务器通信协议，并实时显示协议内容，提供在线篡改协议功能

## 功能
- 支持项目接入
- 实时捕获，显示协议内容，实时篡改上行、下行协议，可提前设定特定协议的自动篡改功能
- 支持拦截上行、下行协议，模拟弱网环境下的安全测试

## 客户端安装
模拟器开启root权限，安装proxydroid软件，将代理指向安全测试网站

## 服务器依赖安装
```bash
pip install locust
pip install protobuf
pip install xxtea-py
pip install flask_bootstrap
pip install xxhash
```

## 安全测试网站本地启动
```bash
# 通过指定环境变量参数，设定网站侦听的代理端口，网站端口
windows：
set WebAgentPort=7000
set WebPort=7001
linux:
export WebAgentPort=7000
export WebPort=7001

# 指定测试项目，同时只能指定一个项目，如果未指定项目，将设置为默认捕鱼大咖项目
set SecurityProject=bydk   //捕鱼大咖项目
#set SecurityProject=yldr   //鱼乐达人项目
#set SecurityProject=lele   //乐乐捕鱼项目
#set SecurityProject=p8   //皇冠斗地主项目
#set SecurityProject=007   //007项目

# 启动网站
set SecurityProject=bydk
set WebAgentPort=7000
set WebPort=7001
python web.py
```

## 安全测试网站服务器（生产环境）部署

- host：10.150.2.25
- 方式：docker容器化（单人单容器）

## 各项目使用说明
通过质效平台 http://test-quality-data.youxinhuyu.cn/ 【安全测试工具】-》【协议测试】菜单根据选项分别启动不同项目的协议测试。