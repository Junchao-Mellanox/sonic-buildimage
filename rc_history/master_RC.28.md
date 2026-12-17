# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `4a656cfe280c6aefde07e781fd0782b3a9ba3cdc`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 13 operations — 11 applied, 1 reverted, 1 skipped

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/006d12dc28574124006fcadb6c31203dcfe049e3 | `006d12dc28574124006fcadb6c31203dcfe049e3` | method: cherry-pick |
| 4 | APPLY | sonic-buildimage | SKIPPED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` | already present (cherry-pick was a no-op); method: cherry-pick |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30562 | `e200a7b504e0e8a0336cb1a0e80afcb926dbf849` | applied from open PR head e200a7b504e0e8a0336cb1a0e80afcb926dbf849 (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/a70089cb4755060a52b3bbd3ff3f650933f795e9 | `a70089cb4755060a52b3bbd3ff3f650933f795e9` | method: cherry-pick |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1392 | `a418174b4e786e5c6c4fde0cdac1716f522c48af` | applied from open PR head a418174b4e786e5c6c4fde0cdac1716f522c48af (moving target); method: git apply --3way |
| 9 | APPLY | sonic-sairedis | APPLIED | https://github.com/sonic-net/sonic-sairedis/pull/2007 | `25e7f52245f36eb0b2502cc28caee9a28a6c3652` | method: cherry-pick |
| 10 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/5041 | `126465c28e0b88a4b93c83393ee1da76fd9796e8` | applied from open PR head 126465c28e0b88a4b93c83393ee1da76fd9796e8 (moving target); method: git apply --3way |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29997 | `3b9230cfd5be825840857e2bdb00abce1d73ad58` | applied from open PR head 3b9230cfd5be825840857e2bdb00abce1d73ad58 (moving target); method: git apply --3way |
| 12 | APPLY | sonic-swss | APPLIED | https://github.com/sonic-net/sonic-swss/pull/4801 | `fc8fb323c3c1016f6f06c4d7b525ba4e2dd259c2` | method: cherry-pick |
| 13 | APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/4807 | `b5a36f2e98a8de85886565f82da2069f3a4d1b32` | applied from open PR head b5a36f2e98a8de85886565f82da2069f3a4d1b32 (moving target); method: git apply --3way |

## Changes since `master_RC.27`

- **Upstream base:** moved from `3a821ab8a33fb09e81fdd79e9922ea496888d7fe` to `4a656cfe280c6aefde07e781fd0782b3a9ba3cdc`
- **Operations:** 3 added, 5 removed, 1 changed status, 3 changed resolved SHA
- **History:** `rc_history/` holds 27 files, for `master_RC.1` to `master_RC.27`.

### Added (3)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/006d12dc28574124006fcadb6c31203dcfe049e3 | `006d12dc28574124006fcadb6c31203dcfe049e3` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1392 | `a418174b4e786e5c6c4fde0cdac1716f522c48af` |
| APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/4807 | `b5a36f2e98a8de85886565f82da2069f3a4d1b32` |

### Removed (5)

Values as published in `master_RC.27`.

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/976 | `f2872c09855c90010633797d5c27d3fa81066716` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1345 | `8147679ba572d634fa5d877cdcc83c59766a26aa` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1239 | `e4d53424b9bd8467baf9f355915f555f60644a1c` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30443 | `e56565ab8ac79a64f6af088af8bb95462f731eeb` |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/28427 | `4baef0e37cefe07730973abad0a01b22bd8f2f71` |

### Status changed (1)

| Kind | Module | Source | Was | Now | Detail |
| --- | --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | APPLIED | SKIPPED | already present (cherry-pick was a no-op); method: cherry-pick |

### Resolved SHA changed (3)

| Kind | Module | Source | Was | Now | Why |
| --- | --- | --- | --- | --- | --- |
| APPLY | sonic-sairedis | https://github.com/sonic-net/sonic-sairedis/pull/2007 | `a4a4995038679833219dc92ec8ff4d346ee1af53` | `25e7f52245f36eb0b2502cc28caee9a28a6c3652` | PR merged since |
| APPLY | sonic-swss | https://github.com/sonic-net/sonic-swss/pull/5041 | `c80a33c1655e8cf2c1238beda7d9d39de45ae735` | `126465c28e0b88a4b93c83393ee1da76fd9796e8` | open PR head moved |
| APPLY | sonic-swss | https://github.com/sonic-net/sonic-swss/pull/4801 | `8d4dd7277be17f5f084312fb925dcda81f75933f` | `fc8fb323c3c1016f6f06c4d7b525ba4e2dd259c2` | PR merged since |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e9f719348657dda8ce20320e334f20545507a6dc` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `77f3386c2e41718bebecb62845ce41552320f3f3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `6da9e215021cd88b3bd6c05c63bd63ebe5e8eb88` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `a0ed4987d3bb8da80d3b9c266affaab6301ae3b5` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `57762dd603cced68e4614974c3e27b621a540db2` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `a0b9ee6bf36d2a312206f86d67aafc336a5c75de` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `3374ab3a56036062ef05ce731e9133e79a03cab6` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `5c167586692c30d0b15655ea3c6d796f73bad841` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `c8f1efe3153d6f893fe1d326afe937ec54e70671` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `85dc656f5dc8905d6ebfa1b7380496703ac6054b` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `c7c272c77af5191bf1e0f2b80b7a1ec825171324` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `e472b5eb7a7d5c25308deb3f9e041f85dd01f06d` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `63f74df108fbf971185311ff1fd3d7bc24def5a2` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `1b4e7ea99839cfe726622d31eb12cbe694c05eb8` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `77634bd6c1c4327f8f3ac110e9f06d4be7fb9f7b` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `2e1b152b5817dbf426b7d131dd445cb2ff391bc6` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `0ac9b0b6adc3c949c7a2b1fa3b794f6002552544` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
