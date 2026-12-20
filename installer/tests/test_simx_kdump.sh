#!/bin/sh
set -e

root=$(CDPATH= cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"

. "$root/installer/default_platform.conf"
# Load only the helper to avoid running the boot actions in rc.local.
sed -n '/^persist_simx_crashkernel()$/,/^}/p' \
    "$root/files/image_config/platform/rc.local" > persist.sh
. ./persist.sh

mkdir platforms
echo 'ONIE_PLATFORM_EXTRA_CMDLINE_LINUX="quiet crashkernel=256M"' > platforms/enabled_simx-r0
echo 'ONIE_PLATFORM_EXTRA_CMDLINE_LINUX="quiet"' > platforms/disabled_simx-r0
install_env=onie machine=mellanox onie_platform=x86_64-kvm_x86_64-r0 simx_kdump_rules > rules
diff -u - rules <<'EOF'
        if [ "$onie_platform" = "enabled_simx-r0" ]; then set simx_crashkernel=crashkernel=256M; fi # SimX kdump
EOF

# Persist the booted reservation or remove the placeholder on a non-kdump platform.
SONIC_VERSION=test
other_entry='set simx_crashkernel="" # SimX kdump
linux /other loop=image-other/fs $simx_crashkernel'
for token in crashkernel=256M ''; do
    echo "root=/dev/sda1 $token quiet" > cmdline
    {
        echo "$other_entry"
        echo 'set simx_crashkernel="" # SimX kdump'
        cat rules
        echo 'linux /vmlinuz loop=image-test/fs quiet $simx_crashkernel'
        echo 'linux /old loop=image-old/fs crashkernel=128M'
    } > grub.cfg
    persist_simx_crashkernel grub.cfg cmdline
    diff -u - grub.cfg <<EOF
$other_entry
linux /vmlinuz loop=image-test/fs quiet${token:+ $token}
linux /old loop=image-old/fs crashkernel=128M
EOF
done
