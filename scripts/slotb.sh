#!/bin/sh
# Запис OpenWrt у слот B (rootfs_1, mtd13) з працюючого OpenWrt у слоті A + копія налаштувань.
# Write OpenWrt into slot B (mtd13) from OpenWrt running in slot A, and copy the settings there.
# Usage: copy the factory .ubi to /tmp/factory.ubi on the router, then: ssh root@192.168.31.1 "sh -s" < slotb.sh
# H below is the SHA-256 of the v25.12.6-1 factory image; change it for another release.
# Прапорці завантаження НЕ змінюються: роутер і далі стартує зі слота A.
H=cda7f639c70ac10fba3cdf433b4df5bf4c7a2dade2071c6fb36b31f14744cfa7
stop() { echo "[СТОП] $*"; exit 1; }
ok=; for a in $(cat /proc/cmdline); do [ "$a" = "ubi.mtd=rootfs" ] && ok=1; done
[ -n "$ok" ] || stop "OpenWrt працює не зі слота A (mtd12)"
grep -q '^mtd13: .*"rootfs_1"' /proc/mtd || stop "mtd13 не rootfs_1"
if grep -qx 13 /sys/class/ubi/ubi*/mtd_num 2>/dev/null; then stop "mtd13 зараз використовується"; fi
for t in ubiformat ubiattach ubidetach ubinfo sha256sum; do command -v $t >/dev/null || stop "немає $t"; done
[ "$(sha256sum /tmp/factory.ubi | cut -d' ' -f1)" = "$H" ] || stop "sha256 образу не збігається"
echo "[ok] перевірки пройдено"
sysupgrade -b /tmp/cfg.tar.gz || stop "не вдалося зберегти налаштування"
echo "[*] Пишу OpenWrt у /dev/mtd13 ..."
ubiformat /dev/mtd13 -f /tmp/factory.ubi -y || stop "ubiformat не вдався"
echo "[*] Копіюю налаштування в слот B ..."
ubiattach -m 13 -d 9 && ubinfo -d 9 -a | grep -i 'name:'
mkdir -p /tmp/b
if mount -t ubifs ubi9:rootfs_data /tmp/b; then
  cp /tmp/cfg.tar.gz /tmp/b/sysupgrade.tgz && sync && echo "[ok] налаштування скопійовано"
  umount /tmp/b
else
  echo "[!] налаштування не скопійовано: слот B матиме заводські (без пароля, Wi-Fi вимкнений)"
fi
ubidetach -d 9
fw_printenv | grep '^flag_'
rm -f /tmp/factory.ubi /tmp/cfg.tar.gz
echo "ГОТОВО. Роутер і далі завантажується зі слота A, перезавантаження не потрібне."
