#ifndef R1_DRIVER_SESSION_H
#define R1_DRIVER_SESSION_H

#include "driver_python.h"

// All runtime files belong to one renderer and its driver. Keep the asset cwd at the EXE.
typedef struct {
    wchar_t dir[DRIVER_PYTHON_PATH_CAP];
    wchar_t log[DRIVER_PYTHON_PATH_CAP];
    wchar_t click[DRIVER_PYTHON_PATH_CAP];
    wchar_t clickTmp[DRIVER_PYTHON_PATH_CAP];
    wchar_t navMesh[DRIVER_PYTHON_PATH_CAP];
    wchar_t mapping[80];
    HANDLE job, process;
    BOOL keepLog, cancelled;
} DriverSession;
static DriverSession driver;
static wchar_t clientDir[DRIVER_PYTHON_PATH_CAP];
static wchar_t driverReason[512];
static HWND startupWindow;

static BOOL driverPath(wchar_t *out, const wchar_t *name)
{
    int n = swprintf(out, DRIVER_PYTHON_PATH_CAP, L"%ls\\%ls", driver.dir, name);
    return n > 0 && n < DRIVER_PYTHON_PATH_CAP;
}

static BOOL prepareDriver(void)
{
    const DWORD pid = GetCurrentProcessId();
    DWORD n = GetModuleFileNameW(NULL, clientDir, DRIVER_PYTHON_PATH_CAP);
    if (!n || n >= DRIVER_PYTHON_PATH_CAP) return FALSE;
    wchar_t *name = wcsrchr(clientDir, L'\\');
    if (!name) return FALSE;
    // Keep the separator for an EXE placed in a drive root.
    name[1] = L'\0';
    if (!SetCurrentDirectoryW(clientDir)) return FALSE;

    wchar_t temp[DRIVER_PYTHON_PATH_CAP];
    n = GetTempPathW(DRIVER_PYTHON_PATH_CAP-1, temp);
    if (!n || n + 100 >= DRIVER_PYTHON_PATH_CAP) return FALSE;
    wchar_t folder[DRIVER_PYTHON_PATH_CAP];
    int count = swprintf(folder, DRIVER_PYTHON_PATH_CAP, L"%lsGrimDynasty-R1-%lu-%llu",
                         temp, pid, (unsigned long long)GetTickCount64());
    if (count<=0 || count>=DRIVER_PYTHON_PATH_CAP) return FALSE;
    if (!CreateDirectoryW(folder, NULL)) {
        if (GetLastError()!=ERROR_ACCESS_DENIED || wcslen(clientDir)+100>=DRIVER_PYTHON_PATH_CAP)
            return FALSE;
        count = swprintf(folder, DRIVER_PYTHON_PATH_CAP, L"%lsGrimDynasty-R1-%lu-%llu",
                         clientDir, pid, (unsigned long long)GetTickCount64());
        if (count<=0 || count>=DRIVER_PYTHON_PATH_CAP || !CreateDirectoryW(folder,NULL)) return FALSE;
    }
    wcscpy(driver.dir, folder);
    swprintf(driver.mapping, 80, L"Local\\GrimDawnR1CharState-%lu", pid);
    return driverPath(driver.log, L"driver.log") && driverPath(driver.click, L"input_click.bin") &&
           driverPath(driver.clickTmp, L"input_click.tmp") && driverPath(driver.navMesh, L"navmesh_render.bin");
}

static void closeDriverProcesses(void)
{
    if (driver.job) {
        TerminateJobObject(driver.job, 1);
        // Wait for descendants to release the navigation files before removing them.
        for (int i = 0; i < 200; ++i) {
            JOBOBJECT_BASIC_ACCOUNTING_INFORMATION info;
            if (!QueryInformationJobObject(driver.job, JobObjectBasicAccountingInformation,
                                           &info, sizeof(info), NULL) || !info.ActiveProcesses) break;
            Sleep(10);
        }
        CloseHandle(driver.job);
        driver.job = NULL;
    }
    if (driver.process) {
        CloseHandle(driver.process);
        driver.process = NULL;
    }
}

static void stopDriver(void)
{
    closeDriverProcesses();
    if (!driver.dir[0]) return;
    static const wchar_t *const files[] = {L"input_click.bin", L"input_click.tmp", L"navmesh_render.bin",
                                           L"navpoly_dump.txt", L"r1_detour_cells.txt",
                                           L"scene.bin", L"overlay.bin", L"scene.tmp",
                                           L"overlay.tmp", L"loading.bin", L"loading_scene.bin",
                                           L"title.bin", L"title.tmp"};
    wchar_t path[DRIVER_PYTHON_PATH_CAP];
    for (size_t i = 0; i < sizeof(files)/sizeof(*files); ++i)
        if (driverPath(path, files[i])) DeleteFileW(path);
    if (!driver.keepLog) DeleteFileW(driver.log);
    RemoveDirectoryW(driver.dir);
}

static void showDriverError(HWND owner)
{
    driver.keepLog = TRUE;
    wchar_t lastLine[512] = L"";
    FILE *log = driver.log[0] ? _wfopen(driver.log, L"rb") : NULL;
    if (log) {
        // A Python traceback ends with the exception type and message.
        char line[1536];
        while (fgets(line, sizeof(line), log)) {
            line[strcspn(line, "\r\n")] = 0;
            if (*line) {
                wchar_t wide[1536];
                if (MultiByteToWideChar(CP_UTF8, 0, line, -1, wide, 1536))
                    swprintf(lastLine, 512, L"%.500ls", wide);
            }
        }
        fclose(log);
    }
    wchar_t message[DRIVER_PYTHON_PATH_CAP + 1200];
    swprintf(message, sizeof(message)/sizeof(*message), L"%ls\n%ls%ls%ls",
             driverReason, lastLine, driver.log[0] ? L"\n\n启动日志位于\n" : L"", driver.log);
    MessageBoxW(owner, message, L"Grim Dawn R1 · 角色驱动", MB_OK | MB_ICONERROR);
}
#endif
