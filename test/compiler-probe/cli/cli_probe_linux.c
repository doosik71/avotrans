#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#include "cli_probe.h"

const char *probe_arg(int index) {
    static char *argument;
    static size_t capacity;

    if (index < 0) return NULL;
    FILE *command_line = fopen("/proc/self/cmdline", "rb");
    if (!command_line) return NULL;

    const char *result = NULL;
    while (getdelim(&argument, &capacity, '\0', command_line) != -1) {
        if (index-- == 0) {
            result = argument;
            break;
        }
    }
    fclose(command_line);
    return result;
}

int probe_stderr(const char *message) {
    return fputs(message, stderr) != EOF && fflush(stderr) == 0;
}

int probe_move(const char *from, const char *to) {
    if (renameat2(AT_FDCWD, from, AT_FDCWD, to, RENAME_NOREPLACE) == 0) return 0;
    return errno;
}

const char *probe_reserve_temp(const char *directory) {
    static char *previous_path;
    free(previous_path);
    previous_path = NULL;

    // mkstemps preserves the suffix so the runner can check for leftover files.
    char *path;
    if (asprintf(&path, "%s/avoXXXXXX.tmp", directory) < 0) return NULL;
    int fd = mkstemps(path, 4);
    if (fd < 0) {
        free(path);
        return NULL;
    }
    if (close(fd) != 0) {
        unlink(path);
        free(path);
        return NULL;
    }

    previous_path = path;
    return path;
}
