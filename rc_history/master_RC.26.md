# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `15f9a782400d74ba9e425de049415c10cbceaec7`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 16 operations — 15 applied, 1 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/976 | `f2872c09855c90010633797d5c27d3fa81066716` | method: cherry-pick |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1345 | `8147679ba572d634fa5d877cdcc83c59766a26aa` | applied from open PR head 8147679ba572d634fa5d877cdcc83c59766a26aa (moving target); method: git apply --3way |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` | method: cherry-pick |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1239 | `e4d53424b9bd8467baf9f355915f555f60644a1c` | applied from open PR head e4d53424b9bd8467baf9f355915f555f60644a1c (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `e200a7b504e0e8a0336cb1a0e80afcb926dbf849` | applied from open PR head e200a7b504e0e8a0336cb1a0e80afcb926dbf849 (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/a70089cb4755060a52b3bbd3ff3f650933f795e9 | `a70089cb4755060a52b3bbd3ff3f650933f795e9` | method: cherry-pick |
| 10 | APPLY | sonic-sairedis | APPLIED | https://github.com/sonic-net/sonic-sairedis/pull/2007 | `a4a4995038679833219dc92ec8ff4d346ee1af53` | applied from open PR head a4a4995038679833219dc92ec8ff4d346ee1af53 (moving target); method: git apply --3way |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30443 | `e56565ab8ac79a64f6af088af8bb95462f731eeb` | applied from open PR head e56565ab8ac79a64f6af088af8bb95462f731eeb (moving target); method: git apply --3way |
| 12 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5041 | `c80a33c1655e8cf2c1238beda7d9d39de45ae735` | applied from open PR head c80a33c1655e8cf2c1238beda7d9d39de45ae735 (moving target); method: git apply --3way |
| 13 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5009 | `57255e1941d7847cffa3e2ef16315f845759bc87` | applied from open PR head 57255e1941d7847cffa3e2ef16315f845759bc87 (moving target); method: git apply --3way |
| 14 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `3b9230cfd5be825840857e2bdb00abce1d73ad58` | applied from open PR head 3b9230cfd5be825840857e2bdb00abce1d73ad58 (moving target); method: git apply --3way |
| 15 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/4801 | `8d4dd7277be17f5f084312fb925dcda81f75933f` | applied from open PR head 8d4dd7277be17f5f084312fb925dcda81f75933f (moving target); method: git apply --3way |
| 16 | APPLY | sonic-linux-kernel | APPLIED | https://github.com/sonic-net/sonic-linux-kernel/pull/654 | `779a794eb60405e3680da9ac1cd609fb67c80b77` | applied from open PR head 779a794eb60405e3680da9ac1cd609fb67c80b77 (moving target); method: git apply --3way |

## Changes since `master_RC.25`

- **Upstream base:** moved from `ae8695dfa1ca670024b20f9b31d4c79976d9ef04` to `15f9a782400d74ba9e425de049415c10cbceaec7`
- **Operations:** 1 added, 1 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 25 files, for `master_RC.1` to `master_RC.25`.

### Added (1)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-linux-kernel | APPLIED | https://github.com/sonic-net/sonic-linux-kernel/pull/654 | `779a794eb60405e3680da9ac1cd609fb67c80b77` |

### Removed (1)

Values as published in `master_RC.25`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | SKIPPED | https://github.com/sonic-net/sonic-buildimage/pull/30358 | `ae8695dfa1ca670024b20f9b31d4c79976d9ef04` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e9f719348657dda8ce20320e334f20545507a6dc` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `77f3386c2e41718bebecb62845ce41552320f3f3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `0cfeda31b3e031c3d8e964f5ae11af8a590fc3b8` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `6a564b670ec35019ef0062f4c5bbb690b5d46cf3` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `539295c43e8407db42a024916ee5fbf5db76e188` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `bb1d94ef08ef8a7af65460ff5056f183a3ca6d48` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `97c3c9c8b37323fa41972fed7a71665bec8af6ed` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `312cfc1cb2da5ee9f3b92f04812a97af58fc4202` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `c8f1efe3153d6f893fe1d326afe937ec54e70671` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `85dc656f5dc8905d6ebfa1b7380496703ac6054b` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a45b9bcfe8487ce8104710a2d3afb3306035de10` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `c80381c191dc1075028f5b073ed879e42cd11cf0` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `63f74df108fbf971185311ff1fd3d7bc24def5a2` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `b309429ed6b75eeab3404805dc8b63e4f931aab7` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `1c90cc404aa1e75320771fc4984486bf3acfe5f5` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `f3dad5b7ec5ba50eb8999ece70540f81ae8f4688` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `036c8eaad345102e92d085bf36f30e4585934135` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
