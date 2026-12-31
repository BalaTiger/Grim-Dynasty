#ifndef R1_DRIVER_PYTHON_H
#define R1_DRIVER_PYTHON_H

#include <windows.h>
#include <wchar.h>
#include <stdlib.h>

/* try_candidate receives a full executable path. A Python launcher (py.exe)
   needs -3 before the script. Returning FALSE continues the search. */
typedef BOOL (*DriverPythonCandidate)(const wchar_t *, BOOL, void *);

enum { DRIVER_PYTHON_PATH_CAP = 32768 };

static BOOL driver_python_file(const wchar_t *dir, const wchar_t *name, BOOL launcher,
                               BOOL alias, DriverPythonCandidate visit, void *ctx)
{
    wchar_t path[DRIVER_PYTHON_PATH_CAP];
    if (!dir || !*dir) return FALSE;
    int n = swprintf(path, DRIVER_PYTHON_PATH_CAP, L"%ls%ls%ls", dir,
                     name ? L"\\" : L"", name ? name : L"");
    if (n <= 0 || n >= DRIVER_PYTHON_PATH_CAP) return FALSE;
    wchar_t full[DRIVER_PYTHON_PATH_CAP];
    DWORD size = GetFullPathNameW(path, DRIVER_PYTHON_PATH_CAP, full, NULL);
    if (!size || size >= DRIVER_PYTHON_PATH_CAP) return FALSE;
    WIN32_FIND_DATAW info;
    HANDLE search = FindFirstFileW(full, &info);
    if (search == INVALID_HANDLE_VALUE) return FALSE;
    FindClose(search);
    if (info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) return FALSE;
    BOOL appAlias = (info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) &&
                    info.dwReserved0 == IO_REPARSE_TAG_APPEXECLINK;
    return appAlias == alias && visit(full, launcher, ctx);
}

static BOOL driver_python_registered(HKEY root, REGSAM view, DriverPythonCandidate visit, void *ctx)
{
    HKEY versions;
    if (RegOpenKeyExW(root, L"Software\\Python\\PythonCore", 0,
                      KEY_READ | view, &versions) != ERROR_SUCCESS) return FALSE;
    BOOL found = FALSE;
    for (DWORD i = 0; !found; ++i) {
        wchar_t tag[256];
        DWORD len = sizeof(tag) / sizeof(*tag);
        LONG status = RegEnumKeyExW(versions, i, tag, &len, NULL, NULL, NULL, NULL);
        if (status != ERROR_SUCCESS) break;
        if (wcsncmp(tag, L"3.", 2) != 0 || wcstol(tag + 2, NULL, 10) < 8) continue;

        wchar_t subkey[280], path[DRIVER_PYTHON_PATH_CAP];
        swprintf(subkey, sizeof(subkey) / sizeof(*subkey), L"%ls\\InstallPath", tag);
        DWORD bytes = sizeof(path);
        DWORD types = RRF_RT_REG_SZ | RRF_RT_REG_EXPAND_SZ;
        if (RegGetValueW(versions, subkey, L"ExecutablePath", types,
                         NULL, path, &bytes) == ERROR_SUCCESS)
            found = driver_python_file(path, NULL, FALSE, FALSE, visit, ctx);
        else {
            bytes = sizeof(path);
            if (RegGetValueW(versions, subkey, NULL, types, NULL, path, &bytes) == ERROR_SUCCESS)
                found = driver_python_file(path, L"python.exe", FALSE, FALSE, visit, ctx);
        }
    }
    RegCloseKey(versions);
    return found;
}

static BOOL driver_python_on_path(BOOL aliases, DriverPythonCandidate visit, void *ctx)
{
    wchar_t dirs[DRIVER_PYTHON_PATH_CAP];
    DWORD count = GetEnvironmentVariableW(L"PATH", dirs, DRIVER_PYTHON_PATH_CAP);
    if (!count || count >= DRIVER_PYTHON_PATH_CAP) return FALSE;
    wchar_t *dir = dirs;
    while (dir) {
        wchar_t *next = wcschr(dir, L';');
        if (next) *next++ = 0;
        size_t n = wcslen(dir);
        if (n >= 2 && dir[0] == L'"' && dir[n - 1] == L'"') {
            dir[n - 1] = 0;
            ++dir;
        }
        if (driver_python_file(dir, L"python.exe", FALSE, aliases, visit, ctx) ||
            driver_python_file(dir, L"py.exe", TRUE, aliases, visit, ctx)) return TRUE;
        dir = next;
    }
    return FALSE;
}

static BOOL find_driver_python(const wchar_t *client_dir, DriverPythonCandidate visit, void *ctx)
{
    static const wchar_t *const local[] = {
        L".venv\\Scripts\\python.exe", L"venv\\Scripts\\python.exe",
        L"python\\python.exe", L"python.exe"
    };
    for (unsigned i = 0; i < sizeof(local) / sizeof(*local); ++i)
        if (driver_python_file(client_dir, local[i], FALSE, FALSE, visit, ctx)) return TRUE;

    wchar_t venv[DRIVER_PYTHON_PATH_CAP];
    DWORD n = GetEnvironmentVariableW(L"VIRTUAL_ENV", venv, DRIVER_PYTHON_PATH_CAP);
    if (n && n < DRIVER_PYTHON_PATH_CAP &&
        driver_python_file(venv, L"Scripts\\python.exe", FALSE, FALSE, visit, ctx)) return TRUE;

    return driver_python_registered(HKEY_CURRENT_USER, 0, visit, ctx) ||
           driver_python_registered(HKEY_LOCAL_MACHINE, KEY_WOW64_64KEY, visit, ctx) ||
           driver_python_registered(HKEY_LOCAL_MACHINE, KEY_WOW64_32KEY, visit, ctx) ||
           driver_python_on_path(FALSE, visit, ctx) ||
           driver_python_on_path(TRUE, visit, ctx);
}

#endif
