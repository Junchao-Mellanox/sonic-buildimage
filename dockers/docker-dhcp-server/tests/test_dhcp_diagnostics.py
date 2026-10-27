"""Offline checks for read-only snapshots and generated Kea logging config."""
import contextlib
import csv
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import jinja2


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('diagnostics', ROOT / 'dhcp-diagnostics.py')
diagnostics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics)


class Diagnostics(unittest.TestCase):
    def test_last_lease_row_wins_and_expired_rows_remain(self):
        with tempfile.TemporaryDirectory() as temp:
            config, leases = Path(temp) / 'config.json', Path(temp) / 'leases.csv'
            config.write_text(json.dumps({'Dhcp4': {'subnet4': [{'id': 10000}]}}))
            rows = [
                ['169.254.200.2', 'old-mac', '900', '2000', '10000'],
                ['169.254.200.1', 'dpu0-mac', '900', '2100', '10000'],
                ['169.254.200.2', 'new-mac', '0', '2200', '10000'],
                ['192.0.2.1', 'other-client', '900', '2300', '1'],
            ]
            with leases.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['address', 'hwaddr', 'valid_lifetime', 'expire', 'subnet_id'])
                writer.writerows(rows)
            before = leases.read_bytes()
            result = diagnostics.snapshot(config, leases)
            self.assertEqual(result['leases']['169.254.200.2']['hwaddr'], 'new-mac')
            self.assertEqual(result['leases']['169.254.200.2']['valid_lifetime'], '0')
            self.assertEqual(len(result['leases']), 2)
            self.assertEqual(before, leases.read_bytes())
            leases.unlink()
            self.assertEqual(diagnostics.snapshot(config, leases)['lease_status'], 'file-absent')

    def test_snapshot_errors_do_not_fail_hook(self):
        for error in (OSError('disk full'), ValueError('partial configuration')):
            with tempfile.TemporaryDirectory() as temp, patch.object(diagnostics, 'LOCK', Path(temp) / 'lock'), \
                    patch.object(diagnostics, 'snapshot', side_effect=error), contextlib.redirect_stderr(io.StringIO()):
                self.assertIsNone(diagnostics.main())

    def test_other_subnets_are_not_snapshotted(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / 'config.json'
            config.write_text(json.dumps({'Dhcp4': {'subnet4': [{'id': 1000}]}}))
            self.assertIsNone(diagnostics.snapshot(config, Path(temp) / 'absent.csv'))

    def test_overlapping_hook_does_not_wait(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(diagnostics, 'LOCK', Path(temp) / 'lock'), \
                patch.object(diagnostics.fcntl, 'flock', side_effect=BlockingIOError), \
                patch.object(diagnostics, 'snapshot') as snapshot:
            diagnostics.main()
            snapshot.assert_not_called()

    def test_repeated_snapshots_retain_old_and_new_client(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(diagnostics, 'LOCK', Path(temp) / 'lock'), \
                patch.object(diagnostics, 'OUTPUT', Path(temp)):
            for mac in ['old-mac', 'new-mac']:
                with patch.object(diagnostics, 'snapshot', return_value={'leases': {'169.254.200.2': mac}}):
                    diagnostics.main()
            saved = [json.loads(line) for line in (Path(temp) / 'midplane-leases.log').read_text().splitlines()]
            self.assertEqual([s['leases']['169.254.200.2'] for s in saved], ['old-mac', 'new-mac'])
            self.assertTrue(all(s['boot_id'] and s['uptime'] and s['utc'] for s in saved))

    def test_unchanged_snapshot_is_skipped_but_renewal_is_saved(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(diagnostics, 'LOCK', Path(temp) / 'lock'), \
                patch.object(diagnostics, 'OUTPUT', Path(temp)):
            for expire in ('2000', '2000', '2900'):
                data = {'leases': {'169.254.200.2': {'hwaddr': 'same-mac', 'expire': expire}}}
                with patch.object(diagnostics, 'snapshot', return_value=data):
                    diagnostics.main()
            records = (Path(temp) / 'midplane-leases.log').read_text().splitlines()
            self.assertEqual(len(records), 2)
            self.assertEqual(json.loads(records[-1])['leases']['169.254.200.2']['expire'], '2900')

    def test_failed_write_does_not_suppress_retry(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(diagnostics, 'LOCK', Path(temp) / 'lock'), \
                patch.object(diagnostics, 'OUTPUT', Path(temp)):
            with patch.object(diagnostics, 'snapshot', return_value={'leases': {}}), \
                    patch.object(diagnostics.SnapshotHandler, 'emit', side_effect=OSError('disk full')), \
                    contextlib.redirect_stderr(io.StringIO()):
                diagnostics.main()
            self.assertFalse((Path(temp) / 'lock.state').exists())
            with patch.object(diagnostics, 'snapshot', return_value={'leases': {}}):
                diagnostics.main()
            self.assertTrue((Path(temp) / 'lock.state').exists())
            self.assertEqual(len((Path(temp) / 'midplane-leases.log').read_text().splitlines()), 1)

    def test_logging_configuration_preserves_allocation_rules(self):
        template = jinja2.Template((ROOT / 'kea-dhcp4.conf.j2').read_text())
        repo = ROOT.parents[1]
        stock = subprocess.check_output(['git', 'show', 'bb739e610a:dockers/docker-dhcp-server/kea-dhcp4.conf.j2'],
                                        cwd=repo, text=True)
        for subnet_id in (10000, 1000):
            context = {'subnets': [{'id': subnet_id, 'subnet': '169.254.200.0/24',
                                   'pools': [{'range': '169.254.200.2 - 169.254.200.2',
                                              'client_class': 'switch:dpu1'}],
                                   'customized_options': {}, 'lease_time': 900,
                                   'dhcp_server_id_option': {'value': '169.254.200.254', 'always_send': 'true'}}],
                       'client_classes': [{'name': 'switch:dpu1', 'condition': "option[82].exists"}],
                       'customized_options': {}, 'hook_lib_path': '/hook.so',
                       'lease_path': '/var/lib/kea/kea-lease.csv', 'lease_update_script_path': '/etc/kea/lease_update.sh'}
            previous = json.loads(jinja2.Template(stock).render(**context))['Dhcp4']
            previous.pop('loggers')
            current = json.loads(template.render(**context))['Dhcp4']
            logs = current.pop('loggers')
            self.assertEqual(current, previous)
            self.assertEqual(len(logs), 1)
            self.assertIn('%d{', logs[0]['output_options'][0]['pattern'])
            self.assertGreater(logs[0]['output_options'][0]['maxsize'], 204800)
            self.assertEqual(logs[0]['severity'], 'INFO')
            self.assertEqual(logs[0]['debuglevel'], 0)

    def test_notification_exit_status_survives_snapshot_failure(self):
        # No real signal is sent: override the shell builtin and process lookup.
        source = (ROOT / 'lease_update.sh').read_text()
        for result in (0, 1):
            script = ('ps() { printf "123 dhcpservd\\n"; }; '
                      f'kill() {{ return {result}; }}; '
                      'timeout() { return 124; };\n') + source
            process = subprocess.run(['bash', '-c', script], capture_output=True, timeout=5)
            self.assertEqual(process.returncode, result)


if __name__ == '__main__':
    unittest.main()
