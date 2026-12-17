# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `69acc31659c26874d8c4eee203cbd7410636a16c`
- **Tool version:** `sonic-rc-manager 2.4.0`
- **Summary:** 18 operations — 16 applied, 2 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | REVERT | sonic-utilities | REVERTED | https://github.com/sonic-net/sonic-utilities/pull/4985 | `53aed58ce60e3ee3ba1abf5e7bdaf07dd07f4a8e` | method: revert |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/006d12dc28574124006fcadb6c31203dcfe049e3 | `006d12dc28574124006fcadb6c31203dcfe049e3` | method: cherry-pick |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `fd260ca35e89224f4fb72d5bf3b9a8f18a28b9f0` | method: cherry-pick |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/a70089cb4755060a52b3bbd3ff3f650933f795e9 | `a70089cb4755060a52b3bbd3ff3f650933f795e9` | method: cherry-pick |
| 8 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5041 | `c2b1b56fbae4a5abcd215153bf2845f842770415` | method: cherry-pick |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `6024a5ae53422c7848964d5ed1a2a9698b908fdc` | method: cherry-pick |
| 10 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30895 | `a8df682887c65cd27965d17fc294f61ef3ad425f` | applied from open PR head a8df682887c65cd27965d17fc294f61ef3ad425f (moving target); method: git apply --3way |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30939 | `a6e63eae42f3ec8936edeeedb3c107f963d552df` | method: cherry-pick |
| 12 | APPLY | sonic-utilities | APPLIED | https://github.com/nvidia-sonic/sonic-utilities/pull/210 | `5170c7356be74090fce9de42ad54c86e9f81732e` | applied from open PR head 5170c7356be74090fce9de42ad54c86e9f81732e (moving target); method: git apply --3way |
| 13 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1186 | `fe6b4016a08759a56744ae0eb2d95cbc751b0e30` | applied from open PR head fe6b4016a08759a56744ae0eb2d95cbc751b0e30 (moving target); method: git apply --3way |
| 14 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1430 | `61832818173a55cdc3c763e3e7ee6582d063c9ec` | applied from open PR head 61832818173a55cdc3c763e3e7ee6582d063c9ec (moving target); method: git apply --3way |
| 15 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1431 | `981e6a5d068002b031e61b2803805a03344e0e38` | applied from open PR head 981e6a5d068002b031e61b2803805a03344e0e38 (moving target); method: git apply --3way |
| 16 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1328/changes/6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 | `6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6` | applied from open PR head 6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 (moving target); method: git apply --3way |
| 17 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30859 | `7d9e0caac5be00833b484fa69e41d1873a83f89a` | applied from open PR head 7d9e0caac5be00833b484fa69e41d1873a83f89a (moving target); method: git apply --3way |
| 18 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1498 | `bdf8bbd526bf04d87b56988a6722aeb5f749d40f` | applied from open PR head bdf8bbd526bf04d87b56988a6722aeb5f749d40f (moving target); method: git apply --3way |

## Changes since `master_RC.34`

- **Upstream base:** unchanged (`69acc31659c26874d8c4eee203cbd7410636a16c`)
- **Operations:** 3 added, 1 removed, 0 changed status, 3 changed resolved SHA
- **History:** `rc_history/` holds 34 files, for `master_RC.1` to `master_RC.34`.

### Added (3)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| REVERT | sonic-utilities | REVERTED | https://github.com/sonic-net/sonic-utilities/pull/4985 | `53aed58ce60e3ee3ba1abf5e7bdaf07dd07f4a8e` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30859 | `7d9e0caac5be00833b484fa69e41d1873a83f89a` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1498 | `bdf8bbd526bf04d87b56988a6722aeb5f749d40f` |

### Removed (1)

Values as published in `master_RC.34`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | SKIPPED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` |

### Resolved SHA changed (3)

| Kind | Module | Source | Was | Now | Why |
| --- | --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `e200a7b504e0e8a0336cb1a0e80afcb926dbf849` | `fd260ca35e89224f4fb72d5bf3b9a8f18a28b9f0` | PR merged since |
| APPLY | sonic-buildimage | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `3b9230cfd5be825840857e2bdb00abce1d73ad58` | `6024a5ae53422c7848964d5ed1a2a9698b908fdc` | PR merged since |
| APPLY | sonic-buildimage | https://github.com/nvidia-sonic/sonic-buildimage/pull/1430 | `34aff078e776399836219dce8f36fcf23fe6352b` | `61832818173a55cdc3c763e3e7ee6582d063c9ec` | open PR head moved |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `3e7160d9b89ad7c701a0827af80367ab1b206ccf` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `926040f8a26c1affca07831a1b613be7291372bb` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `6da9e215021cd88b3bd6c05c63bd63ebe5e8eb88` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `f611d2cbd20930c0d8c8c666706d39eda524e558` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `e8069d29a720b7675dc569a7470f89135a96d07c` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `ca71e2c3f5159e4276c5731c1a4d269d6f31b72b` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `71e8d866494d1eae5d5310963301356c7bccc185` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `49e2a1b497edc8e5678bbd0e46976384d10aed5b` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `d7f62067ec100dd6cda4ecd43b360e45c82b0265` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `a34427dc349a49cf0c79cf6ab71403f7056165f9` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a5009b06b3c99a45e3e924283d58544b3fdbcd7b` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `40afc7bfee5dd7ea5d4f0b5f71ce0799a92e6741` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `e2e369d3e5420af0c259508f6817a385124cc623` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `bd3bd1be0642de59bf74a3e68905707e393c6292` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `e06d5157d0a6a7228c8ba7357bdfd5e03623e586` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `8b896d870fed306b3c7025d70736f6e8ff9d4e23` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `2b2309200b6a3d79ffa7694d834440af368885e2` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
