import os
import socket
from app import create_app

app = create_app()


def _get_lan_ips() -> list[str]:
    """Discover non-loopback IPv4 addresses so other Wi-Fi/LAN devices can connect."""
    ips: list[str] = []
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("10.255.255.255", 1))
        primary_ip = sock.getsockname()[0]
        sock.close()
        if primary_ip and not primary_ip.startswith("127."):
            ips.append(primary_ip)
    except OSError:
        pass

    try:
        hostname_ips = socket.gethostbyname_ex(socket.gethostname())[2]
        for ip in hostname_ips:
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    return ips


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_ENV", "development").lower() == "development"

    print("\nSmartGate Server URLs:")
    print(f"  Local:   http://127.0.0.1:{port}")
    lan_ips = _get_lan_ips()
    if lan_ips:
        for ip in lan_ips:
            print(f"  Network: http://{ip}:{port}  (open this on phone/tablet/other laptop on same Wi-Fi)")
    else:
        print("  Network: Connect to Wi-Fi/LAN and use your PC's IPv4 address on port", port)
    print()

    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)
