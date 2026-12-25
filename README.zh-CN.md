# SM8550-WoA-Modem

[English](README.md) | **简体中文**

> **开源**高通骁龙 8 Gen 2（**SM8550 / Snapdragon X70 5G + IPA v5.5**）Windows 11 ARM64 蜂窝基带内核驱动与固件提取套件。
>
> 纯 C 实现的 Windows on ARM 基带协议栈：**PIL/SCM/PAS → GLINK/QRTR → 内存 RMTFS/TFTP（零 UFS NV 写入）→ IPA v5.5 GSI 零拷贝 → Windows 11 原生 MBBCx 1.0 / NetAdapterCx 2.4 / MBIMEx 2.0（原生 5G 图标 + 双卡切换 + 热插拔）**。

[![SoC](https://img.shields.io/badge/SoC-SM8550%20%2F%20Snapdragon%20X70%205G-red)]()
[![Framework](https://img.shields.io/badge/Windows-MBBCx%201.0%20%2B%20NetAdapterCx%202.4%20%2B%20MBIMEx%202.0-blue)]()
[![Safety](https://img.shields.io/badge/NV%20Safety-100%25%20RAM--Backed%20(Zero%20UFS%20Writes)-brightgreen)]()
[![License](https://img.shields.io/badge/License-BSD--2--Clause--Patent-orange)]()

---

## 核心特性（已实机验证）

- **原生 Windows 11 5G 蜂窝体验（MBBCx 1.0 + MBIMEx 2.0）**：
  - 任务栏、快速设置与 `netsh mbn` 原生识别并动态显示 **`5G`**（驻留 5G NR SA 时）与 **`LTE`**（室内切回 LTE 时无缝切换）；
  - 通过标准 `MBIM_CID_IP_CONFIGURATION` 由系统 `MbbCx.sys` 原生下发 IPv4 / 网关 / DNS / MTU，无需手写路由或注册表黑魔法。
- **双卡槽切换、持久化与免切卡零 PII 运营商识别（Dual-SIM + Hot-Swap）**：
  - 实现 `MBIM_CID_MS_SYS_CAPS`、`MBIM_CID_MS_DEVICE_CAPS_V2`、`MBIM_CID_MS_DEVICE_SLOT_MAPPINGS`、`MBIM_CID_MS_SLOT_INFO_STATUS`；
  - 支持在 Windows 11「设置 → 蜂窝网络」或命令行即时切换 **SIM 1 ↔ SIM 2**（无竞态两步 `DEPROVISION_GW` → `PROVISION_GW`）、动态 3GPP Profile 匹配（`CMNET` / `3GNET`）与 `WDS_PRIMARY_SUBS` 订阅绑定、重启持久化 `ActiveSlot`、按当前卡槽精确同步系统运营商名称（`SocratesNet v3.0.2.0`），并每 3 秒感知插拔卡事件；
  - 内核态通过 `QMI_UIM_GET_SLOTS_STATUS (0x0047)` 免切卡不断网识别双槽运营商代码（仅解析前 3 字节 BCD IIN 前缀，**严禁**向用户态或日志暴露真实 ICCID / IMSI / IMEI / 手机号），`socrates_modem_ctl status` 输出 `SLOTS : 1=CMCC 2=CUCC`。
- **高通 IPA v5.5 GSI 硬件加速数据面**：
  - MPSS 启动发现 IPA 服务后**立即异步初始化 IPA v5.5 + 4 条 GSI 通道**（与安卓原生时序一致，避免 5G SA 初始 PDU 会话超时）；
  - 1:1 256 槽 TX 缓冲池 + 背压保护 + 忙轮询 RX 批处理，经 `\Callback\SocratesModemNet` 零拷贝桥接至 NetAdapterCx `NET_RING`。
- **绝对安全：零 UFS NV 写入**：
  - RMTFS 与 TFTP 服务端 100% 在内核非分页内存中运行，**绝不向手机 UFS 的 `modemst1/modemst2/fsg/fsc` 写入任何字节**，回切安卓基带/IMEI/射频校准 100% 无损。
- **实机验证数据（Redmi K60 Pro / SM8550，中国联通 5G SA n78 & 中国移动 5G SA n41）**：
  - 延迟：`ping 223.5.5.5` **26–59 ms，0% 丢包**；
  - 吞吐：单线程 HTTPS 20 MB 下载 **55–103 Mbps**（6.88–12.87 MB/s），5–8 MB 上传 **HTTP 200**，MPSS 零崩溃；
  - 离线自动化测试：**54/54 单元测试全部通过**。

---

## 架构总览

```text
Windows 11 WwanSvc / TCPIP.sys / MbbCx.sys / NetAdapterCx.sys
                          │ (MBIM 1.0 + MBIMEx 2.0 & NET_RING)
                  SocratesNet.sys (KMDF 1.33 + MbbCx 1.0)
                          │ (\Callback\SocratesModemNet 零拷贝桥接)
                 SocratesModem.sys (WDM 常驻基带驱动)
          ┌───────────────┼───────────────┐
   SCM/PAS & Early IPA   GLINK / QRTR    RAM-Only RMTFS / TFTP
   (IPA v5.5 GSI 4ch)  (QMI DMS/NAS/UIM/WDS)  (零 UFS NV 写入)
          └───────────────┴───────────────┘
                  Snapdragon X70 MPSS (SM8550)
```

更多底层细节与其他 SM8550 机型移植指南请见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 与 [docs/UEFI_CHECK.md](docs/UEFI_CHECK.md)。

---

## 仓库目录结构

```text
SM8550-WoA-Modem/
├── certs/                        # 测试签名公钥证书 (仅公钥 .cer，不含私钥)
├── docs/                         # 架构说明与 SM8550 跨机型移植检查清单
├── driver/
│   ├── resident/                 # SocratesModemDrv.c、SocratesNetDrv.c、socrates_ipa.h、socrates_mbim.h、构建与签名脚本
│   └── core/                     # 平台无关的 SMEM / GLINK / IPCC / SMP2P / SCM / PAS / QMI 解析头文件
├── tools/
│   ├── Extract-ModemFirmware.py  # 从用户本机安卓通过 ADB 提取高通专有固件 (支持任意 SM8550 机型)
│   ├── Install-ModemDriver.ps1   # Windows 11 ARM64 一键安装脚本 (导入公钥 + 注册自启服务 + 安装 MBBCx 网卡)
│   ├── Switch-CellularSim.ps1    # 一键切换 SIM 1 <-> SIM 2
│   └── ...                       # DTB / GLINK / RMTFS 离线审计与诊断工具
└── tests/                        # 54 项 C/Python 离线单元测试
```

---

## 快速安装指南

> ⚠️ **声明**：本仓库仅包含开源驱动代码，**不包含**任何高通专有固件（`modem.mdt`、`ipa_fws.mdt` 等）或个人 NV/SIM 数据。请使用 `tools/Extract-ModemFirmware.py` 从你自己的手机安卓系统中提取固件。

### 1. 从本机安卓提取基带与 IPA 固件（电脑端执行）
手机在 Android 下开启 USB 调试与 Root，运行：
```bash
# Redmi K60 Pro (socrates) 默认直接校验；其他 SM8550 机型可加 --device <代号> 或 --skip-device-check
python tools/Extract-ModemFirmware.py --out ./modem_fw_extracted
```
将生成的 `socrates_modem/` 目录拷贝到手机 Windows 11 的 `C:\Windows\System32\drivers\socrates_modem\`。

### 2. 开启测试签名并一键安装驱动（手机 Windows 11 管理员 PowerShell）
```powershell
# 如尚未开启测试签名，请先开启并重启一次
bcdedit /set testsigning on

# 解压 Release 压缩包后运行一键安装脚本
Set-ExecutionPolicy Bypass -Scope Process -Force
.\Install-ModemDriver.ps1
```
安装完成后**干净重启**并重新引导进入 Windows 11（冷启动让 `SocratesModem` 自动加载并完成早期 IPA 初始化）。

### 3. 验证与双卡切换
```powershell
# 查看基带、频段、RSRP/SNR 状态
socrates_modem_ctl.exe status

# 查看双卡槽状态与 5G 连接信息
netsh mbn show slotstatus interface=*
netsh mbn show connection interface=*

# 切换 SIM 1 / SIM 2（也可在 Windows 设置 -> 蜂窝网络 切换）
.\tools\Switch-CellularSim.ps1 -Slot 1
.\tools\Switch-CellularSim.ps1 -Slot 2
```

---

## 从源码构建与运行测试

- **运行全部 54 项离线单元测试**：
  ```bash
  python -X utf8 -m unittest discover -s tests -v
  ```
- **交叉编译 ARM64 驱动**（需 Linux + `clang-18` + `lld-link-18` + `osslsigncode` + WDK 10.0.26100.0 + KMDF 1.33 / NetAdapterCx 2.4 / MbbCx 1.0）：
  ```bash
  set WOA_BUILD_VM=vm@<your-wdk-vm>
  python -X utf8 driver/resident/build_resident.py
  ```

---

## 移植到其他 SM8550 手机

本驱动的核心协议栈（GLINK/QRTR、RMTFS/TFTP、IPA v5.5 GSI、MBBCx/MBIMEx 2.0）对所有 **SM8550（骁龙 8 Gen 2）** 机型通用。移植到小米 13 / 一加 11 / 三星 S23 等同平台设备时，只需核对：
1. 设备的 `fdt.dtb` 中 `mpss` / `rmtfs` / `ipa` 保留内存基址与大小（可用 `tools/radio_dtb.py` 和 `tools/glink_map.py` 一键检查）；
2. IPCC 中断共享回调 `\Callback\SocratesModemIpcc`（或直接注册独立 IPCC 中断）；
3. `Extract-ModemFirmware.py --skip-device-check` 提取本机固件即可验证。

欢迎其他 SM8550 / SM8650 WoA 开发者提交 PR 与适配报告！
