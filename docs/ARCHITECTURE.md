# SM8550-WoA-Modem 架构与跨机型移植说明

## 1. 驱动分层设计

| 模块 | 文件 | 职责 |
| :--- | :--- | :--- |
| **常驻基带 WDM 驱动** | `driver/resident/SocratesModemDrv.c` | PIL/SCM/PAS 加载与管理 MPSS、GLINK IPCRTR + QRTR 路由、100% 内存 RMTFS/TFTP 服务、QMI DMS/UIM/NAS/WDS 控制面、早期异步 IPA 初始化、MPSS SSR 自动恢复 |
| **IPA v5.5 GSI 引擎** | `driver/resident/socrates_ipa.h` | IPA 时钟/QMP 投票、SMMU Identity Bypass、PAS 15 (`ipa_fws`) 加载、4 条 GSI 通道（`CMD_TX`、`LAN_RX`、`MODEM_TX`、`MODEM_RX`）、QMAPv5 8B 头编解码、1:1 256 槽 TX 背压与批处理 RX |
| **MBBCx 5G 蜂窝网卡** | `driver/resident/SocratesNetDrv.c` | KMDF 1.33 + NetAdapterCx 2.4 + MbbCx 1.0，实现 MBIM 1.0 + MBIMEx 2.0（原生 `5G` 图标、双卡槽 `SYS_CAPS`/`SLOT_MAPPINGS`/`SLOT_INFO_STATUS`、热插拔推送、`NET_RING` 零拷贝收发） |
| **MBIM 协议编解码器** | `driver/resident/socrates_mbim.h` | 零依赖纯 C USB-IF MBIM 1.0 + Microsoft MBIMEx 2.0 报文封装与解析 |
| **内核零拷贝桥接契约** | `driver/resident/socrates_net_bridge.h` | `\Callback\SocratesModemNet`（v3 `0x534E4557`），解耦基带控制/数据面与上层网卡框架 |
| **用户态管理工具** | `driver/resident/SocratesModemCtl.cs` | 实时状态查询、QMI 透传、IPA 计数查询、PnP 根设备创建 (`install-net`) |

## 2. 关键工程经验（避坑记录）

1. **早期异步 IPA 初始化**：MPSS 启动并宣告 QMI 服务 `0x31 (49)` 后必须立刻异步完成 `IPA_INIT_DRIVER (0x0021)` 与 `IPA_INIT_COMPLETE (0x0022)`，否则 5G NR SA 初始 PDU 会话建立期间会触发 `nr5g_rrc_misc.c:659: DS wait timer expired`。
2. **禁止在已激活 IPA 状态下热重启 `SocratesModem.sys`**：IPA 固件与 GSI 通道在硬件级已武装，更新 `SocratesModem.sys` 必须通过干净重启冷启加载；而 `SocratesNet.sys` 可随时热插拔更新。
3. **QMI WDS 拨号序列**：SM8550 上应严格使用 `BIND_MUX_DATA_PORT (0x00A2)` → `BIND_SUBSCRIPTION (0x00AF)` → `SET_IP_FAMILY (0x004D)` → `WDS_START (0x0020, profile=1)`，避免裸传 `TLV 0x14 (APN)` 触发 `ds_rmnet_meta_sm.c:5622` 断言。
4. **双卡无竞态切卡**：先通过 `QMI_UIM_CHANGE_PROVISIONING_SESSION (0x0038, activate=0)` 注销旧槽位 `PRIMARY_GW`，待下一轮 `GET_CARD_STATUS` 确认 `gw_pri == 0xFFFF` 后再 `activate=1` 激活目标槽位。
5. **NetAdapterCx RX 通知防死锁**：在 `EvtCreateRxQueue` 中重置环形队列并武装 `RxNotifyEnabled = TRUE`，收包回调只要 `RxQueue != NULL` 即无条件调用 `NetRxQueueNotifyMoreReceivedPacketsAvailable`。
