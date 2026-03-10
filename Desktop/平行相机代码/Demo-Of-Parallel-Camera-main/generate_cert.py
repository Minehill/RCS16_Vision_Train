import os
from OpenSSL import crypto
import socket


def get_local_ip():
    """获取本机局域网 IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def generate_self_signed_cert():
    # 创建 ssl 目录
    CERT_DIR = 'ssl'
    if not os.path.exists(CERT_DIR):
        os.makedirs(CERT_DIR)
        print(f"创建目录: {CERT_DIR}")

    CERT_FILE = os.path.join(CERT_DIR, 'cert.pem')
    KEY_FILE = os.path.join(CERT_DIR, 'key.pem')

    # 如果证书已存在，跳过
    if os.path.exists(CERT_FILE) and os.path.exists(KEY_FILE):
        print("证书已存在，跳过生成。")
        return

    print("正在生成自签名 SSL 证书...")

    # 生成密钥
    k = crypto.PKey()
    k.generate_key(crypto.TYPE_RSA, 2048)

    # 生成证书
    cert = crypto.X509()
    cert.get_subject().C = "CN"
    cert.get_subject().ST = "State"
    cert.get_subject().L = "City"
    cert.get_subject().O = "Organization"
    cert.get_subject().OU = "Organizational Unit"
    cert.get_subject().CN = get_local_ip()  # 使用本机IP作为通用名称

    cert.set_serial_number(1000)
    cert.gmtime_adj_notBefore(0)
    cert.gmtime_adj_notAfter(10 * 365 * 24 * 60 * 60)  # 10年有效期
    cert.set_issuer(cert.get_subject())
    cert.set_pubkey(k)
    cert.sign(k, 'sha256')

    # 写入文件
    with open(CERT_FILE, "wb") as f:
        f.write(crypto.dump_certificate(crypto.FILETYPE_PEM, cert))

    with open(KEY_FILE, "wb") as f:
        f.write(crypto.dump_privatekey(crypto.FILETYPE_PEM, k))

    print(f"证书已生成:\n - {CERT_FILE}\n - {KEY_FILE}")


if __name__ == '__main__':
    generate_self_signed_cert()