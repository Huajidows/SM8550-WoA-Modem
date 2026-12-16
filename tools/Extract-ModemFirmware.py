#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""
Extract-ModemFirmware.py - Extract proprietary Qualcomm MPSS & IPA firmware
directly from the user's own SM8550 Android phone over ADB (root).

No proprietary Qualcomm firmware blobs are redistributed in this repository.
Copy the extracted `socrates_modem/` directory to:
    C:\Windows\System32\drivers\socrates_modem\
on your Windows 11 ARM64 installation.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess


def adb(serial: str | None, *args: str) -> bytes:
    cmd = ["adb"]
    if serial:
        cmd += ["-s", serial]
    cmd += list(args)
    return subprocess.check_output(cmd)


def verify_device(serial: str | None, expected_device: str | None) -> str:
    dev = adb(serial, "shell", "getprop", "ro.product.device").decode("utf-8", "replace").strip()
    soc = adb(serial, "shell", "getprop", "ro.board.platform").decode("utf-8", "replace").strip()
    if expected_device and dev != expected_device:
        raise SystemExit(
            f"[ERROR] Connected device is '{dev}' (platform='{soc}'), expected '{expected_device}'. "
            f"Pass --device {dev} or --skip-device-check to extract from another SM8550 device."
        )
    print(f"[OK] Connected device: {dev} (platform={soc})")
    return dev


def pull_glob(serial: str | None, remote_dir: str, pattern: str, local_dir: pathlib.Path) -> int:
    local_dir.mkdir(parents=True, exist_ok=True)
    cmd = f"su -c 'ls {remote_dir}/{pattern} 2>/dev/null'"
    try:
        out = adb(serial, "shell", cmd).decode("utf-8", "replace")
    except subprocess.CalledProcessError:
        return 0
    files = [line.strip() for line in out.splitlines() if line.strip()]
    count = 0
    for fpath in files:
        name = pathlib.PurePosixPath(fpath).name
        data = adb(serial, "exec-out", f"su -c 'cat {fpath}'")
        if data:
            (local_dir / name).write_bytes(data)
            count += 1
    return count


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract Qualcomm MPSS/IPA firmware from your own SM8550 phone.")
    ap.add_argument("--serial", default=None, help="Optional ADB device serial.")
    ap.add_argument("--device", default="socrates", help="Expected ro.product.device (default: socrates).")
    ap.add_argument("--skip-device-check", action="store_true", help="Allow extracting from any SM8550 device.")
    ap.add_argument("--out", default="modem_fw_extracted", help="Output directory.")
    args = ap.parse_args()

    verify_device(args.serial, None if args.skip_device_check else args.device)
    out = pathlib.Path(args.out)
    modem_dir = out / "socrates_modem"

    print("[1/2] Extracting MPSS + IPA firmware from /vendor/firmware_mnt/image -> socrates_modem/ ...")
    n_modem = 0
    for pat in ("modem.*", "modem_pr*", "mba.*", "qdsp6m.*", "ipa_fws.*"):
        n_modem += pull_glob(args.serial, "/vendor/firmware_mnt/image", pat, modem_dir)

    print("[2/2] Checking /vendor/firmware for ipa_fws.* ...")
    n_ipa = pull_glob(args.serial, "/vendor/firmware", "ipa_fws.*", modem_dir)
    print(f"[OK] Extracted {n_modem + n_ipa} files into {modem_dir}")

    required = ["modem.mdt", "ipa_fws.mdt"]
    missing = [f for f in required if not (modem_dir / f).is_file()]
    if missing:
        print(f"[WARN] Missing expected files: {missing} (check firmware partition path on your ROM)")
    else:
        print("\n[DONE] Copy the extracted folder to Windows 11:")
        print(f"       {modem_dir} -> C:\\Windows\\System32\\drivers\\socrates_modem\\")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
