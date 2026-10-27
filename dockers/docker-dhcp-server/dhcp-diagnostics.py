#!/usr/bin/env python3
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Best-effort midplane lease/configuration snapshots for host techsupport.

The live Kea database is never changed. This is a file observation, not an
atomic server transaction: use the Kea transaction log for allocation order.
"""
import csv
import datetime
import fcntl
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys


CONFIG = Path('/etc/kea/kea-dhcp4.conf')
LEASES = Path('/var/lib/kea/kea-lease.csv')
OUTPUT = Path('/var/log/kea')  # Bind-mounted to the NPU's /var/log/dhcp-server.
LOCK = Path('/run/kea/dhcp-diagnostics.lock')
MIDPLANE_SUBNET_ID = 10000


class SnapshotHandler(RotatingFileHandler):
    def handleError(self, record):
        # Do not cache a snapshot as saved when the logging write failed.
        raise


def snapshot(config_path=CONFIG, lease_path=LEASES):
    config = json.loads(config_path.read_text())['Dhcp4']
    subnets = [s for s in config.get('subnet4', []) if s['id'] == MIDPLANE_SUBNET_ID]
    if not subnets:
        return None
    leases = {}
    # CSV is append-only between Kea compactions; the last row for an IP wins.
    # Preserve lifetime=0/expired rows too, rather than treating them as absent.
    try:
        with lease_path.open(newline='') as stream:
            for row in csv.DictReader(stream):
                if row.get('subnet_id') == str(MIDPLANE_SUBNET_ID):
                    leases[row['address']] = row
        lease_status = 'observed'
    except FileNotFoundError:
        lease_status = 'file-absent'
    return {'subnets': subnets, 'client_classes': config.get('client-classes', []),
            'lease_database': config.get('lease-database', {}),
            'leases': leases, 'lease_status': lease_status}


def main():
    try:
        # Hooks may overlap. Never wait behind another diagnostic invocation.
        with LOCK.open('w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            data = snapshot()
            if data is None:
                return
            boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            fingerprint = hashlib.sha256((boot_id + json.dumps(data, sort_keys=True)).encode()).hexdigest()
            cache = LOCK.with_suffix('.state')
            log_path = OUTPUT / 'midplane-leases.log'
            try:
                if cache.read_text() == fingerprint and log_path.is_file():
                    return
            except OSError:
                pass  # A missing/unreadable cache must not suppress evidence.
            data.update(event='lease-file-snapshot',
                        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        uptime=Path('/proc/uptime').read_text().split()[0],
                        boot_id=boot_id)
            OUTPUT.mkdir(parents=True, exist_ok=True)
            handler = SnapshotHandler(log_path, maxBytes=2 * 1024 * 1024, backupCount=4)
            try:
                handler.emit(logging.LogRecord('dhcp-diagnostics', logging.INFO, __file__, 0,
                                               json.dumps(data, sort_keys=True), (), None))
            finally:
                handler.close()
            cache.write_text(fingerprint)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        # The caller's DHCP behavior must not depend on diagnostic storage.
        print(f'dhcp-diagnostics: snapshot unavailable: {error}', file=sys.stderr)


if __name__ == '__main__':
    main()
