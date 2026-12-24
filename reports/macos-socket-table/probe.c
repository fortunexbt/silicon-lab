// Reads the kernel socket tables and prints how many sockets the header announces and how many
// records follow. Prints counts only, never addresses.
//   probe                  open 2 TCP listeners and 1 UDP socket, read every table
//   probe scope            also fork a child holding 3 TCP listeners
//   probe parse NAME       parse a raw table from stdin (output of `sysctl -b NAME`)
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/sysctl.h>
#include <sys/wait.h>
#include <unistd.h>

static const char *TABLES[] = {
    "net.inet.tcp.pcblist", "net.inet.tcp.pcblist64", "net.inet.tcp.pcblist_n",
    "net.inet.udp.pcblist", "net.inet.udp.pcblist64", "net.inet.udp.pcblist_n",
    "net.local.stream.pcblist_n", "net.local.dgram.pcblist_n"};
enum { HEADER = 24, XSO_INPCB = 0x10, XSO_UNPCB = 0x200 };

static uint16_t mine[8];
static int nmine;

static int listener(int type) {
  int fd = socket(AF_INET, type, 0);
  struct sockaddr_in a = {.sin_len = sizeof a, .sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  socklen_t n = sizeof a;
  if (fd < 0 || bind(fd, (void *)&a, n) || (type == SOCK_STREAM && listen(fd, 1)) || getsockname(fd, (void *)&a, &n)) exit(2);
  return ntohs(a.sin_port);
}

static uint32_t u32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }

// Delivered records, and for the _n tables how many carry one of our ports.
static void count(const char *name, const uint8_t *b, size_t n, int *records, int *own) {
  int tagged = strstr(name, "pcblist_n") != NULL;
  *records = 0;
  *own = tagged && strstr(name, "inet") ? 0 : -1;
  size_t at = n >= 4 ? u32(b) : n;  // the header states its own length
  while (at + 8 <= n) {
    uint32_t len = u32(b + at), kind = u32(b + at + 4);
    if (len == HEADER && n - at <= HEADER + 7) break;  // trailer
    if (len < 8) break;
    if (!tagged) (*records)++;
    else if (kind == XSO_INPCB || kind == XSO_UNPCB) {
      (*records)++;
      if (kind == XSO_INPCB) {
        uint16_t port; memcpy(&port, b + at + 18, 2); port = ntohs(port);
        for (int i = 0; i < nmine; i++) if (mine[i] == port) { (*own)++; break; }
      }
    }
    at += tagged ? (len + 7) & ~7u : len;
  }
}

static void report(const char *name, int rc, int err, const uint8_t *b, size_t n, int first) {
  int records = 0, own = -1;
  if (!rc) count(name, b, n, &records, &own);
  printf("%s\"%s\":{\"rc\":%d,\"errno\":%d,\"announced\":%u,\"delivered\":%d,\"own\":%d}", first ? "" : ",", name, rc,
         rc ? err : 0, !rc && n >= 8 ? u32(b + 4) : 0, records, own);
}

int main(int argc, char **argv) {
  static uint8_t in[64 << 20];
  if (argc == 3 && !strcmp(argv[1], "parse")) {
    size_t n = fread(in, 1, sizeof in, stdin);
    printf("{"); report(argv[2], n ? 0 : -1, 0, in, n, 1); printf("}\n");
    return 0;
  }
  int pipefd[2], child = 0, scope = argc == 2 && !strcmp(argv[1], "scope");
  uint16_t theirs[3];
  if (scope) {
    pipe(pipefd);
    if (!(child = fork())) {
      for (int i = 0; i < 3; i++) theirs[i] = (uint16_t)listener(SOCK_STREAM);
      write(pipefd[1], theirs, sizeof theirs);
      pause();
    }
    read(pipefd[0], theirs, sizeof theirs);
  }
  for (int i = 0; i < 2; i++) mine[nmine++] = (uint16_t)listener(SOCK_STREAM);
  mine[nmine++] = (uint16_t)listener(SOCK_DGRAM);
  printf("{");
  for (int i = 0; i < 8; i++) {
    size_t n = 0;
    int rc = sysctlbyname(TABLES[i], NULL, &n, NULL, 0);
    n += n / 4 + 65536;
    uint8_t *b = malloc(n);
    if (!rc) rc = sysctlbyname(TABLES[i], b, &n, NULL, 0);
    report(TABLES[i], rc, errno, b, n, i == 0);
    if (scope && i == 2) {
      int r, own; count(TABLES[i], b, n, &r, &own);
      nmine = 3; memcpy(mine, theirs, sizeof theirs);
      int kids; count(TABLES[i], b, n, &r, &kids);
      printf(",\"scope\":{\"own_seen\":%d,\"child_seen\":%d,\"delivered\":%d}", own, kids, r);
      break;
    }
    free(b);
  }
  printf("}\n");
  if (child) { kill(child, SIGKILL); waitpid(child, NULL, 0); }
  return 0;
}
