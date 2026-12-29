"""Local launcher. Uses only loopback. No published port or telemetry."""
import json
import socket
import sys
import threading
import webbrowser
from http.client import HTTPConnection, HTTPException
import uvicorn
from knowledge import DATA
from app import app
HOST = "127.0.0.1"


def instance(port):
    """Chỉ kiểm tra trên máy này. Không mở trình duyệt tới một dịch vụ khác."""
    try:
        with socket.socket() as probe:
            probe.bind((HOST, port))
        return "free"
    except OSError:
        pass
    conn = HTTPConnection(HOST, port, timeout=2)
    try:
        conn.request("GET", "/")
        if "Bình Tân AI" not in conn.getresponse().read(65536).decode("utf-8"):
            return "busy"
        conn.request("GET", "/api/claude/home")
        counts = json.loads(conn.getresponse().read(65536))["mongo"]["counts"]
        if not isinstance(counts, dict) or "departments" not in counts:
            return "busy"
        if "terms" not in counts:
            return "legacy"
        conn.request("GET", "/api/claude/map")
        response = conn.getresponse()
        if response.status != 200:
            return "legacy"
        if json.loads(response.read()).get("layoutVersion") != 1:
            return "legacy"
        conn.request("GET", "/api/claude/verify/status")
        status = json.loads(conn.getresponse().read(65536))
        return "current" if status.get("rattle", {}).get("enforce") else "legacy"
    except (OSError, HTTPException, ValueError, TypeError, KeyError):
        return "busy"
    finally:
        conn.close()


def select_instance():
    # Giữ cổng mặc định trên máy chỉ chạy một phiên. Không dừng phiên cũ.
    for port in (8765,8766,8767,8768):
        state = instance(port)
        if state != "legacy":
            return port, state
    return 8768, "busy"


if __name__=="__main__":
    port, state = select_instance()
    url = f"http://{HOST}:{port}/"
    if state == "current":
        print("Bình Tân AI đang chạy tại", url)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        sys.exit(0)
    if state != "free":
        sys.exit(f"Cổng {port} đang được dùng. Kiểm tra ứng dụng đã mở trên máy.")
    print("\n BÌNH TÂN AI    |    Bản thử cục bộ\n",url,"\n")
    print(' Tài khoản nhân viên và quản trị nằm trong tệp riêng:')
    print(' ',DATA/'first-login.txt')
    print(' Tại màn hình đăng nhập, dùng staff hoặc admin cùng mật khẩu tương ứng.')
    print(' Không chia sẻ tệp mật khẩu. Ctrl+C để dừng dịch vụ.\n',flush=True)
    if '--no-browser' not in sys.argv:
        threading.Timer(1,webbrowser.open,args=[url]).start()
    uvicorn.run(app,host=HOST,port=port,access_log=False,log_level='warning')
