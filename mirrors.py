

import os
import time
from urllib.parse import urlsplit

import requests

from .url_tool import apply_mirror, mirror_supported

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


POOL_FILE = os.path.expanduser(os.path.join("~", ".github-accelerator", "mirrors.txt"))

POOL_HEADER = """# GitHub 加速镜像池
# ─────────────────────────────────────────────────────────
# 一行一条，只支持三种写法：
#   前置    https://ghproxy.net/     原链接接在这个地址后面
#   域名    kkgithub.com            把 github.com 换成这个域名
#   raw域名 raw.ghproxy.cn          把 raw.githubusercontent.com 换成这个域名
#
# 也可以只写一个域名，会当成「前置 https://域名/」。
# # 开头是注释，空行忽略。
# 改完保存，回到程序点「重新测速」就生效；失效的留着也不影响，测速会自动跳过。
# ─────────────────────────────────────────────────────────
"""

DEFAULT_POOL = [
    ("prefix", "https://gh-proxy.com/"),
    ("prefix", "https://ghfast.top/"),
    ("prefix", "https://github-proxy.lixxing.top/"),
    ("prefix", "https://ghm.078465.xyz/"),
    ("prefix", "https://tvv.tw/"),
    ("prefix", "https://gitproxy.127731.xyz/"),
    ("prefix", "https://gh.dpik.top/"),
    ("prefix", "https://github.boki.moe/"),
    ("prefix", "https://gh.monlor.com/"),
    ("prefix", "https://fastgit.cc/"),
    ("prefix", "https://github.ednovas.xyz/"),
    ("prefix", "https://gh.chjina.com/"),
    ("prefix", "https://cdn.crashmc.com/"),
    ("prefix", "https://ghproxy.monkeyray.net/"),
    ("prefix", "https://gh.sixyin.com/"),
    ("prefix", "https://gh.301.ee/"),
    ("prefix", "https://ghproxy.net/"),
    ("prefix", "https://mirror.ghproxy.com/"),
    ("prefix", "https://github.moeyy.xyz/"),
    ("prefix", "https://gh.llkk.cc/"),
    ("prefix", "https://git.yylx.win/"),
    ("prefix", "https://gh.h233.eu.org/"),
    ("prefix", "https://down.sciproxy.com/"),
    ("prefix", "https://github.wuzhij.com/"),
    ("prefix", "https://github.limoruirui.com/"),
    ("prefix", "https://dgithub.xyz/"),
    ("prefix", "https://gh-proxy.ygxz.in/"),
    ("prefix", "https://gh.nxnow.top/"),
    ("prefix", "https://ghgo.xyz/"),
    ("prefix", "https://ghp.ml1.one/"),
    ("prefix", "https://gh.api.99988866.xyz/"),
    ("prefix", "https://gh.cooluc.com/"),
    ("prefix", "https://ghproxy.com/"),
    ("prefix", "https://ghfile.geekertao.top/"),
    ("prefix", "https://github.dpik.top/"),
    ("prefix", "https://gh.ddlc.top/"),
    ("prefix", "https://ghp.keleyaa.com/"),
    ("prefix", "https://gitproxy.mrhjx.cn/"),
    ("prefix", "https://ghproxy.cxkpro.top/"),
    ("prefix", "https://gh.idayer.com/"),
    ("prefix", "https://ghproxy.homeboyc.cn/"),
    ("prefix", "https://gh.zwy.one/"),
    ("prefix", "https://ghpxy.hwinzniej.top/"),
    ("host", "kkgithub.com"),
    ("host", "bgithub.xyz"),
    ("host", "githubfast.com"),
    ("raw", "raw.ghproxy.cn"),
    ("raw", "raw.kgithub.com"),
]

# 已确认失效 / 不是代理（留档，想复活就取消注释再测）
DEAD_POOL_NOTE = """# ┄┄ 以下为实测失效记录，留着方便以后回查（不影响运行） ┄┄
# 域名解析不出来：ghproxy.cc hub.gitmirror.com github.tbedu.top github.whrstudio.top
#   github.proxy.class3.fun j.1win.ggff.net gp-us.fyan.top github.acmsz.top github.cmsz.dpdns.org
#   ghproxy.fangkuai.fun github.3x25.com ghdd.862510.xyz gh.jasonzeng.dev gh-proxy.linioi.com
#   firewall.lxstd.org mirrors.chenby.cn gh.xxooo.cf ghproxy.xiaopa.cc api-gh.muran.eu.org
#   raw.ihtw.moe gh.xx9527.cn gh.944446.xyz
# 返回网页不是文件：gh-proxy.net ghproxy.cn ghproxy.cfd gh.zwnes.xyz doget.nocsdn.com
#   m.bdnb.cn toolwa.com gitproxy.click ghps.cc
# ┄┄ 想加自己的：往下另起一行写「前置 https://域名/」即可 ┄┄"""


def _normalize(kind, value):
    value = (value or "").strip()
    if not value:
        return None
    if kind == "prefix":
        if not value.startswith(("http://", "https://")):
            value = "https://" + value.strip("/") + "/"
        base = value.rstrip("/") + "/"
        host = urlsplit(base).netloc
        if not host:
            return None
        return {"name": host, "kind": "prefix", "base": base, "note": "前缀代理"}
    host = value.replace("https://", "").replace("http://", "").strip("/")
    if not host or "/" in host:
        return None
    if kind == "raw":
        return {"name": host, "kind": "raw_host", "base": host, "note": "raw 域名替换"}
    return {"name": host, "kind": "host", "base": host, "note": "域名替换"}


def parse_pool(text):
    mirrors = []
    seen = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace("\t", " ").split(None, 1)
        keyword = parts[0].lower()
        if keyword in ("前置", "prefix") and len(parts) == 2:
            item = _normalize("prefix", parts[1])
        elif keyword in ("域名", "host") and len(parts) == 2:
            item = _normalize("host", parts[1])
        elif keyword in ("raw域名", "raw") and len(parts) == 2:
            item = _normalize("raw", parts[1])
        else:
            item = _normalize("prefix", line)
        if not item:
            continue
        key = (item["kind"], item["base"])
        if key in seen:
            continue
        seen.add(key)
        mirrors.append(item)
    return mirrors


def pool_file():
    """确保池文件存在，返回路径。"""
    directory = os.path.dirname(POOL_FILE)
    if not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)
    if not os.path.isfile(POOL_FILE):
        lines = [POOL_HEADER]
        lines.extend(_render_line(item) for item in DEFAULT_POOL)
        lines.append(DEAD_POOL_NOTE)
        with open(POOL_FILE, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return POOL_FILE


def _render_line(item):
    kind = item[0] if isinstance(item, tuple) else item["kind"]
    value = item[1] if isinstance(item, tuple) else item["base"]
    if kind == "prefix":
        return "前置    " + value
    if kind == "raw":
        return "raw域名 " + value
    return "域名    " + value


def load_pool():
    """读取池文件；文件不存在或为空时回落到内置清单。"""
    path = pool_file()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            mirrors = parse_pool(handle.read())
    except OSError:
        mirrors = []
    if not mirrors:
        mirrors = parse_pool("\n".join(_render_line(item) for item in DEFAULT_POOL))
    return mirrors


def append_to_pool(base):
    """把一条前缀镜像追加进池文件。"""
    item = _normalize("prefix", base)
    if not item:
        raise ValueError("请填写完整地址，例如 https://ghproxy.net/")
    path = pool_file()
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n" + _render_line(item) + "\n")
    return item


def all_mirrors():
    return load_pool()


_BINARY_EXT = {
    ".zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".jar": (b"PK",),
    ".whl": (b"PK",),
    ".apk": (b"PK",),
    ".ipa": (b"PK",),
    ".xpi": (b"PK",),
    ".mcaddon": (b"PK",),
    ".mcpack": (b"PK",),
    ".docx": (b"PK",),
    ".xlsx": (b"PK",),
    ".pptx": (b"PK",),
    ".gz": (b"\x1f\x8b",),
    ".tgz": (b"\x1f\x8b",),
    ".7z": (b"7z\xbc\xaf",),
    ".rar": (b"Rar!",),
    ".exe": (b"MZ",),
    ".dmg": (b"",),
}


def looks_like_payload(target_url, content_type, head):
    """防止镜像返回自家首页 / 错误页时被当成可用。"""
    ext = os.path.splitext(urlsplit(target_url).path)[1].lower()
    if content_type and "text/html" in content_type.lower() and ext not in (".html", ".htm", ".svg"):
        return False, "返回的是网页，不是文件"
    if head.startswith(b"<") and ext not in (".html", ".htm", ".svg"):
        return False, "返回的是网页，不是文件"
    magics = _BINARY_EXT.get(ext)
    if magics:
        for magic in magics:
            if not magic:
                return True, ""
            if head.startswith(magic):
                return True, ""
        return False, "文件内容校验失败，镜像可能不可用"
    return True, ""


MAX_READ = 512 * 1024
CONNECT_TIMEOUT = 3
READ_TIMEOUT = 6


def score_of(latency_ms, speed_bps, ok):
    if not ok:
        return 0.0
    return 100.0 + min(speed_bps / 1024.0, 20000.0) * 0.05 - min(latency_ms, 3000.0) * 0.6


def probe(mirror, target, timeout=None, read_limit=MAX_READ, cancel=None):
    """对单个镜像做一次真实取样：连得上、能出字节、有多快。"""
    result = {
        "name": mirror["name"],
        "note": mirror.get("note", ""),
        "kind": mirror.get("kind"),
        "ok": False,
        "latency": 0.0,
        "speed": 0.0,
        "size": 0,
        "status": 0,
        "error": "",
        "url": "",
    }

    if not mirror_supported(mirror, target):
        result["error"] = "不支持该链接类型"
        return result

    try:
        url = apply_mirror(mirror, target)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)
        return result

    result["url"] = url
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*"})
    started = time.perf_counter()
    first_byte = None
    received = 0

    try:
        resp = session.get(
            url,
            stream=True,
            allow_redirects=True,
            timeout=timeout or (CONNECT_TIMEOUT, READ_TIMEOUT),
            headers={"Range": "bytes=0-%d" % (read_limit - 1)},
        )
        result["status"] = resp.status_code
        if resp.status_code >= 400:
            result["error"] = "HTTP %d" % resp.status_code
            resp.close()
            return result

        stream = resp.iter_content(64 * 1024)
        head = b""
        for chunk in stream:
            if chunk:
                head = chunk[:64]
                break
        if not head:
            resp.close()
            result["error"] = "无数据返回"
            return result

        first_byte = time.perf_counter()
        good, reason = looks_like_payload(target, resp.headers.get("Content-Type", ""), head)
        if not good:
            resp.close()
            result["error"] = reason
            return result

        received = len(head)
        if received < read_limit:
            for chunk in stream:
                if cancel is not None and cancel():
                    raise RuntimeError("已取消")
                if not chunk:
                    continue
                received += len(chunk)
                if received >= read_limit:
                    break
                if time.perf_counter() - started > (READ_TIMEOUT + 4):
                    break

        resp.close()
    except Exception as exc:  # noqa: BLE001
        result["error"] = _short_error(exc)
        return result
    finally:
        session.close()

    if received <= 0:
        result["error"] = "无数据返回"
        return result

    end = time.perf_counter()
    latency = ((first_byte or end) - started) * 1000.0
    elapsed = max(end - (first_byte or end), 1e-4)
    speed = received / elapsed

    result.update(
        {
            "ok": True,
            "reliable": received >= 128 * 1024,
            "latency": latency,
            "speed": speed,
            "size": received,
            "score": score_of(latency, speed, True),
        }
    )
    return result


def _short_error(exc):
    text = str(exc)
    lowered = text.lower()
    if "timed out" in lowered or "timeout" in lowered:
        return "连接超时"
    if "ssl" in lowered:
        return "TLS 握手失败"
    if "name or service not known" in lowered or "nodename" in lowered or "getaddrinfo" in lowered:
        return "域名无法解析"
    if "connection" in lowered:
        return "连接被拒绝"
    return text[:60]


def human_speed(bytes_per_sec):
    value = float(bytes_per_sec or 0)
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if value < 1024 or unit == "GB/s":
            if unit == "B/s":
                return "%d %s" % (int(value), unit)
            return "%.1f %s" % (value, unit)
        value /= 1024.0
    return "0 B/s"


def human_size(size):
    value = float(size or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return "%d %s" % (int(value), unit)
            return "%.1f %s" % (value, unit)
        value /= 1024.0
    return "0 B"
