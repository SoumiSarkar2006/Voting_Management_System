import os
import sys
import subprocess
import time
import re
import socket

def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(('127.0.0.1', port)) == 0

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("\n" + "=" * 70)
    print("         VOTING MANAGEMENT SYSTEM - MASTER LINK GENERATOR")
    print("=" * 70 + "\n")

    # 1. Start Flask app if needed
    if not is_port_open(5000):
        print("[1/2] Starting Flask application server...")
        python_exe = os.path.join(base_dir, ".venv", "Scripts", "python.exe")
        if not os.path.exists(python_exe):
            python_exe = sys.executable
        subprocess.Popen([python_exe, "main.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2.5)
    else:
        print("[1/2] Flask server is already running on port 5000.")

    # 2. Check cloudflared.exe
    cloudflared = os.path.join(base_dir, "cloudflared.exe")
    if not os.path.exists(cloudflared):
        print(f"[!] cloudflared.exe not found in {base_dir}")
        sys.exit(1)

    print("[2/2] Generating instant Worldwide Master Link via Cloudflare...")
    proc = subprocess.Popen(
        [cloudflared, "tunnel", "--url", "http://127.0.0.1:5000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    url_printed = False
    try:
        for line in iter(proc.stdout.readline, ''):
            if not url_printed:
                match = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line)
                if match:
                    master_url = match.group(0)
                    url_printed = True
                    print("\n" + "#" * 70)
                    print("  >>> YOUR MASTER PUBLIC LINK IS READY <<<")
                    print(f"  {master_url}")
                    print("#" * 70)
                    print("\n  * Open this link on Android, iPhone, or any laptop.")
                    print("  * Works on mobile data (4G/5G) or completely different Wi-Fi.")
                    print("  * Keep this terminal window open while you test or use the site.")
                    print("  * Press Ctrl+C here whenever you want to close the public link.\n")
    except KeyboardInterrupt:
        print("\nStopping master link...")
        proc.terminate()

if __name__ == "__main__":
    main()
