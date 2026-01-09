import subprocess
import os
import sys

log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "install_log.txt")
def log(msg):
    with open(log_file, "a") as f:
        f.write(str(msg) + "\n")
    print(msg)

log("Starting installation of mercantile...")
try:
    # Use the same python executable to run pip
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "mercantile"],
        capture_output=True,
        text=True
    )
    log("Stdout:")
    log(result.stdout)
    log("Stderr:")
    log(result.stderr)
    log(f"Return code: {result.returncode}")
except Exception as e:
    log(f"Installation failed: {e}")
