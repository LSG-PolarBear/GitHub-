GitHub 加速下载器 · 使用手册
一个 PyQt5 桌面工具：贴上 GitHub 链接 → 并行测速内置镜像池 → 选一个能用的镜像 → 选保存目录 → 断点续传下载。不用再开加速器。

一、安装
方式 A：安装包（推荐给同事）
双击 GitHubAccelerator-Setup-1.0.0.exe，按向导走完。

默认装到 C:\Program Files\GitHubAccelerator，需要管理员权限
可选创建桌面快捷方式、装完直接启动
卸载走「设置 → 应用」，会连 _internal 一起删干净
方式 B：绿色版
把 dist\GitHubAccelerator 整个文件夹拷走，双击里面的 GitHubAccelerator.exe 即可。整个文件夹必须一起拷，只拷 exe 会缺 Qt 运行库。

方式 C：源码运行
cd C:\Users\m1675\Desktop\git\GitHubAccelerator
python -m pip install -r requirements.txt
python main.py
二、三步使用
界面左侧是步骤条，右侧是三张卡片，一一对应。

第 1 步：贴链接
把链接粘进「01 资源链接」，点「开始转换」。以下四种写法都认：

你贴的	程序会转成
https://github.com/用户/仓库	该仓库默认分支的 zip
https://github.com/用户/仓库/tree/分支	该分支的 zip
https://github.com/用户/仓库/blob/分支/文件	对应的 raw 直链
https://github.com/用户/仓库/releases/download/…	原样拼镜像
转换完会自动开始测速，不用再点按钮。

第 2 步：选镜像
测速会同时打 24 个线程，超时 3 秒连接 / 6 秒读取，48 条池子一般 10～15 秒出结果。

「可用 17 / 46」：46 是本次参与测速的条数，17 是真正能出文件的
列表按综合分排序，第一名自动选中，也可直接点别的行
每条右边显示实测速度和延迟；显示「小文件」表示该镜像样本太小，速度不可信
失败的行不会出现在列表里；一个都没有时会提示「没测通」，点「重新测速」重试
防假可用：程序会校验返回的内容类型和文件头魔数（PK、1f8b、MZ…）。镜像把自家首页当文件返回的，会被判为「返回的是网页，不是文件」并踢掉。

第 3 步：保存并下载
「浏览」选目录，或直接改输入框
点「开始下载」
下载中显示百分比、已下 / 总量、实时速度、剩余时间
想停就点「取消」
断点续传：中途取消或断网，会在目标目录留一个 .part 文件；下次对同一个链接再点下载，会用 Range 从断点接着传，传完自动改名成正式文件名。

三、镜像池维护
镜像池不在代码里硬编码，是一个纯文本文件，随时可改、随时可换。

打开
左侧栏「镜像池」区块 →「打开镜像池文件」，用记事本打开：

C:\Users\m1675\.github-accelerator\mirrors.txt
文件不存在时，第一次点按钮会自动按内置清单生成。

语法
一行一条，只支持三种写法：

前置    https://ghfast.top/        原链接接在这个地址后面
域名    kkgithub.com              把 github.com 换成这个域名
raw域名 raw.ghproxy.cn            把 raw.githubusercontent.com 换成这个域名

# 这一行是注释，空行忽略
补充规则：

只写一个域名（不带 前置），会被当成 前置 https://域名/
重复的域名自动去重
失效的条目留着不影响运行，测速会自动跳过
改完保存，回到程序点「重新测速」立刻生效
加一条镜像
左侧「＋ 添加一条前缀镜像」→ 粘贴域名或完整前缀 → 确定。会追加到池文件并自动重测。

目录位置速查
东西	路径
镜像池	C:\Users\m1675\.github-accelerator\mirrors.txt
默认下载目录	系统「下载」文件夹
四、常见问题
Q：点「打开镜像池文件」没反应？ 用记事本直接打开上面的路径。程序是用独立进程拉记事本，不依赖文件关联。

Q：一个可用镜像都没有？ 先确认网络能通 GitHub（浏览器打开 https://github.com）。企业网/校园网常把代理域名一起墙掉，把你自己搭的或朋友给的域名按语法加进池里再测。

Q：测速很慢？ 池子越大越慢。把明显失效的条目删掉，或临时注释掉，只留 20 条左右测速最快。

Q：下载到 99% 卡住？ 点取消，再点下载，会从断点续传，通常一次就补完。

Q：报「文件内容校验失败」？ 镜像返回的东西和你要的文件类型对不上（常见于镜像缓存污染）。换下一条镜像。

Q：exe 双击闪退？ 用调试版跑一遍看报错：

pyinstaller -D --clean -y --name GitHubAccelerator_Debug --icon=321.ico main.py
.\dist\GitHubAccelerator_Debug\GitHubAccelerator_Debug.exe
五、自行打包
多文件版（启动快，推荐分发）
cd C:\Users\m1675\Desktop\git
Remove-Item -Recurse -Force build,dist,GitHubAccelerator.spec -ErrorAction SilentlyContinue
pyinstaller -D -w --clean -y --name GitHubAccelerator --icon=321.ico main.py
产物：dist\GitHubAccelerator\GitHubAccelerator.exe + _internal

单文件版（方便传，启动慢 2～3 秒）
pyinstaller -F -w --clean -y --name GitHubAccelerator --icon=321.ico main.py
打成安装包
installer.iss 必须放在 C:\Users\m1675\Desktop\git\ 根目录（它用相对路径找 dist\GitHubAccelerator 和 321.ico）：

cd C:\Users\m1675\Desktop\git
& "D:\网络逆向分析工具集\innosetup-6.7.3\Inno Setup 6\ISCC.exe" .\installer.iss
产物：dist\setup\GitHubAccelerator-Setup-1.0.0.exe

.iss 含中文时必须以 UTF-8 带 BOM 保存，否则安装向导里中文变乱码。

六、目录结构
GitHubAccelerator/
├── main.py              入口：高 DPI、样式表、图标、启动窗口
├── app/
│   ├── url_tool.py      链接归一化、拼镜像、识别文件名
│   ├── mirrors.py       镜像池读写、测速、内容校验
│   └── downloader.py    下载线程、.part 续传、进度信号
├── ui/
│   └── main_window.py   唯一 GUI：侧栏 + 三卡片 + QSS
├── requirements.txt     PyQt5、requests
├── installer.iss        Inno Setup 脚本
└── README.md
设计约定：GUI 一个 py，主程序负责调度，每个模块一个 py，不把配置拆成一堆文件。

七、内置镜像池说明
出厂 48 条，全部来自公开社区清单（mirror-cn 等）并逐个做过 DNS + 真实取字节验证：

16 条可直接下载
约 30 条是真实服务，但从境外 IP 测会被 upstream 拦截（返回 503/403/429），国内网络下通常可用
3 条是域名替换型（kkgithub.com、bgithub.xyz、githubfast.com）
2 条 raw 专用
已被排除的域名记在池文件末尾的注释区（DNS 已失效、返回网页不是代理两类），需要时取消注释即可重新参与测速。
