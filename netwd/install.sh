#!/bin/sh
# запускати на роутері (по SSH) з теки з файлами; для OpenWrt-порту AX1800
set -e
mkdir -p /data/netwd
cp netwd-aarch64 netwd-armv7 start.sh diag.sh /data/netwd/
chmod +x /data/netwd/*
# щоб sysupgrade зі збереженням налаштувань не стер вотчдог
grep -qx '/data/netwd/' /etc/sysupgrade.conf 2>/dev/null || echo '/data/netwd/' >> /etc/sysupgrade.conf
grep -q netwd/start.sh /etc/crontabs/root 2>/dev/null || \
    echo '* * * * * /data/netwd/start.sh' >> /etc/crontabs/root
/etc/init.d/cron enable
/etc/init.d/cron restart
echo "Готово. Перевірка за хвилину: logread | grep netwd"
