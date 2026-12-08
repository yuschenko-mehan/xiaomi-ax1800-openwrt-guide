#!/usr/bin/env python3
"""
flash_openwrt.py (v3) — бекап + встановлення OpenWrt у НЕАКТИВНИЙ слот
Xiaomi AX1800 (RM1800) зі стокової прошивки, з наявним root по SSH.

Слот визначається автоматично:
  сток у слоті A (rootfs, mtd12)   -> OpenWrt пишеться в rootfs_1 (mtd13), прапорці = 1
  сток у слоті B (rootfs_1, mtd13) -> OpenWrt пишеться в rootfs (mtd12), прапорці = 0
Робоча стокова прошивка ніколи не переписується. 0:ART і bdata лише читаються.

Без --yes: лише перевірки й бекап, у флеш нічого не пишеться.
З --yes: перед записом скрипт попросить вручну ввести ім'я цільового mtd.

Залежність: pip install paramiko
"""
import argparse, getpass, hashlib, os, sys

try:
    import paramiko
except ImportError:
    sys.exit("Встановіть залежність: pip install paramiko")

REMOTE_IMG = "/tmp/openwrt_factory.ubi"
BACKUP_PARTS = ["0:ART", "bdata", "crash", "0:APPSBLENV"]
PROTECTED = {"0:ART", "bdata", "0:SBL1", "0:MIBIB", "0:QSEE", "0:DEVCFG", "0:RPM",
             "0:CDT", "0:APPSBLENV", "0:APPSBL", "crash", "crash_syslog",
             "overlay", "cfg_bak"}
# Дозволені слоти: ім'я -> (очікуваний mtd, індекс для прапорців)
SLOTS = {"rootfs": ("mtd12", "0"), "rootfs_1": ("mtd13", "1")}


def die(msg):
    sys.exit(f"\n[СТОП] {msg}")


def sha256_bytes_of_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def connect(host, user, password, timeout=15):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username=user, password=password, timeout=timeout,
              look_for_keys=False, allow_agent=False)
    return c


def run(ssh, cmd, check=True, quiet=False):
    if not quiet:
        print(f"  $ {cmd}")
    _, out, err = ssh.exec_command(cmd)
    o = out.read().decode(errors="replace")
    e = err.read().decode(errors="replace")
    rc = out.channel.recv_exit_status()
    if o.strip() and not quiet:
        print("   ", o.strip().replace("\n", "\n    "))
    if e.strip():
        print("   !", e.strip().replace("\n", "\n    !"))
    if check and rc != 0:
        die(f"команда завершилась з кодом {rc}: {cmd}")
    return o, rc


def fetch_to_file(ssh, cmd, local_path):
    """Потоково читає stdout віддаленої команди у локальний файл, повертає (байти, sha256)."""
    _, out, err = ssh.exec_command(cmd)
    h = hashlib.sha256()
    n = 0
    with open(local_path, "wb") as f:
        while True:
            chunk = out.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            n += len(chunk)
    rc = out.channel.recv_exit_status()
    if rc != 0:
        die(f"не вдалося прочитати ({cmd}): {err.read().decode(errors='replace')}")
    return n, h.hexdigest()


def remote_sha256(ssh, path):
    """sha256 файлу на роутері без sha256sum: читаємо його назад і рахуємо локально."""
    _, out, _ = ssh.exec_command(f"cat {path}")
    h = hashlib.sha256()
    for chunk in iter(lambda: out.read(1 << 16), b""):
        h.update(chunk)
    if out.channel.recv_exit_status() != 0:
        die(f"не вдалося прочитати {path} з роутера")
    return h.hexdigest()


def upload(ssh, local_path, remote_path):
    """Передача через 'cat >' (як в install.md), scp/sftp не потрібні."""
    stdin, out, err = ssh.exec_command(f"cat > {remote_path}")
    with open(local_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            stdin.write(chunk)
    stdin.channel.shutdown_write()
    if out.channel.recv_exit_status() != 0:
        die(f"не вдалося записати {remote_path}: {err.read().decode(errors='replace')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="192.168.31.1")
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", help="якщо не вказано, буде запитано без показу на екрані")
    ap.add_argument("--image", required=True, help="локальний *-squashfs-factory.ubi")
    ap.add_argument("--sha256", required=True, help="сума з офіційного sha256sums (можна весь рядок)")
    ap.add_argument("--backup-dir", default="./router-backup")
    ap.add_argument("--yes", action="store_true", help="дійсно писати у флеш")
    a = ap.parse_args()

    expected = a.sha256.strip().split()[0].lower()
    if not os.path.isfile(a.image):
        die(f"файл образу не знайдено: {a.image}")
    if not a.image.endswith("-squashfs-factory.ubi"):
        die("потрібен саме *-squashfs-factory.ubi (не sysupgrade.bin і не initramfs)")
    local_sum = sha256_bytes_of_file(a.image)
    if local_sum != expected:
        die(f"sha256 не збігається!\n  файл:      {local_sum}\n  очікувано: {expected}")
    print(f"[ok] sha256 образу: {local_sum}")

    password = a.password or getpass.getpass(f"Пароль {a.user}@{a.host}: ")
    print(f"[*] З'єднуюсь з {a.host} ...")
    ssh = connect(a.host, a.user, password)
    try:
        # --- 1. Модель ---
        model, _ = run(ssh, "cat /proc/xiaoqiang/model 2>/dev/null", check=False)
        if model.strip() != "RM1800":
            die(f"модель '{model.strip()}', очікувалась RM1800")
        print("[ok] модель RM1800")

        # --- 2. Таблиця розділів ---
        mtd_table, _ = run(ssh, "cat /proc/mtd")
        name2dev, dev2size = {}, {}
        for line in mtd_table.splitlines()[1:]:
            parts = line.split(None, 3)
            if len(parts) == 4:
                dev = parts[0].rstrip(":")
                name2dev[parts[3].strip().strip('"')] = dev
                dev2size[dev] = int(parts[1], 16)
        for name, (dev, _) in SLOTS.items():
            if name2dev.get(name) != dev:
                die(f"'{name}' має бути {dev}, а на пристрої: {name2dev.get(name)}")
        for p in BACKUP_PARTS:
            if p not in name2dev:
                die(f"не знайдено розділ '{p}' у /proc/mtd")
        print("[ok] rootfs=mtd12, rootfs_1=mtd13, критичні розділи на місці")

        # --- 3. Активний слот: cmdline і nvram мають збігатися ---
        cmdline, _ = run(ssh, "cat /proc/cmdline")
        active = None
        for arg in cmdline.split():
            if arg.startswith("ubi.mtd="):
                active = arg.split("=", 1)[1]
        flag, _ = run(ssh, "nvram get flag_boot_rootfs", check=False)
        flag = flag.strip()
        if active not in SLOTS:
            die(f"не вдалося визначити активний слот з cmdline (ubi.mtd={active})")
        if SLOTS[active][1] != flag:
            die(f"cmdline каже '{active}', а flag_boot_rootfs='{flag}' — не збігаються")
        target = "rootfs" if active == "rootfs_1" else "rootfs_1"
        target_dev, target_idx = SLOTS[target]
        if target in PROTECTED or target_dev in ("mtd8", "mtd9") or name2dev.get(target) != target_dev:
            die("внутрішня помилка вибору цілі")
        print(f"[ok] сток працює з {active} ({SLOTS[active][0]}), flag_boot_rootfs={flag}")
        print(f"[*] ЦІЛЬ: {target} (/dev/{target_dev}), прапорці будуть = {target_idx}")

        # --- 4. Ціль не має бути підключена до UBI ---
        attached, _ = run(ssh, "cat /sys/class/ubi/ubi*/mtd_num 2>/dev/null", check=False)
        if target_dev[3:] in attached.split():
            die(f"/dev/{target_dev} зараз підключений як UBI — писати не можна")
        print(f"[ok] /dev/{target_dev} не використовується")

        # --- 5. Консоль для відновлення ---
        env, _ = run(ssh, "nvram get uart_en; nvram get boot_wait; nvram get bootdelay", check=False)
        if env.split()[:2] != ["1", "on"]:
            print("[!] uart_en/boot_wait не 1/on — серійна консоль може не перервати U-Boot")
            if a.yes:
                die("спершу: nvram set uart_en=1; nvram set boot_wait=on; nvram set bootdelay=3; nvram commit")

        # --- 6. Бекап (лише читання) ---
        os.makedirs(a.backup_dir, exist_ok=True)
        print(f"[*] Бекап у {a.backup_dir} ...")
        sums = []
        for p in BACKUP_PARTS:
            dev = name2dev[p]
            fn = os.path.join(a.backup_dir, f"{dev}_{p.replace(':', '_')}.bin")
            n, s = fetch_to_file(ssh, f"cat /dev/{dev}", fn)
            if n != dev2size[dev]:
                die(f"бекап {p}: {n} байт, а розділ {dev2size[dev]}")
            sums.append(f"{s}  {os.path.basename(fn)}")
            print(f"    {p:12s} {dev:6s} {n} байт  ok")
        nv, _ = run(ssh, "nvram show", check=False, quiet=True)
        with open(os.path.join(a.backup_dir, "nvram_show.txt"), "w", encoding="utf-8") as f:
            f.write(nv)
        with open(os.path.join(a.backup_dir, "SHA256SUMS"), "w") as f:
            f.write("\n".join(sums) + "\n")

        flags = {
            "flag_boot_rootfs": target_idx,
            "flag_last_success": target_idx,
            "flag_boot_success": "1",
            "flag_ota_reboot": "0",
            "flag_try_sys1_failed": "0",
            "flag_try_sys2_failed": "0",
        }
        print("\n[ПЛАН]")
        print(f"  ubiformat /dev/{target_dev} -f {REMOTE_IMG} -y")
        for k, v in flags.items():
            print(f"  nvram set {k}={v}")
        print("  nvram commit")
        print(f"  Сток у {active} ({SLOTS[active][0]}) НЕ чіпається.")

        if not a.yes:
            print("\n[OK, СУХИЙ ПРОГІН] Нічого не записано. Для запису додайте --yes.")
            return

        typed = input(f"\nДля запису введіть точно '{target_dev}': ").strip()
        if typed != target_dev:
            die("підтвердження не збіглося, нічого не записано")

        # --- 7. Копіювання образу з перевіркою ---
        print("[*] Копіюю образ на роутер ...")
        upload(ssh, a.image, REMOTE_IMG)
        rsum = remote_sha256(ssh, REMOTE_IMG)
        if rsum != local_sum:
            die(f"sha256 на роутері {rsum} != {local_sum}")
        print(f"[ok] sha256 на роутері збігається")

        # --- 8. Запис і прапорці ---
        run(ssh, f"ubiformat /dev/{target_dev} -f {REMOTE_IMG} -y")
        for k, v in flags.items():
            run(ssh, f"nvram set {k}={v}")
        run(ssh, "nvram commit")
        for k, v in flags.items():
            got, _ = run(ssh, f"nvram get {k}", check=False, quiet=True)
            if got.strip() != v:
                die(f"{k}={got.strip()}, очікувалось {v}. НЕ перезавантажуйте, напишіть про це.")
        print(f"\n[OK] OpenWrt записано в {target} (/dev/{target_dev}), прапорці перевірено.")
        print("     Тепер: ssh root@192.168.31.1 reboot")
        print(f"     Відкат на сток: nvram/fw_setenv flag_boot_rootfs={SLOTS[active][1]} і reboot.")
    finally:
        ssh.close()


if __name__ == "__main__":
    main()
