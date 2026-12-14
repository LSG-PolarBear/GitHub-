# GitHub 加速下载器（PyQt5）

内置多条 GitHub 镜像，按你粘贴的链接实时测速，筛出能用的按速度排序，选一条再下载到指定位置。支持流式写入、断点续传、速度 / 进度 / 剩余时间显示。

界面为原生标准窗口（系统标题栏、系统拖拽缩放），左侧深色步骤导航、右侧卡片工作区，不依赖无边框/透明窗口，DPI 缩放与窗口管理全部交给系统。

## 目录结构（GUI 一个文件，主程序只负责装配）

```
GitHubAccelerator/
├── main.py                # 入口：装样式、起窗口，不含业务
├── requirements.txt
├── app/                   # 纯逻辑，不碰界面
│   ├── url_tool.py        # 链接清洗 / 页面转直链 / 镜像地址拼接
│   ├── mirrors.py         # 镜像清单 + 并行测速 + 内容校验
│   └── downloader.py      # 下载线程：流式写盘、.part 续传、速度统计
└── ui/
    └── main_window.py     # 唯一 GUI 文件：左侧步骤导航 + 右侧卡片区、镜像列表、进度条
```

想加 / 换镜像只改 `app/mirrors.py` 里的 `MIRRORS`，不用动界面。

## 运行

Windows（PowerShell，在解压后的目录里）：

```powershell
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python main.py
```

Linux / macOS：

```bash
python3 -m pip install -r requirements.txt
python3 main.py
```

打成单文件 exe：

```powershell
python -m pip install pyinstaller
pyinstaller -F -w --name GitHub加速器 main.py
```

## 功能细节

0. **镜像池**：内置 48 条（前缀代理 + raw 域名替换 + 域名替换），可在界面点「＋ 镜像」添加自己的前缀镜像，存在 `~/.github-accelerator/mirrors.json`。
1. **链接自动转换**
   - `github.com/用户/仓库` → 自动变成默认分支源码包 `archive/HEAD.zip`
   - 文件预览页 `/blob/...` → 自动变成 `raw.githubusercontent.com` 直链
   - `/tree/分支` → 该分支源码包；Release 直链、raw 直链原样使用
2. **并行测速**：12 线程同时打，每个镜像取 512KB 样本，记录首字节延迟与吞吐，按综合分排序，自动选中第一名。
3. **防假可用**：镜像返回自家首页 / Cloudflare 错误页时，用 Content-Type + 文件头（zip 的 `PK`、gz 的 `1f8b` 等）校验，直接判为不可用，不会出现在列表里。
4. **下载**：`.part` 临时文件 + Range 请求，中断或取消后再次下载会接着传；完成后原子重命名，失败可换镜像重试。

## 已知限制

- 镜像站点普遍只对大陆网络友好，海外或机房 IP 常返回 `503`，此时列表里可用条数会很少，属正常现象。
- 镜像存活状态变化很快，长期不用建议点一次「重新测速」；失效的直接从 `MIRRORS` 里删掉。
- 只代理 GitHub，Gitee / GitLab 等其它站点不支持。
