"""Verify diagnostic sink failures preserve MAC/DHCP command behavior."""
import os
import pty
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[3]
TRACE = REPO / "platform/nvidia-bluefield/files/dpu-midplane-trace.sh"
BASE = "bb739e610a"


class ShellParity(unittest.TestCase):
    def run_pair(self, component, case, writable=True, helper=True, logger_fails=False):
        relative = ("platform/nvidia-bluefield/files/bfnet.sh" if component == "bfnet" else
                    "files/image_config/platform/rc.local")
        stock = subprocess.check_output(["git", "show", f"{BASE}:{relative}"], cwd=REPO, text=True)
        debug = (REPO / relative).read_text()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            run = root / "run"
            if writable:
                run.mkdir()
            net = root / "net"
            net.mkdir()
            for name, value in {"address": "7e:cc:d1:9e:e7:21", "flags": "0x1002",
                                "addr_assign_type": "1", "ifindex": "5"}.items():
                (net / name).write_text(value + "\n")
            console_master, console_slave = pty.openpty()
            self.addCleanup(os.close, console_master)
            self.addCleanup(os.close, console_slave)
            console_path = os.ttyname(console_slave)
            stubs = {
                "logger": '''printf "%s\\n" "$*" >> "$SYSLOG"
exit "$LOGGER_RC"
''',
                "cat": '''case "$1" in
  *hardware/address) if [ "$READ_RC" != 0 ]; then printf 'source missing\\n' >&2; exit "$READ_RC"; fi
      printf '2c:5e:ab:28:dc:eb\\n'; exit 0;;
esac
exec /bin/cat "$@"
''',
                "ip": '''printf 'ip %s\\n' "$*" >> "$CALLS"
if [ "$1 $2" = 'link show' ]; then exit "$IFACE_RC"; fi
if [ "$SET_RC" = 0 ]; then printf '2c:5e:ab:28:dc:eb\\n' > "$NET/address"; fi
printf '%s' "$IP_ERROR" >&2
exit "$SET_RC"
''',
                "dhclient": '''printf 'dhclient %s\\n' "$*" >> "$CALLS"
if [ "$1" = -r ]; then exit "$RELEASE_RC"; fi
exit "$REQUEST_RC"
''',
                "sleep": '''printf 'sleep %s\\n' "$*" >> "$CALLS"\n''',
            }
            for name, source in stubs.items():
                path = bin_dir / name
                path.write_text("#!/bin/sh\n" + source)
                path.chmod(0o755)
            def relocate(code):
                return (code.replace("/usr/local/lib/dpu-midplane-trace.sh", str(root / "trace.sh"))
                        .replace("/sys/devices/platform/MLNXBF17:00/net/*/address", str(root / "hardware/address"))
                        .replace("/sys/class/net/eth0-midplane", str(net))
                        .replace("/run/dpu-midplane", str(run / "dpu-midplane"))
                        .replace("/var/log/dpu-midplane.log", str(run / "dpu-midplane.log"))
                        .replace("/dev/ttyAMA0", console_path)
                        .replace("/usr/sbin/dhclient", str(bin_dir / "dhclient")))
            if helper:
                (root / "trace.sh").write_text(relocate(TRACE.read_text()))
            results = []
            for label, code in (("stock", stock), ("debug", debug)):
                (net / "address").write_text("7e:cc:d1:9e:e7:21\n")
                if component != "bfnet":
                    code = re.search(r"request_dpu_midplane_ip\(\)\n\{.*?\n\}", code, re.S).group()
                    code += "\nrequest_dpu_midplane_ip\n"
                script = root / f"{label}.sh"
                script.write_text(relocate(code))
                calls = root / f"{label}.calls"
                calls.touch()
                env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", CALLS=str(calls), NET=str(net),
                           SYSLOG=str(root / "syslog"), LOGGER_RC="1" if logger_fails else "0",
                           READ_RC="0", SET_RC="0", IP_ERROR="", IFACE_RC="0", RELEASE_RC="0", REQUEST_RC="0")
                env.update(case)
                args = ["bash" if component == "bfnet" else "dash", str(script)]
                if component == "bfnet":
                    args.append("configure-midplane-iface")
                result = subprocess.run(args, env=env, capture_output=True, timeout=5)
                results.append((result.returncode, calls.read_text(), result.stdout, result.stderr))
            self.assertEqual(results[0], results[1])
            self.assertIn("ip ", results[1][1])  # Stub was actually called; no real network mutation.
            if writable and helper:
                trace = (run / "dpu-midplane.log").read_text()
                self.assertIn("boot=", trace)
                event = "bfnet-result" if component == "bfnet" else "rc-local-enter"
                self.assertIn(event, trace)
                if case.get("IP_ERROR") and component == "bfnet":
                    self.assertIn(case["IP_ERROR"].strip(), trace)
            if helper:
                os.set_blocking(console_master, False)
                console = os.read(console_master, 65536).decode()
                self.assertIn("DPU_MIDPLANE", console)
                self.assertIn("boot=", console)
                self.assertIn("DPU_MIDPLANE", (root / "syslog").read_text())

    def test_mac_success_and_failures(self):
        for case in ({}, {"SET_RC": "2", "IP_ERROR": "RTNETLINK answers: Device or resource busy\n"},
                     {"SET_RC": "17", "IP_ERROR": "error without newline"},
                     {"READ_RC": "1", "SET_RC": "2", "IP_ERROR": "missing address\n"}):
            with self.subTest(case=case):
                self.run_pair("bfnet", case)

    def test_diagnostic_io_failure_does_not_skip_mac_command(self):
        for rc in ("0", "2"):
            self.run_pair("bfnet", {"SET_RC": rc, "IP_ERROR": "original stderr"}, writable=False)

    def test_syslog_failure_preserves_behavior_and_console(self):
        self.run_pair("bfnet", {"SET_RC": "2", "IP_ERROR": "busy"}, logger_fails=True)

    def test_helper_absent_preserves_behavior(self):
        for component in ("bfnet", "rc-local"):
            self.run_pair(component, {}, helper=False)

    def test_dhcp_paths(self):
        for case in ({"IFACE_RC": "1"}, {}, {"RELEASE_RC": "2", "REQUEST_RC": "7"},
                     {"REQUEST_RC": "124"}):
            with self.subTest(case=case):
                self.run_pair("rc-local", case)


if __name__ == "__main__":
    unittest.main()
