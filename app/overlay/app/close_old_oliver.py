"""Close old Oliver Overlay rings before START opens the new one.
Only python processes running oliver_overlay.py, any version or folder,
so the old big ring closes too. Nothing else is touched. Plain message.
"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core

def list_processes():
    if os.name != "nt":
        return []
    ps = ("Get-CimInstance Win32_Process | "
          "Where-Object { $_.Name -like 'python*' } | "
          "ForEach-Object { \"$($_.ProcessId)|$($_.Name)|$($_.CommandLine)\" }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30,
                             **core.no_window_kwargs())
    except Exception:
        return []
    rows = []
    for line in out.stdout.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and parts[0].strip().isdigit():
            rows.append((int(parts[0]), parts[1], parts[2]))
    return rows

def main():
    pids = core.old_overlay_pids(list_processes(), own_pid=os.getpid())
    closed = 0
    for pid in pids:
        r = subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, text=True,
                           **core.no_window_kwargs())
        if r.returncode == 0:
            closed += 1
    if closed == 1:
        print("Closed 1 old Oliver ring. Only one button will show.")
    elif closed > 1:
        print(f"Closed {closed} old Oliver rings. Only one button will show.")
    else:
        print("No old Oliver ring was running.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
