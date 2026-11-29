

# code automatically generated
# 网络协议定义
PACKET_DEFINE = {}
#-----------------------*******************ENUM(文件分割行)***************-------------------
PACKET_DEFINE["ENUM_START"] = 0	#---->
#-----------------------*******************Common(文件分割行)***************-------------------
PACKET_DEFINE["Common_HeartBeatReq"] = 10002	#--大厅心跳通知
PACKET_DEFINE["Common_HeartBeatRes"] = 10003	#---->
PACKET_DEFINE["Common_GameHeartBeatReq"] = 10004	#--游戏内TCP心跳
PACKET_DEFINE["Common_GameHeartBeatRes"] = 10005	#---->
PACKET_DEFINE["Common_ItemInfoSync"] = 10009	#--同步道具信息
PACKET_DEFINE["Common_BroadCastItem"] = 10010	#--广播
PACKET_DEFINE["Common_BroadCastLobbyReq"] = 10011	#--新手引导请求
PACKET_DEFINE["Common_BroadCastLobbyRes"] = 10012	#---->
PACKET_DEFINE["Common_HallGuideStepReq"] = 10014	#--新手引导步骤完成
PACKET_DEFINE["Common_HallGuideStepRes"] = 10015	#--新手引导步骤返回
PACKET_DEFINE["Common_ItemChangedSync"] = 10017	#--同步道具变化量信息
PACKET_DEFINE["Common_SwitchReq"] = 10018	#--功能开关
PACKET_DEFINE["Common_SwitchRes"] = 10019	#---->
#-----------------------*******************Error(文件分割行)***************-------------------
PACKET_DEFINE["Error_ErrorCodeRes"] = 10007	#--错误码提示
#-----------------------*******************Login(文件分割行)***************-------------------
PACKET_DEFINE["Login_SyncSwitchReq"] = 10092	#--同步开关信息
PACKET_DEFINE["Login_SyncSwitchRes"] = 10193	#---->
PACKET_DEFINE["Login_HwAuthReq"] = 10094	#--华为认证
PACKET_DEFINE["Login_HwAuthRes"] = 10095	#---->
PACKET_DEFINE["Login_CheckUserNameReq"] = 10096	#--注册验证昵称是否被占用请求
PACKET_DEFINE["Login_CheckUserNameRes"] = 10097	#---->
PACKET_DEFINE["Login_LogoutReq"] = 10098	#--登出
PACKET_DEFINE["Login_LogoutRes"] = 10099	#---->
PACKET_DEFINE["Login_LoginReq"] = 10100	#--登陆
PACKET_DEFINE["Login_LoginRes"] = 10101	#---->
PACKET_DEFINE["Login_RegistReq"] = 10102	#--用户注册
PACKET_DEFINE["Login_RegistRes"] = 10103	#---->