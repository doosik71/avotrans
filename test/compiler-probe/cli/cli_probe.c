#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>
#include <string.h>
#include "cli_probe.h"

static wchar_t *wide_path(const char *text) {
    int length = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, NULL, 0);
    if (!length) return NULL;
    wchar_t *wide = malloc(length * sizeof(*wide));
    if (wide && !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, wide, length)) {
        free(wide);
        return NULL;
    }
    return wide;
}

static const char *utf8_copy(const wchar_t *wide) {
    static char *utf8;
    free(utf8);
    utf8 = NULL;
    if (!wide) return NULL;
    int length = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, -1, NULL, 0, NULL, NULL);
    if (length) utf8 = malloc(length);
    if (utf8 && !WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, -1, utf8, length, NULL, NULL)) {
        free(utf8);
        utf8 = NULL;
    }
    return utf8;
}

const char *probe_arg(int index) {
    int count;
    wchar_t **args = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!args) return NULL;
    const char *result = utf8_copy(index >= 0 && index < count ? args[index] : NULL);
    LocalFree(args);
    return result;
}

int probe_stderr(const char *message) {
    HANDLE handle = GetStdHandle(STD_ERROR_HANDLE);
    DWORD length = (DWORD)strlen(message), written;
    return WriteFile(handle, message, length, &written, NULL) && written == length;
}

int probe_move(const char *from, const char *to) {
    wchar_t *wide_from = wide_path(from), *wide_to = wide_path(to);
    int result = ERROR_NO_UNICODE_TRANSLATION;
    if (wide_from && wide_to) {
        result = MoveFileExW(wide_from, wide_to, 0) ? 0 : (int)GetLastError();
    }
    free(wide_from);
    free(wide_to);
    return result;
}

const char *probe_reserve_temp(const char *directory) {
    wchar_t *wide = wide_path(directory);
    if (!wide) return NULL;
    wchar_t name[MAX_PATH];
    UINT reserved = GetTempFileNameW(wide, L"avo", 0, name);
    free(wide);
    if (!reserved) return NULL;
    const char *result = utf8_copy(name);
    if (!result) DeleteFileW(name);
    return result;
}
