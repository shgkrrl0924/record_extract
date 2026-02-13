import os
import sys
import subprocess
import time
import re

def get_pid_on_port(port):
    """Finds the PID of the process listening on the specified port (Windows)."""
    try:
        # Run netstat to find the PID
        output = subprocess.check_output(f"netstat -ano | findstr :{port}", shell=True).decode()
        lines = output.strip().split('\n')
        for line in lines:
            parts = line.strip().split()
            # Look for LISTENING state
            if len(parts) >= 5 and 'LISTENING' in parts:
                pid = parts[-1]
                return pid
    except subprocess.CalledProcessError:
        # Command failed (likely no process found)
        return None
    except Exception as e:
        print(f"Error checking port: {e}")
        return None
    return None

def kill_process(pid):
    """Kills the process with the given PID."""
    if not pid:
        return
    print(f"Killing process on port 8000 (PID: {pid})...")
    try:
        subprocess.run(f"taskkill /F /PID {pid}", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1) # Wait for it to die
    except subprocess.CalledProcessError:
        print(f"Failed to kill PID {pid}. It may have already exited.")

def main():
    # 1. Check and Kill
    pid = get_pid_on_port(8000)
    if pid:
        kill_process(pid)
    else:
        print("No existing server found on port 8000.")

    # 2. Start Server
    print("Starting Backend Server...")
    os.environ.setdefault("VECTOR_DB_BACKEND", "fallback")
    # Using sys.executable to ensure we use the same python interpreter
    cmd = [sys.executable, "-m", "src.web.backend.main"]
    
    try:
        # Use Popen to let it run
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\nStopping server...")

if __name__ == "__main__":
    main()
