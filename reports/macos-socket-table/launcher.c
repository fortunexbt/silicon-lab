// Runs its arguments as a child and waits, so the child gains one ad-hoc signed ancestor.
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>
int main(int argc, char **argv) {
  int status;
  if (argc < 2) return 2;
  pid_t p = fork();
  if (!p) { execv(argv[1], argv + 1); _exit(127); }
  waitpid(p, &status, 0);
  return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
