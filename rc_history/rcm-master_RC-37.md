# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `91b67c92bbf3ca2b3a3f5a92ba97645e8f58bb90`
- **Tool version:** `sonic-rc-manager 2.4.0`
- **Summary:** 13 operations — 12 applied, 1 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `d207fa0de0bf1b77e558408268e9b607c7897e34` | applied from open PR head d207fa0de0bf1b77e558408268e9b607c7897e34 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1505 | `b3ff59d56c7f8b0367022d0767a4f0a46e47a364` | applied from open PR head b3ff59d56c7f8b0367022d0767a4f0a46e47a364 (moving target); method: git apply --3way |
| 4 | APPLY | sonic-utilities | APPLIED | https://github.com/nvidia-sonic/sonic-utilities/pull/210 | `5170c7356be74090fce9de42ad54c86e9f81732e` | applied from open PR head 5170c7356be74090fce9de42ad54c86e9f81732e (moving target); method: git apply --3way |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1186 | `fe6b4016a08759a56744ae0eb2d95cbc751b0e30` | applied from open PR head fe6b4016a08759a56744ae0eb2d95cbc751b0e30 (moving target); method: git apply --3way |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1328/changes/6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 | `6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6` | applied from open PR head 6215f0b8fe695c1f2d52ef9f6cd54ac12dcf2cf6 (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30859 | `7d9e0caac5be00833b484fa69e41d1873a83f89a` | applied from open PR head 7d9e0caac5be00833b484fa69e41d1873a83f89a (moving target); method: git apply --3way |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1500 | `c63875ba5151d70e1d313720fcb07e73c9e4407e` | applied from open PR head c63875ba5151d70e1d313720fcb07e73c9e4407e (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1501 | `3e8a1760da35937a5c0bdf00ad4a9f2e864a81d1` | applied from open PR head 3e8a1760da35937a5c0bdf00ad4a9f2e864a81d1 (moving target); method: git apply --3way |
| 10 | APPLY | sonic-buildimage | APPLIED | https://github.com/keboliu/sonic-buildimage-nvidia/commit/0af33bacb732398f44c1d89d430e83709b0f1bae | `0af33bacb732398f44c1d89d430e83709b0f1bae` | method: cherry-pick |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31485 | `0ccd603fc97b82fb8e7fd25c2fd65673d5e2c4d1` | applied from open PR head 0ccd603fc97b82fb8e7fd25c2fd65673d5e2c4d1 (moving target); method: git apply --3way |
| 12 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31175 | `97a720ada623f94d6fd6c0e77e3d32cbd9f8be16` | applied from open PR head 97a720ada623f94d6fd6c0e77e3d32cbd9f8be16 (moving target); method: git apply --3way |
| 13 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1510 | `0302cd5512a64333e4dcb7f8bae981938a7fe802` | applied from open PR head 0302cd5512a64333e4dcb7f8bae981938a7fe802 (moving target); method: git apply --3way |

## Changes since `rcm-master_RC-36`

- **Upstream base:** moved from `69acc31659c26874d8c4eee203cbd7410636a16c` to `91b67c92bbf3ca2b3a3f5a92ba97645e8f58bb90`
- **Operations:** 6 added, 12 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 36 files, for `master_RC.1` to `master_RC.34`, `rcm-master_RC-35`, `rcm-master_RC-36`.

### Added (6)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1505 | `b3ff59d56c7f8b0367022d0767a4f0a46e47a364` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1500 | `c63875ba5151d70e1d313720fcb07e73c9e4407e` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1501 | `3e8a1760da35937a5c0bdf00ad4a9f2e864a81d1` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/keboliu/sonic-buildimage-nvidia/commit/0af33bacb732398f44c1d89d430e83709b0f1bae | `0af33bacb732398f44c1d89d430e83709b0f1bae` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31485 | `0ccd603fc97b82fb8e7fd25c2fd65673d5e2c4d1` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/31175 | `97a720ada623f94d6fd6c0e77e3d32cbd9f8be16` |

### Removed (12)

Values as published in `rcm-master_RC-36`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| REVERT | sonic-utilities | REVERTED | https://github.com/sonic-net/sonic-utilities/pull/4985 | `53aed58ce60e3ee3ba1abf5e7bdaf07dd07f4a8e` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/006d12dc28574124006fcadb6c31203dcfe049e3 | `006d12dc28574124006fcadb6c31203dcfe049e3` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `fd260ca35e89224f4fb72d5bf3b9a8f18a28b9f0` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/a70089cb4755060a52b3bbd3ff3f650933f795e9 | `a70089cb4755060a52b3bbd3ff3f650933f795e9` |
| APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5041 | `c2b1b56fbae4a5abcd215153bf2845f842770415` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `6024a5ae53422c7848964d5ed1a2a9698b908fdc` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30895 | `785fc3b33f36926cdf3be1c3709df9f49684ae53` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30939 | `a6e63eae42f3ec8936edeeedb3c107f963d552df` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1430 | `61832818173a55cdc3c763e3e7ee6582d063c9ec` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1431 | `981e6a5d068002b031e61b2803805a03344e0e38` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/bdf8bbd526bf04d87b56988a6722aeb5f749d40f | `bdf8bbd526bf04d87b56988a6722aeb5f749d40f` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `65c93eb222c98c01c9cd247208b0fe9f23fb4ff9` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `c6046a8bc3984b589f7fbf3cc48a4fc9cee2b596` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `e94870e89f9e45b7379d3dab8ac3b62e8b146fd5` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `8a03f469f49608a052461fbe6ad6d13bf7c4d78e` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `b04518f179e831038c4a4483e438db7f13b7f3bc` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `93293b614d9df4aaacb85b5f7ab677fc612eaf1e` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `966f3fa27cb8298fd6875fe7b538c9ecb392284f` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `abf04bcd0935807eba2153fd75387a6fa8826e34` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `3a3c5e7824344a6f2215a4b907aa31a780f2aa84` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `29f1fbdff9cce00c5ebab4e22b45a179c9705a2b` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `107a31ae63ab9aa2a2b7275d8e9f6a74cc74c6c3` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `617a03c53f2113ec89e2e44f18f1feb5aaa43d68` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `5a8b7c7bb94287b1bddbc8d6c4d69b0297195645` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `664df0876ad7354d7b75daf2052dd196efdb1865` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `772190b2d0cb624e7eddfc49cc63bbcbafda7074` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `412936f9e2e29520e2a37f17603211f4ec453bc4` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `321e024848f4091c1ecb67381d85918c7d6d3916` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `c1964a004a4ba1da0524c143fc2bf1a32ffd608f` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
