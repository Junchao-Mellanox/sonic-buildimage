# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `bd4eb0e23e73c39c89dfe61b88668f1168e9c343`
- **Tool version:** `sonic-rc-manager 2.2.0`
- **Summary:** 11 operations — 10 applied, 1 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` | method: revert |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target); method: git apply --3way |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/976 | `f2872c09855c90010633797d5c27d3fa81066716` | method: cherry-pick |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1169 | `7146ca47c66caae70d43414985fbef2d099f9ddb` | applied from open PR head 7146ca47c66caae70d43414985fbef2d099f9ddb (moving target); method: git apply --3way |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` | method: cherry-pick |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1239 | `e4d53424b9bd8467baf9f355915f555f60644a1c` | applied from open PR head e4d53424b9bd8467baf9f355915f555f60644a1c (moving target); method: git apply --3way |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target); method: git apply --3way |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29983 | `698f3b1fb742d0bbc107a4659a69fc5f81d48bce` | applied from open PR head 698f3b1fb742d0bbc107a4659a69fc5f81d48bce (moving target); method: git apply --3way |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1270 | `cd3f34fa7364b4d0dae2fd28f0c62aa294ad541e` | applied from open PR head cd3f34fa7364b4d0dae2fd28f0c62aa294ad541e (moving target); method: git apply --3way |
| 10 | APPLY | sonic-utilities | APPLIED | https://github.com/sonic-net/sonic-utilities/pull/4864 | `f113917d357d224be51c55860c35bc0b71127696` | method: cherry-pick |
| 11 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30481 | `592107dfd96133d2bf1c7c670b0f997f3126af2c` | applied from open PR head 592107dfd96133d2bf1c7c670b0f997f3126af2c (moving target); method: git apply --3way |

## Changes since `master_RC.20`

- **Upstream base:** unchanged (`bd4eb0e23e73c39c89dfe61b88668f1168e9c343`)
- **Operations:** 1 added, 0 removed, 0 changed status, 0 changed resolved SHA
- **History:** `rc_history/` holds 20 files, for `master_RC.1` to `master_RC.20`.

### Added (1)

| Kind | Module | Status | Source | Resolved SHA |
| --- | --- | --- | --- | --- |
| APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/30481 | `592107dfd96133d2bf1c7c670b0f997f3126af2c` |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `e9f719348657dda8ce20320e334f20545507a6dc` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `efbcb1ad8176d147e43ce85a384e35301278dcf3` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `a96c40a51b0aeaf7a84d204dbe4ae0f585d49da4` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `e30810de11068b99f6d8661de959187492ba9997` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `d3f35e3c72212d5b53a2a12dbf50f4ab327f0ce4` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `973dfa31f3aa4600a6a65af66b46ea5e3b6c1546` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `d5ff4f3262cd04152b8b22f2901055c5b2d1213c` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `dd8f83a4a9cb23d1b034373f3f1b639bff5e0373` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `5878f93779df1bfdfe58ea00c8d34fe8261d362e` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `85dc656f5dc8905d6ebfa1b7380496703ac6054b` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a45b9bcfe8487ce8104710a2d3afb3306035de10` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `dd925f4cf6fac4734926eaf0734d6ff7913e650c` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `ce7d39676fe92992603af76db479586db34a734a` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `b8a9b65494c234ac33b6cf0a2b7f13fb291cee7f` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `edfe02a91a527df7c6fb327e37af672c65d74585` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `adc877566d036fc5d48de0f07cf026471304a053` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `036c8eaad345102e92d085bf36f30e4585934135` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
