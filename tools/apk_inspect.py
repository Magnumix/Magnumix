#!/usr/bin/env python3
"""
APK inspector (stdlib only, no Java required).

Usage:
    python3 tools/apk_inspect.py app.apk
    python3 tools/apk_inspect.py app.apk --json report.json --md report.md
    python3 tools/apk_inspect.py app.apk --extract unpacked/

Parses:
  * ZIP entries (sizes, compression, native ABIs, assets/res overview)
  * AndroidManifest.xml (binary AXML: package, version, permissions,
    components, SDK levels, debuggable/allowBackup, launcher activity)
  * classes*.dex (header + string table: URLs, class refs, interesting strings)
  * META-INF/* and the APK Signing Block (v2/v3 presence)
  * resources.arsc presence / rough string hints

This is the *analysis* step. Rebuilding (apktool + jadx + apksigner)
needs a JDK and is done after we know what exactly to change.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
import zipfile
from collections import Counter, defaultdict

# ---------------------------------------------------------------- AXML ----

def _uleb(data, off):
    r, s = 0, 0
    while True:
        b = data[off]; off += 1
        r |= (b & 0x7F) << s; s += 7
        if not (b & 0x80):
            break
    return r, off

class StringPool:
    def __init__(self, data, off):
        # chunk header: type(2) headerSize(2) size(4)
        self.type, self.header_size, self.size = struct.unpack_from("<HHI", data, off)
        (self.count, self.style_count, self.flags,
         self.strings_start, self.styles_start) = struct.unpack_from("<IIIII", data, off + 8)
        self.utf8 = bool(self.flags & 0x100)
        self.strings = []
        base = off + self.header_size
        offsets = struct.unpack_from("<%dI" % self.count, data, base) if self.count else ()
        for o in offsets:
            p = off + self.strings_start + o
            try:
                if self.utf8:
                    # utf16len (uleb-ish var), utf8len, bytes, NUL
                    _, p = _uleb(data, p); _, p = _uleb(data, p)
                    end = data.index(b"\x00", p)
                    self.strings.append(data[p:end].decode("utf-8", "replace"))
                else:
                    # UTF-16 length: u16le, with high bit meaning a second u16 follows
                    first, = struct.unpack_from("<H", data, p)
                    if first & 0x8000:
                        second, = struct.unpack_from("<H", data, p + 2)
                        ln = ((first & 0x7FFF) << 16) | second
                        p2 = p + 4
                    else:
                        ln = first
                        p2 = p + 2
                    raw = data[p2:p2 + ln * 2]
                    self.strings.append(raw.decode("utf-16-le", "replace"))
            except Exception:
                self.strings.append("")
    def get(self, i):
        if i is None or i < 0 or i >= len(self.strings):
            return None
        return self.strings[i]

def _res_value(pool, vtype, data_val, raw_idx):
    if raw_idx is not None and raw_idx != 0xFFFFFFFF:
        s = pool.get(raw_idx)
        if s is not None:
            return s
    if vtype == 0x03:      # STRING
        return pool.get(data_val)
    if vtype == 0x12:      # BOOLEAN
        return bool(data_val)
    if vtype in (0x10, 0x11):
        return data_val
    if vtype == 0x01:
        return "@ref/0x%08x" % data_val
    if vtype == 0x02:
        return "?attr/0x%08x" % data_val
    if vtype == 0x1C:
        return "#%08x" % data_val
    if vtype == 0x04:
        return struct.unpack("<f", struct.pack("<I", data_val))[0]
    return data_val

def parse_axml(data):
    """Return (elements, strings). elements: list of dicts {name, attrs, depth}."""
    if len(data) < 8 or struct.unpack_from("<I", data, 0)[0] != 0x00080003:
        return [], []
    pool = None
    elements = []
    depth = 0
    off = 8
    while off + 8 <= len(data):
        ctype, hsize, size = struct.unpack_from("<HHI", data, off)
        if size == 0:
            break
        if ctype == 0x0001 and pool is None:
            pool = StringPool(data, off)
        elif ctype == 0x0102:  # START_ELEMENT (0x0100/0x0101 = start/end namespace)
            # header(8) line(4) comment(4) ns(4) name(4) attrStart(2) attrSize(2)
            # attrCount(2) idIdx(2) classIdx(2) styleIdx(2)
            ns, name_idx = struct.unpack_from("<II", data, off + 16)
            attr_start, attr_size, attr_count = struct.unpack_from("<HHH", data, off + 24)
            attrs = {}
            attr_list = []
            aoff = off + 16 + attr_start
            for i in range(attr_count):
                ans, aname, araw = struct.unpack_from("<III", data, aoff + i * attr_size)
                _sz, _res0, vtype, vdata = struct.unpack_from("<HBBI", data, aoff + i * attr_size + 12)
                val = _res_value(pool, vtype, vdata, araw if araw != 0xFFFFFFFF else None)
                an = pool.get(aname) if pool else str(aname)
                ns_s = pool.get(ans) if pool and ans != 0xFFFFFFFF else None
                key = ("%s:%s" % (ns_s, an)) if ns_s else an
                attrs[key] = val
                attr_list.append((key, val))
            elements.append({"name": pool.get(name_idx) if pool else str(name_idx),
                             "attrs": attrs, "attr_list": attr_list, "depth": depth})
            depth += 1
        elif ctype == 0x0103:  # END_ELEMENT
            depth = max(0, depth - 1)
        off += size
    return elements, (pool.strings if pool else [])

def manifest_summary(data):
    elements, strings = parse_axml(data)
    out = {"_parsed": bool(elements), "elements": []}
    if not elements:
        out["_error"] = "AndroidManifest.xml is not binary AXML (plain XML?) or empty"
        return out
    for el in elements:
        out["elements"].append({"tag": el["name"], "attrs": el["attrs"]})
    def _local(attrs):
        # keys are "http://schemas.android.com/apk/res/android:name" -> "name"
        return {k.rsplit(":", 1)[-1]: v for k, v in attrs.items()}

    root = _local(elements[0]["attrs"]) if elements else {}
    out["package"] = root.get("package")
    out["versionCode"] = root.get("versionCode")
    out["versionName"] = root.get("versionName")
    out["compileSdkVersion"] = root.get("compileSdkVersion")
    out["platformBuildVersionName"] = root.get("platformBuildVersionName")

    def find(tag):
        return [_local(e["attrs"]) for e in elements if e["name"] == tag]

    out["uses-sdk"] = find("uses-sdk")
    out["permissions"] = sorted({a.get("name") for a in find("uses-permission") if a.get("name")})
    out["queries_packages"] = sorted({a.get("name") for a in find("package") if a.get("name")})
    comps = {}
    for tag in ("activity", "activity-alias", "service", "receiver", "provider"):
        comps[tag] = [a for a in find(tag)]
    out["components"] = comps
    apps = find("application")
    out["application"] = apps[0] if apps else {}
    # launcher: activity whose intent-filter has MAIN + LAUNCHER
    launcher = []
    cur = None
    seen_main = False
    for el in elements:
        attrs = _local(el["attrs"])
        if el["name"] in ("activity", "activity-alias"):
            cur = attrs.get("name")
            seen_main = False
        elif el["name"] == "action" and attrs.get("name") == "android.intent.action.MAIN":
            seen_main = True
        elif el["name"] == "category" and attrs.get("name") == "android.intent.category.LAUNCHER" and cur and seen_main:
            launcher.append(cur)
    out["launcher_activities"] = launcher
    return out

# ----------------------------------------------------------------- DEX ----

def dex_strings(data, limit=200000):
    if len(data) < 64 or not data.startswith(b"dex\n"):
        return {"magic": data[:8].decode("ascii", "replace") if data else "", "strings": []}
    size, hdr = struct.unpack_from("<II", data, 32)
    s_count, s_off = struct.unpack_from("<II", data, 56)
    strings = []
    for i in range(min(s_count, limit)):
        try:
            (soff,) = struct.unpack_from("<I", data, s_off + i * 4)
            _, p = _uleb(data, soff)
            end = data.index(b"\x00", p)
            strings.append(data[p:end].decode("utf-8", "replace"))
        except Exception:
            strings.append("")
    return {"file_size": size, "header_size": hdr, "string_count": s_count, "strings": strings}

INTERESTING_RE = re.compile(r"(https?://|wss?://|api[/._]|token|secret|password|localhost|127\.0\.0\.1|"
                            r"firebase|supabase|amplitude|adjust|appsflyer|sentry|mixpanel|metrica|yandex)", re.I)

def interesting_strings(strings, cap=300):
    hits = [s for s in strings if INTERESTING_RE.search(s)]
    return hits[:cap]

# -------------------------------------------------------------- signing ----

def signing_info(raw, names):
    info = {"meta_inf": sorted(n for n in names if n.startswith("META-INF/")),
            "has_manifest_mf": "META-INF/MANIFEST.MF" in names}
    # APK Signing Block sits right before the Central Directory; find its magic.
    magic = b"APK Sig Block 42"
    idx = raw.rfind(magic)
    info["v2_block_magic_found"] = idx != -1
    if idx != -1 and idx >= 8:
        (sz,) = struct.unpack_from("<Q", raw, idx - 8)
        info["signing_block_size"] = sz
    return info

# ----------------------------------------------------------------- main ----

def inspect(path, extract=None):
    report = {"file": os.path.basename(path), "size_bytes": os.path.getsize(path)}
    with open(path, "rb") as f:
        raw = f.read()
    report["sha256"] = hashlib.sha256(raw).hexdigest()

    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        report["entry_count"] = len(names)
        by_top = Counter(n.split("/")[0] for n in names)
        report["by_top_level"] = dict(by_top)
        report["entries"] = [{"name": i.filename, "size": i.file_size,
                              "compressed": i.compress_size, "method": i.compress_type}
                             for i in infos]
        dex_names = sorted(n for n in names if re.fullmatch(r"classes\d*\.dex", n))
        report["dex_files"] = dex_names
        report["native_libs"] = {}
        for n in names:
            m = re.match(r"lib/([^/]+)/([^/]+\.so)$", n)
            if m:
                report["native_libs"].setdefault(m.group(1), []).append(m.group(2))
        report["has_resources_arsc"] = "resources.arsc" in names
        report["res_count"] = sum(1 for n in names if n.startswith("res/"))
        report["assets"] = [n for n in names if n.startswith("assets/")][:200]

        if "AndroidManifest.xml" in names:
            report["manifest"] = manifest_summary(z.read("AndroidManifest.xml"))
        else:
            report["manifest"] = {"_error": "no AndroidManifest.xml"}

        dex_report = {}
        all_strings = []
        for dn in dex_names:
            d = dex_strings(z.read(dn))
            strs = d.pop("strings", [])
            all_strings.extend(strs)
            d["interesting_strings"] = interesting_strings(strs)
            d["sample_strings"] = strs[:30]
            dex_report[dn] = d
        report["dex"] = dex_report
        report["all_interesting_strings"] = interesting_strings(all_strings)
        report["top_string_prefixes"] = dict(
            Counter(s.split("/")[0] for s in all_strings if "/" in s).most_common(20))

        report["signing"] = signing_info(raw, names)

        if extract:
            z.extractall(extract)
            report["extracted_to"] = extract
    return report

def to_markdown(r):
    lines = ["# APK report: `%s`" % r["file"], "",
             "- size: %s bytes" % r["size_bytes"],
             "- sha256: `%s`" % r["sha256"],
             "- entries: %s" % r.get("entry_count"),
             "- dex: %s" % ", ".join(r.get("dex_files") or []) or "- dex: (none)", ""]
    m = r.get("manifest") or {}
    if m.get("_parsed"):
        lines += ["## Manifest", "",
                  "- package: `%s`" % m.get("package"),
                  "- versionCode: %s  versionName: %s" % (m.get("versionCode"), m.get("versionName")),
                  "- uses-sdk: %s" % m.get("uses-sdk"),
                  "- launcher: %s" % m.get("launcher_activities"),
                  "- application attrs: %s" % m.get("application"), "",
                  "### Permissions (%d)" % len(m.get("permissions") or [])]
        lines += ["- `%s`" % p for p in (m.get("permissions") or [])]
        lines.append("")
        for tag, comps in (m.get("components") or {}).items():
            if comps:
                lines.append("### %s (%d)" % (tag, len(comps)))
                lines += ["- `%s`" % c.get("name") for c in comps]
                lines.append("")
    else:
        lines += ["## Manifest", "", "%s" % m.get("_error"), ""]
    lines += ["## Native libs", ""]
    if r.get("native_libs"):
        for abi, libs in r["native_libs"].items():
            lines.append("- **%s**: %s" % (abi, ", ".join(libs)))
    else:
        lines.append("- (none)")
    lines += ["", "## Signing", "", "```json", json.dumps(r.get("signing"), indent=2), "```", "",
              "## Interesting strings (urls / api / secrets hints)", ""]
    hits = r.get("all_interesting_strings") or []
    lines += ["- `%s`" % s for s in hits[:200]] or ["- (none found)"]
    lines += ["", "## Top-level layout", "", "```", json.dumps(r.get("by_top_level"), indent=2), "```"]
    return "\n".join(lines) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser(description="Inspect an APK without Java/apktool.")
    ap.add_argument("apk")
    ap.add_argument("--json", dest="json_path")
    ap.add_argument("--md", dest="md_path")
    ap.add_argument("--extract", dest="extract")
    args = ap.parse_args(argv)
    if not zipfile.is_zipfile(args.apk):
        print("ERROR: %s is not a ZIP/APK file" % args.apk, file=sys.stderr)
        return 2
    report = inspect(args.apk, extract=args.extract)
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    md = to_markdown(report)
    if args.md_path:
        with open(args.md_path, "w", encoding="utf-8") as f:
            f.write(md)
    print(md)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
