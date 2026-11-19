# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `0b54cb577800af59df288f50cc03753dfbe21b53`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 11 operations — 9 applied, 1 reverted, 1 skipped

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/976 | `f2872c09855c90010633797d5c27d3fa81066716` | method: cherry-pick |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1345 | `8147679ba572d634fa5d877cdcc83c59766a26aa` | applied from open PR head 8147679ba572d634fa5d877cdcc83c59766a26aa (moving target); method: git apply --3way |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` | method: cherry-pick |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1239 | `e4d53424b9bd8467baf9f355915f555f60644a1c` | applied from open PR head e4d53424b9bd8467baf9f355915f555f60644a1c (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29983 | `698f3b1fb742d0bbc107a4659a69fc5f81d48bce` | applied from open PR head 698f3b1fb742d0bbc107a4659a69fc5f81d48bce (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1270 | `cd3f34fa7364b4d0dae2fd28f0c62aa294ad541e` | applied from open PR head cd3f34fa7364b4d0dae2fd28f0c62aa294ad541e (moving target); method: git apply --3way |
| 10 | APPLY | sonic-utilities | SKIPPED | https://github.com/sonic-net/sonic-utilities/pull/4864 | `f113917d357d224be51c55860c35bc0b71127696` | already in target history |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30481 | `592107dfd96133d2bf1c7c670b0f997f3126af2c` | applied from open PR head 592107dfd96133d2bf1c7c670b0f997f3126af2c (moving target); method: git apply --3way |

## Changes since `master_RC.22`

- **Upstream base:** moved from `bec8cf4b5322119f2fae97adb11ca25e349396bd` to `0b54cb577800af59df288f50cc03753dfbe21b53`
- **Operations:** 1 added, 1 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 22 files, for `master_RC.1` to `master_RC.22`.

### Added (1)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1345 | `8147679ba572d634fa5d877cdcc83c59766a26aa` |

### Removed (1)

Values as published in `master_RC.22`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1169 | `7146ca47c66caae70d43414985fbef2d099f9ddb` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e9f719348657dda8ce20320e334f20545507a6dc` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `77f3386c2e41718bebecb62845ce41552320f3f3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `0cfeda31b3e031c3d8e964f5ae11af8a590fc3b8` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `6a564b670ec35019ef0062f4c5bbb690b5d46cf3` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `37783d9a228b7dcce0b96559c089a725b2c5f838` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `c2806bafe95e879aac99e883ede06000fa738407` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `97c3c9c8b37323fa41972fed7a71665bec8af6ed` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `e57911ef08f52799b8ad25a72f93d7a3a9468c1f` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `ea2afb34506500faf9163cd5fc5ed801eaca17fb` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `85dc656f5dc8905d6ebfa1b7380496703ac6054b` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a45b9bcfe8487ce8104710a2d3afb3306035de10` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `b36a0b897306efa68574d47965d781dc56dc1539` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `63f74df108fbf971185311ff1fd3d7bc24def5a2` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `0f5ee4fe6a732cf7308b6e2fcc8c3b28c6414622` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `3c59d366d4c85d7aa5713d7da77b4bdc21240197` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `f3dad5b7ec5ba50eb8999ece70540f81ae8f4688` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `036c8eaad345102e92d085bf36f30e4585934135` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
