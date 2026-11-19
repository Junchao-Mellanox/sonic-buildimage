# RC status

- **RC branch:** `master_RC`
- **Upstream base:** `f0d8507b4ffa6c5a6bd11529ac5d728714b69af3`
- **Summary:** 10 operations — 9 applied, 1 reverted

| # | Kind | Module | Status | Source | Resolved SHA | Detail |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | REVERT | sonic-buildimage | REVERTED | https://github.com/sonic-net/sonic-buildimage/pull/28596 | `27545d4d93ebbf9d094502e1894ebcae771a0887` |  |
| 2 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1144 | `3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2` | applied from open PR head 3aed1a2a22739bccae9f17cb8cd3b8e5e340bea2 (moving target) |
| 3 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/976 | `f2872c09855c90010633797d5c27d3fa81066716` |  |
| 4 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1169 | `7146ca47c66caae70d43414985fbef2d099f9ddb` | applied from open PR head 7146ca47c66caae70d43414985fbef2d099f9ddb (moving target) |
| 5 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/commit/ed3648c8c3affddb127daad062a123b71eadc648 | `ed3648c8c3affddb127daad062a123b71eadc648` |  |
| 6 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1239 | `e4d53424b9bd8467baf9f355915f555f60644a1c` | applied from open PR head e4d53424b9bd8467baf9f355915f555f60644a1c (moving target) |
| 7 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29205 | `ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7` | applied from open PR head ce0f5b2982e47cc8e7dd4cb1e69848579dcc0ef7 (moving target) |
| 8 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29983 | `698f3b1fb742d0bbc107a4659a69fc5f81d48bce` | applied from open PR head 698f3b1fb742d0bbc107a4659a69fc5f81d48bce (moving target) |
| 9 | APPLY | sonic-buildimage | APPLIED | https://github.com/sonic-net/sonic-buildimage/pull/29950 | `59aa9b85032a09cd3482e744e3a427ada72d1e40` | applied from open PR head 59aa9b85032a09cd3482e744e3a427ada72d1e40 (moving target) |
| 10 | APPLY | sonic-buildimage | APPLIED | https://github.com/nvidia-sonic/sonic-buildimage/pull/1262 | `3385153164ec207bc30930d27d6c3bcc4b421817` | applied from open PR head 3385153164ec207bc30930d27d6c3bcc4b421817 (moving target) |

## Submodules

Every in-scope submodule this RC still declares — the repository this RC's `.gitmodules` names for it, and the commit the published tree pins. In-scope means selected from the upstream base's `.gitmodules` and backed by a repository in the RC org, so a submodule a replayed operation ADDED is not listed here.

| Module | Path | Repository | Pinned |
| --- | --- | --- | --- |
| sonic-dhcpmon | `src/dhcpmon` | https://github.com/nvidia-sonic/sonic-dhcpmon.git | `f9a2d96ecdd8fbc0644f65b188b6acf900ec2683` |
| sonic-linkmgrd | `src/linkmgrd` | https://github.com/nvidia-sonic/sonic-linkmgrd.git | `eb7fd014d3ed799e44f1976099c90b57ed6424e0` |
| sonic-dash-api | `src/sonic-dash-api` | https://github.com/nvidia-sonic/sonic-dash-api.git | `2ce7ce648ee77a76fcf567191eb4b9ed6cfeed38` |
| sonic-dbsyncd | `src/sonic-dbsyncd` | https://github.com/nvidia-sonic/sonic-dbsyncd.git | `d030540bca61cb32eda24699f6f83ece867860f8` |
| sonic-gnmi | `src/sonic-gnmi` | https://github.com/nvidia-sonic/sonic-gnmi.git | `74145dc838c217d82dfecbf9daa2f53d1f70f645` |
| sonic-host-services | `src/sonic-host-services` | https://github.com/nvidia-sonic/sonic-host-services.git | `9f8a0566acb87c271ac1ee85d9a4dcb6f31b1437` |
| sonic-linux-kernel | `src/sonic-linux-kernel` | https://github.com/nvidia-sonic/sonic-linux-kernel.git | `537a9bbe6a127b8266e304b5e9e43d378e33670b` |
| sonic-platform-common | `src/sonic-platform-common` | https://github.com/nvidia-sonic/sonic-platform-common.git | `2f4aeafe1e42b0e6a6d1307c2132ab677739c910` |
| sonic-platform-daemons | `src/sonic-platform-daemons` | https://github.com/nvidia-sonic/sonic-platform-daemons.git | `32927500100ed9665eb33c9b552fd4127f492cfb` |
| sonic-py-swsssdk | `src/sonic-py-swsssdk` | https://github.com/nvidia-sonic/sonic-py-swsssdk.git | `5878f93779df1bfdfe58ea00c8d34fe8261d362e` |
| sonic-redfish | `src/sonic-redfish` | https://github.com/nvidia-sonic/sonic-redfish.git | `a77f18629c7ee2b87d6c0c9797b5b2b1e5e704bd` |
| sonic-restapi | `src/sonic-restapi` | https://github.com/nvidia-sonic/sonic-restapi.git | `a45b9bcfe8487ce8104710a2d3afb3306035de10` |
| sonic-sairedis | `src/sonic-sairedis` | https://github.com/nvidia-sonic/sonic-sairedis.git | `a706e04cfb6b3de7e756e9462216b2962bdf7bad` |
| sonic-snmpagent | `src/sonic-snmpagent` | https://github.com/nvidia-sonic/sonic-snmpagent.git | `e09fd3805de3bd67f39a3797a5a1a79f8323dbb3` |
| sonic-swss | `src/sonic-swss` | https://github.com/nvidia-sonic/sonic-swss.git | `ca7b1cfcc17e23a8396baf0021c24861e612d447` |
| sonic-swss-common | `src/sonic-swss-common` | https://github.com/nvidia-sonic/sonic-swss-common.git | `60a1716be38d648c634ebffab547bbd5a67c8ef8` |
| sonic-utilities | `src/sonic-utilities` | https://github.com/nvidia-sonic/sonic-utilities.git | `a3619448ded40935c120f251b6dfd7be97cf6145` |
| sonic-ztp | `src/sonic-ztp` | https://github.com/nvidia-sonic/sonic-ztp.git | `036c8eaad345102e92d085bf36f30e4585934135` |

_Generated by sonic-rc and force-updated on every RC publish — do not edit by hand._
