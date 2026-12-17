# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `3a821ab8a33fb09e81fdd79e9922ea496888d7fe`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 15 operations — 14 applied, 1 reverted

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
| 13 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `3b9230cfd5be825840857e2bdb00abce1d73ad58` | applied from open PR head 3b9230cfd5be825840857e2bdb00abce1d73ad58 (moving target); method: git apply --3way |
| 14 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/4801 | `8d4dd7277be17f5f084312fb925dcda81f75933f` | applied from open PR head 8d4dd7277be17f5f084312fb925dcda81f75933f (moving target); method: git apply --3way |
| 15 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/28427 | `4baef0e37cefe07730973abad0a01b22bd8f2f71` | applied from open PR head 4baef0e37cefe07730973abad0a01b22bd8f2f71 (moving target); method: git apply --3way |

## Changes since `master_RC.26`

- **Upstream base:** moved from `15f9a782400d74ba9e425de049415c10cbceaec7` to `3a821ab8a33fb09e81fdd79e9922ea496888d7fe`
- **Operations:** 1 added, 2 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 26 files, for `master_RC.1` to `master_RC.26`.

### Added (1)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/28427 | `4baef0e37cefe07730973abad0a01b22bd8f2f71` |

### Removed (2)

Values as published in `master_RC.26`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5009 | `57255e1941d7847cffa3e2ef16315f845759bc87` |
| APPLY | sonic-linux-kernel | APPLIED | https://github.com/sonic-net/sonic-linux-kernel/pull/654 | `779a794eb60405e3680da9ac1cd609fb67c80b77` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e9f719348657dda8ce20320e334f20545507a6dc` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `77f3386c2e41718bebecb62845ce41552320f3f3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `0cfeda31b3e031c3d8e964f5ae11af8a590fc3b8` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `8cd8a95e8ff50554644067b2d996e0fa12a2d588` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `3050f256feb3dbde61a07a5b1b46ae87040ac106` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `a0b9ee6bf36d2a312206f86d67aafc336a5c75de` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `aa252980ed11741ceb7ec40568ac2357304acfe6` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `1f3f19e882fdfb27ad7a1a510bcdf63e5b43cddb` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `c8f1efe3153d6f893fe1d326afe937ec54e70671` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `85dc656f5dc8905d6ebfa1b7380496703ac6054b` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a45b9bcfe8487ce8104710a2d3afb3306035de10` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `04a0eaf34f4679940d3d895e366ea24003b0fb34` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `63f74df108fbf971185311ff1fd3d7bc24def5a2` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `4e9069fe27d8717e92368b1fe549cfa250c0f759` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `77634bd6c1c4327f8f3ac110e9f06d4be7fb9f7b` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `4e3a7981885584ede0116122a252839b87295f7a` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `036c8eaad345102e92d085bf36f30e4585934135` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
