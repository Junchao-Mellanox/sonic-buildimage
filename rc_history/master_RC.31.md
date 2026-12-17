# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `42ba81717e6015f69884c3b6425d6bc9a3527f35`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 11 operations — 9 applied, 1 reverted, 1 skipped

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/006d12dc28574124006fcadb6c31203dcfe049e3 | `006d12dc28574124006fcadb6c31203dcfe049e3` | method: cherry-pick |
| 4 | APPLY | sonic-buildimage | SKIPPED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` | already present (cherry-pick was a no-op); method: cherry-pick |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `e200a7b504e0e8a0336cb1a0e80afcb926dbf849` | applied from open PR head e200a7b504e0e8a0336cb1a0e80afcb926dbf849 (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/a70089cb4755060a52b3bbd3ff3f650933f795e9 | `a70089cb4755060a52b3bbd3ff3f650933f795e9` | method: cherry-pick |
| 8 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5041 | `4b7bc3fb11525eaefa606ccb1204b0fa63c4d792` | applied from open PR head 4b7bc3fb11525eaefa606ccb1204b0fa63c4d792 (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `3b9230cfd5be825840857e2bdb00abce1d73ad58` | applied from open PR head 3b9230cfd5be825840857e2bdb00abce1d73ad58 (moving target); method: git apply --3way |
| 10 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30895 | `2fa2da16a5e8d4c3e35229722dd7f18e49269e57` | applied from open PR head 2fa2da16a5e8d4c3e35229722dd7f18e49269e57 (moving target); method: git apply --3way |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30939 | `efae2f3c4d5c7ebb3cafb64741f970c5ac7e135f` | applied from open PR head efae2f3c4d5c7ebb3cafb64741f970c5ac7e135f (moving target); method: git apply --3way |

## Changes since `master_RC.30`

- **Upstream base:** moved from `a636032e8c490cc167d18c68ae974f3740905600` to `42ba81717e6015f69884c3b6425d6bc9a3527f35`
- **Operations:** 1 added, 3 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 30 files, for `master_RC.1` to `master_RC.30`.

### Added (1)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30939 | `efae2f3c4d5c7ebb3cafb64741f970c5ac7e135f` |

### Removed (3)

Values as published in `master_RC.30`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-sairedis | APPLIED | https://github.com/sonic-net/sonic-sairedis/pull/2007 | `25e7f52245f36eb0b2502cc28caee9a28a6c3652` |
| APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/4801 | `fc8fb323c3c1016f6f06c4d7b525ba4e2dd259c2` |
| APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/4807 | `05c2a17edc62bd961d444bf327f44bfac5012c6b` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `3e7160d9b89ad7c701a0827af80367ab1b206ccf` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `77f3386c2e41718bebecb62845ce41552320f3f3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `6da9e215021cd88b3bd6c05c63bd63ebe5e8eb88` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `665823e39f469f30a842e760c87e996de99633a3` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `9e1474c37480a8a2a1174e44828ffaac3ca3695a` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `ca71e2c3f5159e4276c5731c1a4d269d6f31b72b` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `c13a6bff5d1a5bb295f771d7f89b591ab03f598c` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `fd21a2bbd3efd68ae43e0345d7de84fa9e0e461e` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `d7f62067ec100dd6cda4ecd43b360e45c82b0265` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `a34427dc349a49cf0c79cf6ab71403f7056165f9` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a5009b06b3c99a45e3e924283d58544b3fdbcd7b` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `9488623cddb23f3fb8e054bc0178f5ebca2fd817` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `e2e369d3e5420af0c259508f6817a385124cc623` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `2abb7d7b931a123218717ecee7d823aa403cbab4` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `562fc37b6ea9d695c892ccbf8d08581af32297a6` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `875672c83fca068499510b38a5204f110b650b6d` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `2b2309200b6a3d79ffa7694d834440af368885e2` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
