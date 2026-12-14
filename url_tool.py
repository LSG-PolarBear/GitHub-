

import os
import re
from urllib.parse import unquote, urlsplit

GITHUB_HOSTS = {
    "github.com",
    "www.github.com",
    "raw.githubusercontent.com",
    "codeload.github.com",
    "gist.github.com",
    "objects.githubusercontent.com",
}

_TRIM = " \t\r\n\"'“”‘’《》〈〉<>()（）[]【】{}，。；、,;"

_LINK_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:github\.com|raw\.githubusercontent\.com|"
    r"codeload\.github\.com|gist\.github\.com)/[^\s\"'<>（）()【】]+",
    re.I,
)


class LinkError(ValueError):
    """链接无法解析成可下载资源。"""


def clean_input(raw):
    """从任意粘贴文本里抽出一条能用的 URL。"""
    if not raw:
        raise LinkError("请输入 GitHub 链接")
    text = raw.strip()
    match = _LINK_RE.search(text)
    if match:
        url = match.group(0)
    else:
        token = re.search(r"[^\s\"'<>]+", text)
        if not token:
            raise LinkError("请输入 GitHub 链接")
        url = token.group(0)
    url = url.strip(_TRIM)
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    if not url.startswith(("http://", "https://")):
        raise LinkError("链接格式不正确")
    return url


def host_of(url):
    try:
        return urlsplit(url).netloc.lower()
    except ValueError:
        return ""


def is_github(url):
    return host_of(url) in GITHUB_HOSTS


def _segments(url):
    path = urlsplit(url).path
    return [s for s in path.split("/") if s]


def _safe_name(text):
    return re.sub(r"[\\/:*?\"<>|]", "_", text or "download")


def resolve_target(url):
    """把用户给的链接收敛成"真正要下载的文件地址"。

    返回 (目标地址, 提示文案, 建议文件名)
    """
    if not is_github(url):
        raise LinkError("只支持 github.com / raw.githubusercontent.com 链接")

    host = host_of(url).replace("www.", "")
    segs = _segments(url)
    query = urlsplit(url).query

    # raw 直链，原样使用
    if host == "raw.githubusercontent.com" and segs:
        name = segs[-1]
        return url, "已识别为 raw 文件直链", _safe_name(name)

    if len(segs) < 2:
        raise LinkError("链接需要包含 用户名/仓库名，例如 https://github.com/user/repo")

    owner, repo = segs[0], segs[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    if len(segs) == 2:
        target = "https://github.com/%s/%s/archive/HEAD.zip" % (owner, repo)
        return target, "仓库首页 → 自动转为默认分支源码包", _safe_name("%s-HEAD.zip" % repo)

    action = segs[2]

    if action in ("blob", "raw") and len(segs) >= 5:
        branch = segs[3]
        path = "/".join(segs[4:])
        target = "https://raw.githubusercontent.com/%s/%s/%s/%s" % (owner, repo, branch, path)
        return target, "文件预览页 → 自动转为 raw 直链", _safe_name(segs[-1])

    if action == "tree" and len(segs) >= 4:
        branch = segs[3]
        target = "https://github.com/%s/%s/archive/refs/heads/%s.zip" % (owner, repo, branch)
        return target, "目录页 → 自动转为该分支源码包", _safe_name("%s-%s.zip" % (repo, branch))

    if action == "archive" and len(segs) >= 5:
        # github.com/o/r/archive/refs/heads/main.zip
        name = segs[-1]
        return url, "已识别为源码包直链", _safe_name(name)

    if action in ("releases", "download") and len(segs) >= 6:
        return url, "已识别为 Release 资源直链", _safe_name(segs[-1])

    if action in ("releases", "download"):
        raise LinkError("这是 Release 页面，请点进具体文件，复制它的下载链接")

    if action in ("issues", "pulls", "wiki", "discussions", "actions", "settings", "tags"):
        raise LinkError("这是仓库页面，不是可下载资源")

    # 其余情况按原样尝试
    name = segs[-1] if segs[-1] else repo
    if query and "filename=" in query:
        hit = re.search(r"filename=([^&]+)", query)
        if hit:
            name = hit.group(1)
    return url, "按原始链接下载", _safe_name(name)


def filename_from_response(url, content_disposition=""):
    """优先用响应头里的文件名，其次用 URL 末段。"""
    if content_disposition:
        star = re.search(r"filename\*=UTF-8''([^;]+)", content_disposition, re.I)
        if star:
            return _safe_name(unquote(star.group(1).strip()))
        plain = re.search(r"filename=\"?([^\";]+)\"?", content_disposition, re.I)
        if plain:
            name = plain.group(1).strip()
            try:
                name = name.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
            return _safe_name(name)
    segs = _segments(url)
    name = unquote(segs[-1]) if segs else ""
    if not name:
        name = "download"
    return _safe_name(name)


def default_download_dir():
    for candidate in ("~/Downloads", "~/下载", "~/Desktop"):
        path = os.path.expanduser(candidate)
        if os.path.isdir(path):
            return path
    return os.path.expanduser("~")


# ---------------------------------------------------------------- 镜像拼接


def mirror_supported(mirror, target):
    if mirror.get("kind") == "prefix":
        return True
    if mirror.get("kind") == "host":
        return host_of(target).replace("www.", "") == "github.com"
    if mirror.get("kind") == "raw_host":
        return host_of(target) == "raw.githubusercontent.com"
    return False


def apply_mirror(mirror, target):
    """返回经过该镜像包装后的真实下载地址。"""
    kind = mirror.get("kind")
    if kind == "prefix":
        return mirror["base"].rstrip("/") + "/" + target
    if kind == "host":
        parts = urlsplit(target)
        return "https://%s%s" % (mirror["base"].strip("/"), parts.path or "/")
    if kind == "raw_host":
        parts = urlsplit(target)
        return "https://%s%s" % (mirror["base"].strip("/"), parts.path or "/")
    raise LinkError("未知镜像类型")
