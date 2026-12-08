#!/bin/sh
# лише читає стан роутера, нічого не змінює
{
  echo "## модель"; nvram get model; cat /proc/xiaoqiang/model; uname -a; cat /usr/share/xiaoqiang/xiaoqiang_version
  echo "## пам'ять"; free
  echo "## процеси"; ps w
  echo "## диски"; cat /proc/mtd; df -h
  echo "## лог"; logread | tail -n 300
} > /tmp/diag.txt 2>&1
echo "Збережено в /tmp/diag.txt. Перед надсиланням приберіть паролі та логіни."
