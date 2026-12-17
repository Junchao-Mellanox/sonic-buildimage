# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `cfd8e8be276523cfdcd07de29820328bc8a5624f`
- **Tool version:** `sonic-rc-manager 2.4.0`
- **Summary:** 13 operations — 11 applied, 2 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | REVERT | sonic-utilities | REVERTED | https://github.com/sonic-net/sonic-utilities/pull/5110 | `5f550e2b48f77fb542cb95195751ed9c0bb6e19e` | method: revert |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `d207fa0de0bf1b77e558408268e9b607c7897e34` | applied from open PR head d207fa0de0bf1b77e558408268e9b607c7897e34 (moving target); method: git apply --3way |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1505 | `b3ff59d56c7f8b0367022d0767a4f0a46e47a364` | applied from open PR head b3ff59d56c7f8b0367022d0767a4f0a46e47a364 (moving target); method: git apply --3way |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1186 | `fe6b4016a08759a56744ae0eb2d95cbc751b0e30` | applied from open PR head fe6b4016a08759a56744ae0eb2d95cbc751b0e30 (moving target); method: git apply --3way |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1328/changes/6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 | `6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6` | applied from open PR head 6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30859 | `7d9e0caac5be00833b484fa69e41d1873a83f89a` | applied from open PR head 7d9e0caac5be00833b484fa69e41d1873a83f89a (moving target); method: git apply --3way |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1500 | `c63875ba5151d70e1d313720fcb07e73c9e4407e` | applied from open PR head c63875ba5151d70e1d313720fcb07e73c9e4407e (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1501 | `3e8a1760da35937a5c0bdf00ad4a9f2e864a81d1` | applied from open PR head 3e8a1760da35937a5c0bdf00ad4a9f2e864a81d1 (moving target); method: git apply --3way |
| 10 | APPLY | sonic-buildimage | APPLIED | https://github.com/keboliu/sonic-buildimage-nvidia/commit/0af33bacb732398f44c1d89d430e83709b0f1bae | `0af33bacb732398f44c1d89d430e83709b0f1bae` | method: cherry-pick |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1510 | `0302cd5512a64333e4dcb7f8bae981938a7fe802` | applied from open PR head 0302cd5512a64333e4dcb7f8bae981938a7fe802 (moving target); method: git apply --3way |
| 12 | APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/5126 | `1e8c8b6f1644ceeaa41388e800a09f198265ee85` | applied from open PR head 1e8c8b6f1644ceeaa41388e800a09f198265ee85 (moving target); method: git apply --3way |
| 13 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1373 | `425865014e6e5da56731531f3afd85551268cfe6` | applied from open PR head 425865014e6e5da56731531f3afd85551268cfe6 (moving target); method: git apply --3way |

## Changes since `rcm-master_RC-37`

- **Upstream base:** moved from `91b67c92bbf3ca2b3a3f5a92ba97645e8f58bb90` to `cfd8e8be276523cfdcd07de29820328bc8a5624f`
- **Operations:** 3 added, 3 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 37 files, for `master_RC.1` to `master_RC.34`, `rcm-master_RC-35` to `rcm-master_RC-37`.

### Added (3)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| REVERT | sonic-utilities | REVERTED | https://github.com/sonic-net/sonic-utilities/pull/5110 | `5f550e2b48f77fb542cb95195751ed9c0bb6e19e` |
| APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/5126 | `1e8c8b6f1644ceeaa41388e800a09f198265ee85` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1373 | `425865014e6e5da56731531f3afd85551268cfe6` |

### Removed (3)

Values as published in `rcm-master_RC-37`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-utilities | APPLIED | https://github.com/nvidia-sonic/sonic-utilities/pull/210 | `5170c7356be74090fce9de42ad54c86e9f81732e` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31485 | `0ccd603fc97b82fb8e7fd25c2fd65673d5e2c4d1` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31175 | `97a720ada623f94d6fd6c0e77e3d32cbd9f8be16` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e416cef6852c1d8ebd09eaf4b84b2d1b33f1e32d` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `33b5b8822d37c35897f086c894c08c267dca332b` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `170104c88fdda1be6888249ac65c677b6064df81` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `8a03f469f49608a052461fbe6ad6d13bf7c4d78e` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `7e763f5baebea0de4679fd280f544c64586cbb7a` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `93293b614d9df4aaacb85b5f7ab677fc612eaf1e` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `966f3fa27cb8298fd6875fe7b538c9ecb392284f` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `aaffa22c9b4d76289a7c7741e0acfaa43dc5a5e7` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `5a480469bc6ab382dd8c3b962247ffc1e9b853cf` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `4bd35613f4ed76ebc0e5ed1c5c125582a84bee9a` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `c637f94f4a8e62ecd6cd6f549217aed131cc13df` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `85e4d99f93354736e002fad46f275598fca0e0de` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `5a8b7c7bb94287b1bddbc8d6c4d69b0297195645` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `31acf2bb693f0d0b5b7dbad976a22e5ebc1f7f23` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `77151cb19d372626a797a84fcaedcc9376791a52` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `7f13f3ffc929e1937859060e4c4c4b82b93c3084` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `cdd5ff46059ebe84b1d923ec29d2e55540b3f7b4` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `f75c00a6cf20a7d3ffd424d9c7c078170d589226` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
