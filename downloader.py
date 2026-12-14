

import os
import time

import requests
from PyQt5.QtCore import QThread, pyqtSignal

from .mirrors import USER_AGENT
from .url_tool import filename_from_response

CHUNK = 128 * 1024


class DownloadWorker(QThread):
    progress = pyqtSignal(int, int, float)   # 已下载、总大小、瞬时速度
    stage = pyqtSignal(str)
    finished_ok = pyqtSignal(str)            # 落地路径
    finished_error = pyqtSignal(str)
    canceled = pyqtSignal()

    def __init__(self, url, save_dir, file_name=None, resume=True, parent=None):
        super().__init__(parent)
        self.url = url
        self.save_dir = save_dir
        self.file_name = file_name
        self.resume = resume
        self._stop = False
        self._last_emit = 0.0
        self._window_bytes = 0
        self._window_start = time.perf_counter()

    def cancel(self):
        self._stop = True

    def _resolve_name(self, resp):
        name = self.file_name or filename_from_response(self.url, resp.headers.get("Content-Disposition", ""))
        name = (name or "download").strip().replace("\\", "_").replace("/", "_")
        if len(name) > 180:
            name = name[-180:]
        return name

    def run(self):
        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT})
        part_path = ""
        resp = None
        try:
            os.makedirs(self.save_dir, exist_ok=True)
            self.stage.emit("正在连接镜像…")
            resp = session.get(
                self.url,
                stream=True,
                allow_redirects=True,
                timeout=(10, 30),
            )
            status = resp.status_code
            if status >= 400:
                raise IOError("镜像返回 HTTP %d，换一个镜像再试" % status)

            name = self._resolve_name(resp)
            final_path = os.path.join(self.save_dir, name)
            part_path = final_path + ".part"
            offset = 0

            if self.resume and os.path.exists(part_path):
                try:
                    offset = os.path.getsize(part_path)
                except OSError:
                    offset = 0
            if offset > 0 and status != 206:
                offset = 0

            content_len = int(resp.headers.get("Content-Length") or 0)
            total = (offset + content_len) if content_len else 0

            mode = "ab" if offset else "wb"
            if offset == 0 and os.path.exists(part_path):
                try:
                    os.remove(part_path)
                except OSError:
                    pass

            self.stage.emit("正在下载 %s" % name)
            done = offset
            self._window_bytes = 0
            self._window_start = time.perf_counter()
            self._emit(done, total)

            with open(part_path, mode) as handle:
                try:
                    for chunk in resp.iter_content(CHUNK):
                        if self._stop:
                            raise _Canceled()
                        if not chunk:
                            continue
                        handle.write(chunk)
                        done += len(chunk)
                        self._window_bytes += len(chunk)
                        self._emit(done, total)
                finally:
                    handle.flush()
                    os.fsync(handle.fileno())

            if not self.total_check(total, done):
                raise IOError("文件不完整：%d / %d，可重新开始续传" % (done, total))

            os.replace(part_path, final_path)
            self.progress.emit(done, total or done, 0.0)
            self.stage.emit("下载完成")
            self.finished_ok.emit(final_path)

        except _Canceled:
            self.stage.emit("已取消，可重新开始续传")
            self.canceled.emit()
        except Exception as exc:  # noqa: BLE001
            message = str(exc) or exc.__class__.__name__
            if isinstance(exc, requests.exceptions.Timeout):
                message = "连接超时，换个镜像试试"
            elif isinstance(exc, requests.exceptions.SSLError):
                message = "TLS 证书校验失败"
            elif isinstance(exc, requests.exceptions.ConnectionError):
                message = "网络连接中断"
            elif isinstance(exc, PermissionError):
                message = "没有写入权限，换个目录"
            self.stage.emit("下载失败")
            self.finished_error.emit(message)
        finally:
            if resp is not None:
                resp.close()
            session.close()

    def total_check(self, total, done):
        if total and done < total:
            return False
        return True

    def _emit(self, done, total):
        now = time.perf_counter()
        if now - self._last_emit < 0.12 and done != total:
            return
        elapsed = max(now - self._window_start, 1e-4)
        speed = self._window_bytes / elapsed
        self._window_bytes = 0
        self._window_start = now
        self._last_emit = now
        self.progress.emit(done, total, speed)


class _Canceled(Exception):
    pass
