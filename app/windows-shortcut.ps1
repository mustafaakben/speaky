<#
.SYNOPSIS
Creates a Speaky shortcut in the Windows Start menu.

.DESCRIPTION
Starts app\orb.py with pythonw.exe (no console window). Logs go to
%LOCALAPPDATA%\Speaky\Speaky.log. Automatically prefers:
  1. -Python parameter
  2. $env:SPEAKY_PYTHON
  3. <repo>\.venv\Scripts\pythonw.exe (created by app\install.ps1)
  4. pythonw.exe on PATH

.EXAMPLE
powershell -ExecutionPolicy Bypass -File app\windows-shortcut.ps1
#>
param(
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$venvPythonw = Join-Path $root ".venv\Scripts\pythonw.exe"

if (-not $Python) {
    if ($env:SPEAKY_PYTHON -and (Test-Path $env:SPEAKY_PYTHON)) {
        $Python = $env:SPEAKY_PYTHON
    } elseif (Test-Path $venvPythonw) {
        $Python = $venvPythonw
    } else {
        $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
        if ($cmd) { $Python = $cmd.Source }
    }
}

if (-not $Python -or -not (Test-Path $Python)) {
    Write-Error "Could not find pythonw.exe. Run 'powershell -ExecutionPolicy Bypass -File app\install.ps1' first, or pass -Python <path>."
    exit 1
}

$shortcut = "$([Environment]::GetFolderPath('Programs'))\Speaky.lnk"
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
$link.TargetPath = $Python
$link.Arguments = "`"$PSScriptRoot\orb.py`""
$link.WorkingDirectory = $root
$link.IconLocation = "$PSScriptRoot\Speaky.ico"
$link.Save()

# Assign the same AppUserModelID that orb_windows.py sets at runtime so Windows
# groups Speaky under its own taskbar icon instead of "Python".
Add-Type @"
using System;
using System.Runtime.InteropServices;

public static class SpeakyShortcut {
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PropertyKey { public Guid Format; public uint Id; }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    struct PropVariant { [FieldOffset(0)] public ushort Type; [FieldOffset(8)] public IntPtr Text; }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant value);
        void SetValue(ref PropertyKey key, ref PropVariant value);
        void Commit();
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHGetPropertyStoreFromParsingName(
        string path, IntPtr context, int flags, ref Guid interfaceId, out IPropertyStore store);

    public static void SetAppName(string shortcut, string name) {
        Guid storeId = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99");
        PropertyKey appName = new PropertyKey { Format = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), Id = 5 };
        PropVariant value = new PropVariant { Type = 31, Text = Marshal.StringToCoTaskMemUni(name) };
        IPropertyStore store;
        SHGetPropertyStoreFromParsingName(shortcut, IntPtr.Zero, 2, ref storeId, out store);
        store.SetValue(ref appName, ref value);
        store.Commit();
        Marshal.ReleaseComObject(store);
        Marshal.FreeCoTaskMem(value.Text);
    }
}
"@
[SpeakyShortcut]::SetAppName($shortcut, "Speaky")

Write-Host "Speaky shortcut created in Start menu (using $Python)."
Write-Host "Start Speaky from the Start menu, then right-click its taskbar icon to pin it."
