# -*- coding: utf-8 -*-
"""下载 GSE267097 的计数矩阵(barcodes+features+matrix)。
- 从样本级 suppl 目录下单个文件，跳过 Anna_CART_4(无元数据) 和 Anna_CART_5(纯对照)。
- curl -C - 断点续传 + gzip 完整性校验，可重复运行(已完整的自动跳过)。
"""
import os, re, subprocess, gzip, urllib.request

BASE   = "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE267nnn/GSE267097/suppl"
SAMPLE = "https://ftp.ncbi.nlm.nih.gov/geo/samples/{d}/{gsm}/suppl/{fn}"
OUT    = r"E:/problem/data/GSE267097/matrices"
SKIP   = ("Anna_CART_4", "Anna_CART_5")   # 无元数据 / 纯对照
os.makedirs(OUT, exist_ok=True)


def fetch_filelist():
    raw = urllib.request.urlopen(f"{BASE}/filelist.txt", timeout=60).read().decode("utf-8", "ignore")
    items = []
    for line in raw.splitlines():
        if not line or line.startswith("#") or line.startswith("Archive"):
            continue
        p = line.split("\t")
        if len(p) < 4 or p[0] != "File":
            continue
        name, size = p[1], p[3]
        if not name.endswith(("_matrix.mtx.gz", "_barcodes.tsv.gz", "_features.tsv.gz")):
            continue
        if any(s in name for s in SKIP):
            continue
        gsm = name.split("_")[0]
        items.append((gsm, name, int(size)))
    return items


def ok(path, size):
    if not os.path.exists(path) or os.path.getsize(path) < size:
        return False
    try:
        with gzip.open(path, "rb") as f:
            while f.read(1 << 20):
                pass
        return True
    except Exception:
        return False


def main():
    items = fetch_filelist()
    total = sum(s for _, _, s in items)
    done = 0
    for gsm, name, size in items:
        dest = os.path.join(OUT, name)
        if ok(dest, size):
            done += size
            print(f"[skip] {name}", flush=True)
            continue
        d = "GSM" + gsm[3:7] + "nnn"
        url = SAMPLE.format(d=d, gsm=gsm, fn=name)
        print(f"[get ] {name} ({size/1e6:.1f}MB)", flush=True)
        subprocess.run(["curl", "-sS", "-C", "-", "--retry", "30",
                        "--retry-all-errors", "--retry-delay", "2",
                        "-o", dest, url])
        if ok(dest, size):
            done += size
        else:
            print(f"[FAIL] {name} (exit)", flush=True)
    print(f"[DONE] {done/1e6:.1f}MB / {total/1e6:.1f}MB", flush=True)


if __name__ == "__main__":
    main()
