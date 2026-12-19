import struct, hashlib, sys, gzip, os

# 原厂 boot.img（同机型同系统版本，作打包骨架）；可用环境变量 STOCK_BOOT 指定路径
STOCK = os.environ.get("STOCK_BOOT", "stock_boot.img")
PAGE = 2048


def pages(n):
    return (n + PAGE - 1) // PAGE * PAGE


def build(kernel_path, out_path, label):
    d = open(STOCK, 'rb').read()
    hdr = bytearray(d[:PAGE])
    ks, = struct.unpack_from('<I', hdr, 8)
    rs, = struct.unpack_from('<I', hdr, 16)
    roff = PAGE + pages(ks)
    dt_off = roff + pages(rs)
    dt_total, = struct.unpack_from('>I', d, dt_off + 4)
    dt_end = dt_off + pages(dt_total)

    ramdisk = d[roff:roff + rs]
    dtbo = d[dt_off:dt_off + dt_total]
    vbmeta = d[dt_end + 2048:dt_end + 2048 + 1664]
    assert vbmeta[:4] == b'AVB0'

    k = open(kernel_path, 'rb').read()
    assert k[:2] == b'\x1f\x8b'
    full = gzip.decompress(k)
    banner = full[full.find(b'Linux version'):full.find(b'Linux version') + 60].decode('utf-8', 'replace')

    # Extract the stock plaintext banner from the stock (compressed) kernel so
    # the manager's slot-info reader (raw `strings | grep "Linux version "`)
    # can find it in the final image padding. The manager cannot decompress
    # Image.gz, so without this plaintext copy it reports "无法获取槽位信息".
    k_stock = d[PAGE:PAGE + ks]
    assert k_stock[:2] == b'\x1f\x8b'
    full_stock = gzip.decompress(k_stock)
    si = full_stock.find(b'Linux version')
    assert si >= 0
    ei = full_stock.find(b'\n', si)
    stock_banner_line = full_stock[si:ei] + b'\n'

    def calc_id(kk, rr, ss, dt):
        h = hashlib.sha1()
        for blob in (kk, rr, ss, dt):
            h.update(blob)
            h.update(struct.pack('<I', len(blob)))
        return h.digest()[:8]

    struct.pack_into('<I', hdr, 8, len(k))
    struct.pack_into('<I', hdr, 16, len(ramdisk))
    hdr[576:584] = calc_id(k, ramdisk, b'', b'')

    body = bytes(hdr) + k + b'\x00' * (pages(len(k)) - len(k))
    body += ramdisk + b'\x00' * (pages(len(ramdisk)) - len(ramdisk))
    body += dtbo + b'\x00' * (pages(len(dtbo)) - len(dtbo))
    new_dt_end = len(body)
    body += vbmeta
    pad_len = len(d) - 64 - len(body)
    if pad_len >= len(stock_banner_line):
        body += stock_banner_line + b'\x00' * (pad_len - len(stock_banner_line))
    else:
        body += b'\x00' * pad_len

    footer = bytearray(64)
    footer[0:4] = b'AVBf'
    struct.pack_into('>II', footer, 4, 1, 0)
    struct.pack_into('>QQQ', footer, 12, new_dt_end, new_dt_end, 1664)
    img = body + bytes(footer)
    open(out_path, 'wb').write(img)

    print(f"[{label}] kernel={len(k)} banner={banner}")
    print(f"[{label}] dt_end={new_dt_end} size={len(img)} sha256={hashlib.sha256(img).hexdigest().upper()}")
    return out_path


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'boot')
