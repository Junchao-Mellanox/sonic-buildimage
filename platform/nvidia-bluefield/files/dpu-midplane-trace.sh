# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
# Shared by bfnet (bash) and rc.local (dash). Logging must not fail the caller.
dpu_midplane_mark()
{
    local uptime=unknown rest boot=unknown utc=unknown mac=absent flags=absent assign=absent index=absent line
    {
        read -r uptime rest < /proc/uptime
        read -r boot < /proc/sys/kernel/random/boot_id
        utc=$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)
        if [ -r /sys/class/net/eth0-midplane/address ]; then
            read -r mac < /sys/class/net/eth0-midplane/address
            read -r flags < /sys/class/net/eth0-midplane/flags
            read -r assign < /sys/class/net/eth0-midplane/addr_assign_type
            read -r index < /sys/class/net/eth0-midplane/ifindex
        fi
        line="DPU_MIDPLANE boot=$boot uptime=$uptime utc=$utc pid=$$ event=$1 mac=$mac flags=$flags assign_type=$assign ifindex=$index ${2-}"
        # /var/log is included by generate_dump; do not truncate across boots.
        printf '%s\n' "$line" >> /var/log/dpu-midplane.log
        timeout --kill-after=0.1s 0.2s logger -t dpu-midplane -- "$line"
        # CI already records ttyAMA0 on the NPU's ttyUSB console. This copy
        # survives BFB reinstallation without DHCP, SSH or a pre-install pause.
        # Bound a blocked/missing serial sink; do not start background udev jobs.
        if [ -c /dev/ttyAMA0 ]; then
            timeout --kill-after=0.1s 0.2s sh -c 'printf "%s\n" "$1" > /dev/ttyAMA0' sh "$line"
        fi
    } >/dev/null 2>&1
    return 0
}
