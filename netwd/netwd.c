/* netwd: watchdog інтернет-з'єднання для роутерів на базі OpenWrt.
 * Немає зв'язку -> перепідняти WAN -> якщо не допомогло, перезавантажити. */
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <syslog.h>
#include <unistd.h>

/* TCP-підключення з таймаутом: 1 = є зв'язок */
static int probe(const char *ip, int port, int timeout_ms)
{
    struct sockaddr_in a;
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET;
    a.sin_port = htons(port);
    if (inet_pton(AF_INET, ip, &a.sin_addr) != 1) return 0;

    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) return 0;
    fcntl(s, F_SETFL, O_NONBLOCK);

    int ok = connect(s, (struct sockaddr *)&a, sizeof a) == 0;
    if (!ok && errno == EINPROGRESS) {
        struct pollfd p = { .fd = s, .events = POLLOUT };
        int err = 0;
        socklen_t len = sizeof err;
        ok = poll(&p, 1, timeout_ms) == 1 &&
             getsockopt(s, SOL_SOCKET, SO_ERROR, &err, &len) == 0 && err == 0;
    }
    close(s);
    return ok;
}

static int online(void)
{
    return probe("1.1.1.1", 443, 3000) || probe("8.8.8.8", 53, 3000) ||
           probe("9.9.9.9", 53, 3000);
}

static void run(const char *cmd, int dry)
{
    syslog(LOG_WARNING, "%s%s", dry ? "(тест) " : "", cmd);
    if (!dry && system(cmd) != 0) syslog(LOG_ERR, "команда не виконалась: %s", cmd);
}

int main(int argc, char **argv)
{
    int interval = 20, max_fail = 4, max_restart = 3, dry = 0, c;
    while ((c = getopt(argc, argv, "i:f:r:n")) != -1) {
        if (c == 'i') interval = atoi(optarg);
        else if (c == 'f') max_fail = atoi(optarg);
        else if (c == 'r') max_restart = atoi(optarg);
        else if (c == 'n') dry = 1;
        else { fprintf(stderr, "netwd [-i сек] [-f невдач] [-r спроб] [-n]\n"); return 2; }
    }
    if (interval < 1 || max_fail < 1 || max_restart < 1) return 2;

    openlog("netwd", LOG_PID | (dry ? LOG_PERROR : 0), LOG_DAEMON);
    int fails = 0, restarts = 0, was_online = 0;

    for (;; sleep(interval)) {
        if (online()) {
            if (fails || restarts) syslog(LOG_NOTICE, "зв'язок відновлено");
            fails = restarts = 0;
            was_online = 1;
            continue;
        }
        syslog(LOG_INFO, "немає зв'язку (%d/%d)", fails + 1, max_fail);
        if (++fails < max_fail) continue;
        fails = 0;

        if (restarts < max_restart) {
            restarts++;
            run("ifup wan", dry);
        } else if (was_online) {
            run("reboot", dry);
            was_online = 0;
        } else {
            /* інтернету не було від запуску: без циклу перезавантажень */
            restarts = 0;
        }
    }
}
