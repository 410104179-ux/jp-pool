#!/usr/bin/env python3
"""Build a JP-only Mihomo proxy-provider pool from a VPN Gate CSV snapshot.

Home (non public-vpn) nodes and public-vpn relay spares are built as two
separate pools so the client can prefer real residential exits and only
fall back to the shared relay segment. Output is a provider file with a
single `proxies:` list; names are prefixed HOME- / SPARE- for group filters.
No credentials are involved: VPN Gate nodes are public and use vpn/vpn.
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build_clash.py")
HOME_TOP_N = 12
SPARE_TOP_N = 4


def split_csv(raw):
    """Return (home_csv_text, spare_csv_text) keeping original lines verbatim."""
    lines = [l for l in raw.splitlines() if l.strip()]
    if not lines or not lines[0].startswith("*vpn_servers"):
        raise SystemExit("ERROR: CSV snapshot missing *vpn_servers header")
    header = None
    home, spare = [], []
    for line in lines[1:]:
        if line.startswith("#"):
            header = line
            continue
        if line.startswith("*"):
            continue
        try:
            row = next(csv.reader(io.StringIO(line)))
        except Exception:
            continue
        if len(row) < 7 or row[6] != "JP":
            continue
        (spare if row[0].startswith("public-vpn") else home).append(line)
    if header is None:
        raise SystemExit("ERROR: CSV snapshot missing column header")

    def render(rows):
        return "\n".join(["*vpn_servers", header] + rows + ["*"]) + "\n"

    return render(home), render(spare), len(home), len(spare)


def build_pool(csv_text, top_n, tmpdir, tag):
    csv_path = os.path.join(tmpdir, f"{tag}.csv")
    out_path = os.path.join(tmpdir, f"{tag}.yaml")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write(csv_text)
    proc = subprocess.run(
        [sys.executable, BUILD, "--country", "JP", "--tcp-only",
         "--top-n", str(top_n), "--csv", csv_path, "--out", out_path],
        capture_output=True, text=True, timeout=180,
    )
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0 or not os.path.exists(out_path):
        return None
    with open(out_path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("proxies") or []


def clean(proxies, prefix, limit, seen_ips):
    out = []
    for p in proxies:
        if p.get("type") != "openvpn" or p.get("proto") != "tcp":
            continue
        ip = str(p.get("server", ""))
        if not ip or ip in seen_ips:
            continue
        seen_ips.add(ip)
        q = dict(p)
        # VPN Gate client cert is a dummy self-signed SHA1 cert; username/
        # password auth (vpn/vpn) does not need it, and stricter cores warn
        # or drop the nodes over it. Strip cert/key, keep ca.
        q.pop("cert", None)
        q.pop("key", None)
        q["name"] = f"{prefix}-JP-{len(out) + 1:02d}-{ip.replace('.', '-')}"
        out.append(q)
        if len(out) >= limit:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.csv, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    home_csv, spare_csv, n_home, n_spare = split_csv(raw)
    print(f"JP candidates: home={n_home} spare(public-vpn)={n_spare}",
          file=sys.stderr)
    if n_home == 0:
        raise SystemExit("ERROR: no JP home candidates; keeping old pool")

    with tempfile.TemporaryDirectory() as tmpdir:
        home_raw = build_pool(home_csv, HOME_TOP_N, tmpdir, "home")
        if not home_raw:
            raise SystemExit("ERROR: home pool build failed; keeping old pool")
        spare_raw = build_pool(spare_csv, SPARE_TOP_N, tmpdir, "spare") or []

    seen = set()
    home = clean(home_raw, "HOME", HOME_TOP_N, seen)
    spare = clean(spare_raw, "SPARE", SPARE_TOP_N, seen)
    if len(home) < 3:
        raise SystemExit(f"ERROR: only {len(home)} home nodes; keeping old pool")

    doc = {"proxies": home + spare}
    text = ("# JP residential pool (VPN Gate public nodes, TCP only).\n"
            "# HOME- = residential exits, SPARE- = public relay spares.\n"
            "# Use behind a front proxy (dialer-proxy); direct use from\n"
            "# mainland China will mostly fail handshake interference.\n"
            + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False,
                             width=120))
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, args.out)
    print(json.dumps({"home": len(home), "spare": len(spare),
                      "names": [p["name"] for p in home + spare]}))


if __name__ == "__main__":
    main()
