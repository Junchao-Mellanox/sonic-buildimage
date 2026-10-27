#!/bin/bash
#
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

midplane_iface=eth0-midplane

start()
{
    /usr/bin/mst start

    /usr/local/bin/mlnx-fw-manager --status
    if [[ $? != "0" ]]; then
        echo "BF3 DPU firmware upgrade status check failed. Please check the firmware upgrade status manually."
        exit 1
    fi
}

stop()
{
    /usr/bin/ip addr flush dev Ethernet0
    return 0
}

configure_midplane_iface()
{
    local read_rc set_rc error_fd error_file=/run/dpu-midplane-ip-error.$$
    if [ -r /usr/local/lib/dpu-midplane-trace.sh ]; then
        . /usr/local/lib/dpu-midplane-trace.sh
    else
        dpu_midplane_mark() { :; }
    fi
    dpu_midplane_mark bfnet-enter "action=${ACTION-} seqnum=${SEQNUM-} devpath=${DEVPATH-}"
    # Get the MAC address of the mgmt interface
    if { exec {error_fd}>"$error_file"; } 2>/dev/null; then
        mgmt_mac=$(cat /sys/devices/platform/MLNXBF17:00/net/*/address 2>&$error_fd)
        read_rc=$?
        exec {error_fd}>&-
        cat "$error_file" >&2
    else
        mgmt_mac=$(cat /sys/devices/platform/MLNXBF17:00/net/*/address)
        read_rc=$?
    fi
    dpu_midplane_mark bfnet-source "read_rc=$read_rc expected=$mgmt_mac"
    if [ -s "$error_file" ]; then
        dpu_midplane_mark bfnet-source-error "stderr=$(head -c 512 "$error_file" | tr '\n\r' '  ')"
    fi

    # Keep the stock command/arguments and return code, even if logging fails.
    if { exec {error_fd}>"$error_file"; } 2>/dev/null; then
        ip link set dev $midplane_iface address $mgmt_mac 2>&$error_fd
        set_rc=$?
        exec {error_fd}>&-
        cat "$error_file" >&2
    else
        ip link set dev $midplane_iface address $mgmt_mac
        set_rc=$?
    fi
    dpu_midplane_mark bfnet-result "set_rc=$set_rc expected=$mgmt_mac"
    if [ -s "$error_file" ]; then
        # Preserve the error in both local logs and the NPU console capture.
        dpu_midplane_mark bfnet-error "stderr=$(head -c 512 "$error_file" | tr '\n\r' '  ')"
    fi
    rm -f "$error_file"
    return "$set_rc"
}

case "$1" in
    start|stop)
        $1
        ;;
    configure-midplane-iface)
        configure_midplane_iface
        ;;
    *)
        echo "Usage: $0 {start|stop|configure-midplane-iface}"
        exit 1
        ;;
esac
