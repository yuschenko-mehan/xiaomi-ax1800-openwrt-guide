#!/bin/sh
# запускає netwd, якщо ще не працює; сам обирає бінарник під процесор
D=/data/netwd
pidof netwd-aarch64 netwd-armv7 >/dev/null && exit 0
for b in netwd-aarch64 netwd-armv7; do
    "$D/$b" -h >/dev/null 2>&1
    [ $? -eq 2 ] && { "$D/$b" </dev/null >/dev/null 2>&1 & exit 0; }
done
logger -t netwd "немає сумісного бінарника"
