# SM8550-WoA-Modem

**English** | [简体中文](README.zh-CN.md)

> **Open-source** Qualcomm Snapdragon 8 Gen 2 (**SM8550 / Snapdragon X70 5G + IPA v5.5**) cellular baseband kernel driver and firmware extraction toolkit for **Windows 11 ARM64**.
>
> Pure-C implementation on Windows on ARM: **PIL/SCM/PAS → GLINK/QRTR → RAM-backed RMTFS/TFTP (Zero UFS NV Writes) → IPA v5.5 GSI Zero-Copy Data Path → Native Windows 11 MBBCx 1.0 / NetAdapterCx 2.4 / MBIMEx 2.0 (Native `5G` Icon + Dual-SIM Switching + Hot-Swap)**.

[![SoC](https://img.shields.io/badge/SoC-SM8550%20%2F%20Snapdragon%20X70%205G-red)]()
[![Framework](https://img.shields.io/badge/Windows-MBBCx%201.0%20%2B%20NetAdapterCx%202.4%20%2B%20MBIMEx%202.0-blue)]()
[![Safety](https://img.shields.io/badge/NV%20Safety-100%25%20RAM--Backed%20(Zero%20UFS%20Writes)-brightgreen)]()
[![License](https://img.shields.io/badge/License-BSD--2--Clause--Patent-orange)]()

---

## Key Features (Hardware-Verified)

- **Native Windows 11 5G Experience (`MBBCx 1.0 + MBIMEx 2.0`)**:
  - Dynamically reports **`5G`** (on 5G NR SA) and **`LTE`** (on LTE handover) natively in the Windows 11 taskbar, Quick Settings, and `netsh mbn`;
  - Native IPv4 / Gateway / DNS / MTU provisioning via `MBIM_CID_IP_CONFIGURATION` handled directly by `MbbCx.sys` (no `netio.sys` hacks or registry overrides).
- **Dual-SIM Slot Switching, Persistence & Zero-PII Dual-Slot Carrier Detection**:
  - Implements `MBIM_CID_MS_SYS_CAPS`, `MBIM_CID_MS_DEVICE_CAPS_V2`, `MBIM_CID_MS_DEVICE_SLOT_MAPPINGS`, and `MBIM_CID_MS_SLOT_INFO_STATUS`;
  - Online **SIM 1 ↔ SIM 2** switching from Windows 11 Settings or CLI (`Switch-CellularSim.ps1`) using race-free two-step `DEPROVISION_GW` → `PROVISION_GW`, dynamic 3GPP profile matching (`CMNET` / `3GNET`) with `WDS_PRIMARY_SUBS` binding, `ActiveSlot` registry persistence across reboots, accurate per-slot PLMN / provider name synchronization (`SocratesNet v3.0.2.0`), and 3-second UIM hot-swap detection;
  - Switch-free, zero-PII dual-slot carrier detection via `QMI_UIM_GET_SLOTS_STATUS (0x0047)` (inspecting only the 3-byte BCD IIN prefix inside the kernel — never logging or exposing real ICCID/IMSI/IMEI/MSISDN), displayed by `socrates_modem_ctl status` as `SLOTS : 1=CMCC 2=CUCC`.
- **Hardware-Accelerated Qualcomm IPA v5.5 GSI Data Path**:
  - Early asynchronous IPA v5.5 + 4-channel GSI bring-up as soon as MPSS announces QMI service `0x31` (matching Android bring-up order to avoid 5G SA initial PDU timer timeouts);
  - 1:1 256-slot TX buffer pool with ring backpressure + busy-drain RX batching bridged zero-copy over `\Callback\SocratesModemNet` to NetAdapterCx `NET_RING`.
- **Zero UFS NV Writes (100% Android-Safe)**:
  - Both RMTFS and TFTP servers operate exclusively in non-paged kernel RAM — **zero bytes are ever written to `modemst1`, `modemst2`, `fsg`, or `fsc`** on UFS, keeping Android baseband/IMEI/RF calibration completely untouched.
- **Live Benchmarks (Redmi K60 Pro / SM8550, China Unicom 5G SA n78 & China Mobile 5G SA n41)**:
  - Latency: `ping 223.5.5.5` **26–59 ms, 0% packet loss**;
  - Throughput: Single-stream HTTPS 20 MB download **55–103 Mbps** (6.88–12.87 MB/s), 5–8 MB upload **HTTP 200**, zero MPSS crashes;
  - Unit tests: **54/54 offline C & Python tests passing**.

---

## Architecture Overview

```text
Windows 11 WwanSvc / TCPIP.sys / MbbCx.sys / NetAdapterCx.sys
                          │ (MBIM 1.0 + MBIMEx 2.0 & NET_RING)
                  SocratesNet.sys (KMDF 1.33 + MbbCx 1.0)
                          │ (\Callback\SocratesModemNet zero-copy bridge)
                 SocratesModem.sys (WDM Resident Baseband Driver)
          ┌───────────────┼───────────────┐
   SCM/PAS & Early IPA   GLINK / QRTR    RAM-Only RMTFS / TFTP
   (IPA v5.5 GSI 4ch)  (QMI DMS/NAS/UIM/WDS)  (Zero UFS NV Writes)
          └───────────────┴───────────────┘
                  Snapdragon X70 MPSS (SM8550)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/UEFI_CHECK.md](docs/UEFI_CHECK.md) for low-level design notes and SM8550 porting details.

---

## Repository Layout

```text
SM8550-WoA-Modem/
├── certs/                        # Public test-signing certificate ONLY (.cer, no private keys)
├── docs/                         # Architecture notes & SM8550 porting checklist
├── driver/
│   ├── resident/                 # SocratesModemDrv.c, SocratesNetDrv.c, socrates_ipa.h, socrates_mbim.h, build & catalog scripts
│   └── core/                     # Portable SMEM / GLINK / IPCC / SMP2P / SCM / PAS / QMI protocol headers
├── tools/
│   ├── Extract-ModemFirmware.py  # ADB firmware extractor for any rooted SM8550 Android phone
│   ├── Install-ModemDriver.ps1   # Standalone Windows 11 ARM64 installer
│   ├── Switch-CellularSim.ps1    # One-command SIM 1 <-> SIM 2 switcher
│   └── ...                       # Offline DTB / GLINK / RMTFS audit & diagnostic utilities
└── tests/                        # 54 offline C & Python unit tests
```

---

## Quick Installation

> ⚠️ **Notice**: This repository contains open-source driver code only and does **NOT** redistribute proprietary Qualcomm firmware blobs (`modem.mdt`, `ipa_fws.mdt`, etc.) or personal NV/SIM data. Extract firmware directly from your own phone using `tools/Extract-ModemFirmware.py`.

### 1. Extract Firmware from Your Own Android Device (on PC)
Connect your rooted SM8550 phone in Android with USB debugging enabled:
```bash
# Default checks for socrates (Redmi K60 Pro); for other SM8550 phones pass --device <codename> or --skip-device-check
python tools/Extract-ModemFirmware.py --out ./modem_fw_extracted
```
Copy the generated `socrates_modem/` directory to `C:\Windows\System32\drivers\socrates_modem\` on Windows 11 ARM64.

### 2. Enable Test Signing & Run Installer (Administrator PowerShell on Windows 11)
```powershell
# Enable test signing if not already enabled (reboot once afterwards)
bcdedit /set testsigning on

# Extract the Release zip and run the installer
Set-ExecutionPolicy Bypass -Scope Process -Force
.\Install-ModemDriver.ps1
```
Perform a **clean reboot** into Windows 11 so `SocratesModem` loads from cold boot with early IPA initialization.

### 3. Verify 5G & Switch SIM Slots
```powershell
# Check live MPSS, RAT, band, RSRP/SNR status
socrates_modem_ctl.exe status

# Check Windows native dual-SIM slot status and 5G connection
netsh mbn show slotstatus interface=*
netsh mbn show connection interface=*

# Switch SIM 1 <-> SIM 2 (or use Windows Settings -> Network & internet -> Cellular)
.\tools\Switch-CellularSim.ps1 -Slot 1
.\tools\Switch-CellularSim.ps1 -Slot 2
```

---

## Building from Source & Running Tests

- **Run all 54 offline unit tests**:
  ```bash
  python -X utf8 -m unittest discover -s tests -v
  ```
- **Cross-compile ARM64 drivers** (requires Linux + `clang-18` + `lld-link-18` + `osslsigncode` + WDK 10.0.26100.0 + KMDF 1.33 / NetAdapterCx 2.4 / MbbCx 1.0):
  ```bash
  set WOA_BUILD_VM=vm@<your-wdk-vm>
  python -X utf8 driver/resident/build_resident.py
  ```

---

## Porting to Other SM8550 Devices

The core stack (GLINK/QRTR, RAM-only RMTFS/TFTP, IPA v5.5 GSI, MBBCx 1.0 / MBIMEx 2.0) is shared across **Snapdragon 8 Gen 2 (SM8550)** smartphones (e.g., Xiaomi 13 series, OnePlus 11, Galaxy S23, Redmi K60 Pro). To port to another SM8550 device:
1. Verify `mpss` / `rmtfs` / `ipa` reserved-memory regions in your device's `fdt.dtb` using `tools/radio_dtb.py` and `tools/glink_map.py`;
2. Provide the IPCC shared interrupt callback `\Callback\SocratesModemIpcc` (or wire an independent IPCC interrupt);
3. Extract your device's firmware via `Extract-ModemFirmware.py --skip-device-check`.

Pull requests and porting reports for other SM8550 / SM8650 devices are welcome!
