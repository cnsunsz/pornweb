# Changelog

## [v2.1.35] - 2026-12-31

### 修复与性能优化
- **修复首次进入海报墙卡骨架屏 / 需刷新才加载的问题**（`MediaCard.vue`）：
  - 移除 `<img loading="lazy">` 上的 `v-show="loaded && !err"`（`display: none` 会导致 Chromium 懒加载观察器无法触发视口相交，从而不发起请求或卡死在骨架屏）；改为始终保留布局盒子并通过 `opacity` 平滑淡入，同时补充 `img.complete` 挂载/变更检查与首屏卡片 `eager` 优先加载。
- **消除首页瀑布流阻塞与重复请求**（`Home.vue`）：
  - 将主海报墙 `loadMedia()` 改为与分类/筛选/继续观看并行发起，默认首页直接复用已拉取结果渲染「最新加入」横条，省去 1 次冗余 `/api/media/list` 请求。
- **消除冷缓存并发生成海报临时文件竞争**（`services/artwork_cache.py`）：
  - 为本地/远程缩略图构建加入按 key 去重的单飞锁（`asyncio.Lock`），并在原子写临时文件名中加入线程 ID 与随机串，避免单进程 Uvicorn 多线程并发首次拉取同一海报时互相覆盖报错。

## [v2.1.34] - 2026-12-31

### 新增
- **媒体库可视化目录选择器**：
  - 后端新增管理员专用接口 `GET /api/libraries/browse`，自动识别快捷存储根目录（Cloudflare R2 `/media-r2`、腾讯云 COS `/media-cos`、123 网盘 `/media`、`MEDIA_ROOT`、`/mnt`、`/` 等），支持逐级浏览子目录并实时统计当前目录视频数量；
  - Web 端媒体库新增表单增加「选择目录」弹窗，支持一键切换存储入口、向上返回、点击进入子目录、自动回填默认库名，同时保留手动输入路径能力。
- **双色外观模式与多主题/自定义强调色引擎**（`composables/useTheme.js`）：
  - 支持 **浅色 / 深色 / 跟随系统** 模式随时切换（顶部栏快捷日/夜按钮 + 主题快捷浮层 + 设置页「外观与主题」完整面板），并通过内联首屏脚本避免刷新闪屏；
  - 内置 8 套双模式精调主题（琥珀曜石、晴空蔚蓝、拿铁薰衣草 Catppuccin、极地冰川 Nord、东京夜霓 Tokyo Night、玫瑰松韵 Rosé Pine、静谧森绿 Everforest、樱花绯韵）；
  - 支持 8 款快捷强调色板 + 原生取色器自定义任意颜色，自动计算按钮文字高对比度（WCAG）并同步驱动全部 Element Plus 语义色变量。

### 优化
- **全局现代毛玻璃圆角视觉升级**：重构全局样式、顶部导航栏、卡片、弹窗、详情页、演员页、登录/注册页与设置页，采用通透磨砂质感、柔和圆角、胶囊筛选与轻量弹性动效，并全面适配浅色/深色双模式。

## [v2.1.33] - 2026-12-31

### 新增
- **腾讯云 COS 302 签名直链播放**（`services/r2_direct.py`）：
  - 扩展纯 Python AWS SigV4 预签名模块同时支持 **Cloudflare R2**（`/media-r2`）与 **腾讯云 COS**（`/media-cos`，虚拟主机样式域名 `https://<bucket>.cos.<region>.myqcloud.com`）
  - 响应头 `X-PornWeb-Direct` 标识实际直链源（`r2` / `cos`），可在 `.env` 中通过 `COS_DIRECT_ENABLED` 随时开关

## [v2.1.32] - 2026-12-31

### 修复
- **移除媒体库后主页仍显示旧片（后台扫描“复活”已删库）**：
  - 删除媒体库前先清理 `library_watcher` 待触发防抖队列并取消该库正在运行的后台扫描线程；
  - `scan_runner` / `scanner` 在开始及扫描各阶段实时校验媒体库是否仍存在，一旦被移除立即中止，不再将已删库条目重新写入数据库；
  - `delete_media_by_folder` 改用严格路径前缀匹配（同时校验 `folder` 与 `file_path`），并同步清理关联的 `playback_progress`、`user_library_access`、`scan_jobs` 与本地海报缓存；
  - 优化 `/api/media/folders` 按媒体库 ACL 过滤及按列查询，管理端删除库后同步刷新列表与分类标签。

## [v2.1.31] - 2026-12-31

### 新增
- **Cloudflare R2 302 签名直链播放**（`services/r2_direct.py`）：
  - 纯 Python 标准库实现 AWS SigV4 Presigned URL（零 `boto3` 依赖，不增加 1C1G 内存开销）
  - 凡位于 `R2_MOUNT_PREFIX`（默认 `/media-r2`）下的视频，在 `/api/media/stream/{id}` 完成 JWT + VIP + ACL 校验后直接返回 `302 Redirect` 跳转到 R2 私有桶 2 小时限时直链，零中转带宽、支持 Range 拖进度条，Web 与 Android 端无缝兼容
  - 与现有 `/media`（123网盘 rclone）完全共存，互不影响

## [v2.1.30] - 2026-12-29

### 修复
- **背景图与字幕接口 500 崩溃**：修复 `get_fanart`、`list_subtitles`、`get_subtitle_status`、`get_subtitle_track` 中 `assert_media_library_access` 在查询 `item` 之前调用导致的 `UnboundLocalError`
- **媒体库 ACL 校验补全**：为 `get_poster`、`stream_media`、`stream_media_web` 补齐 `assert_media_library_access` 权限校验

### 性能优化（适配 1C1G + rclone）
- **本地 SSD 持久化 WebP 缩略图缓存**（`services/artwork_cache.py`）：海报（≤600px）、背景图（≤1280px）、演员头像（≤360px）首次拉取后自动转 WebP 缓存到 `data/artwork_cache/`，响应带 `ETag` 与 `Cache-Control: private, max-age=86400`（支持 `304 Not Modified`），消除首页刷图对 rclone / 远程图的重复穿透
- **消除 Uvicorn 单进程阻塞**：将 `get_detail` 的 `probe_file`、字幕探测、`stream_media` 的 `exists`/`stat` 及 `scrape_media` 统一移入 `asyncio.to_thread`
- **消除 N+1 查询与 SQLite 调优**：优化 `/api/actors`、`/api/media/continue`、`/api/libraries/` 查询；新增 `created_at` / `folder` / `category` / `playback_progress(user_id, updated_at)` 索引与 `PRAGMA synchronous=NORMAL` / `cache_size`
- **Web 进度同步**：关闭播放器及页面重新切回可见时自动刷新播放进度与「继续观看」
- **Nginx 模板升级**：启用 `upstream keepalive`、`gzip` 及图片缓冲代理

## [v2.1.29] - 2026-11-08

### 新增
- **管理端媒体列表显示文件路径**：控制台 → 媒体库 →「媒体列表」新增「文件路径」列（过长截断 + tooltip）
  - `MediaResponse` / `GET /api/media/list`（及详情）增加字段 `file_path`（来自 `media_items.file_path`）
  - 路径对已有媒体访问权限的用户可见（与既有 `folder`/`filename` 同级）；普通首页卡片不展示该列

## [v2.1.28] - 2026-11-08

### 新增
- **管理端 USDT 收款开关与地址**：控制台 → 服务器 →「收款 / 续费」
  - `USDT_PAY_ENABLED`（默认 true）：关闭后 `GET /api/payments/plans` 的 `methods` 不再含 `usdt`；`POST /api/payments/order` 以 `method=usdt`（或缺省）下单返回 **503「USDT 收款已关闭」**
  - `USDT_PAY_SERVER`：管理员可改外部 usdt-pay 的 base URL；写入 `/etc/mediavault/mediavault.env`（及已有 backend/.env），**热更新立即生效**，无需重启
  - 设置读写走现有 `GET/PUT /api/settings/`（仅 admin）；PayPal 不受影响
- 网页续费页：按 `methods` 隐藏 USDT / PayPal 按钮；两者皆无时提示「暂无可用支付方式」

### 说明（Android / 客户端）
- 关 USDT 后 `methods` 少 `usdt`，已发版客户端（读 methods）会自然不显示入口；无需立刻跟版
- 旧客户端若写死只下 USDT，关开关后会收到 503 文案


## [v2.1.27] - 2026-11-08

### 新增
- **PayPal 续费**：与现有 USDT 并列；`POST /api/payments/order` 支持 `method`（缺省 `usdt`，可选 `paypal`）
  - `GET /api/payments/plans` 增加 `methods: ["usdt","paypal"]`（仅当已配置 Client ID+Secret 时含 paypal）；`currency` 改为 `USD`（兼容安卓：忽略未知字段即可）
  - PayPal 使用 Orders API v2（`intent=CAPTURE`）；本地订单号 `PP-…`，PayPal id 存 `provider_order_id`
  - `GET /api/payments/order/{id}` 对 pending 的 PayPal 单查询并在 APPROVED 时服务端 Capture，COMPLETED 后 `_grant_access`（幂等）
  - `POST /api/payments/paypal/capture` 供 return URL 主动触发；可选 `POST /api/payments/paypal/webhook`（需 `PAYPAL_WEBHOOK_ID`）
  - 配置：`PAYPAL_CLIENT_ID` / `PAYPAL_CLIENT_SECRET` / `PAYPAL_MODE`（sandbox|live，默认 sandbox）/ `PUBLIC_BASE_URL`（默认 `https://web.cnsz.kdns.fr`）
  - 未配置密钥时 PayPal 下单返回 **503「PayPal 未配置」**；USDT 路径不受影响
- 网页续费页：套餐后可选「USDT」或「PayPal」按钮；PayPal 未配置时隐藏并提示；支付成功文案兼容两种方式
- `payment_orders` 表增加 `method`、`provider_order_id` 列（启动时 SQLite 轻量 ALTER）

### 说明（Android / 客户端）
- `/api/payments/plans` 多了 `methods`；旧客户端可忽略，仍只用 USDT 下单（`method` 缺省 usdt）
- PayPal 入口先上网页；安卓若要跟，传 `method:"paypal"` 并打开返回的 `pay_url`，再轮询订单或调 capture 即可


## [v2.1.26] - 2026-10-12

### 修复
- **网页进度条显示 0:06（如《铁道飞虎》）**：根因不是文件被截断。原始 `/stream/{id}` Content-Length=整文件且 Accept-Ranges 正常；`/stream/{id}/web` fMP4 pipe 无 Content-Length，浏览器早期会读出几秒假时长；`PUT /progress` 把该假时长写进 `media_items.duration`，详情页 `media-duration` 把进度条锁死
- 进度接口：**不再用过短/不合理的播放器时长覆盖** `media_items.duration`（大文件 <60s、荒谬码率、缩短已有时长一律拒绝）
- 详情接口：ffprobe 得到真实 `duration` 后，对缺失或「大文件却只有几秒」的条目自动回填
- 播放器：优先信任 API `mediaDuration`；忽略会毒化更长服务端时长的 `localStorage mv_dur_*`；上报进度时用服务端时长兜底

### 改进
- `avprobe` 增加 `format.duration`；旧 probe 缓存无 `duration` 字段时自动重探
- 网页 remux 响应增加 `X-Media-Duration` 提示头（供调试/客户端）

### 说明（Android / 客户端）
- 同一 `PUT /api/media/progress/{id}` 与 `GET /api/media/detail/{id}`：后端已防毒化并回填真实时长；Android 进度条若仍用本地缓存的短 duration，清缓存或重新拉 detail 即可
- 原始直链流（Android/外部播放器）本身 Content-Length 正确，本问题主要影响网页 remux + 被毒化的 duration 字段


## [v2.1.25] - 2026-10-12

### 改进
- **去掉固定 2052**：管理端改 `PUBLIC_PORT` 时，nginx 只监听设置的那一个端口（`N==80` 时 `default_server`）；不再额外保留 Android 专用 `listen 2052`
- 防火墙：仅放行当前对外端口；对已移除的旧端口（含 2052）做 best-effort 关闭
- 默认对外端口改为 **80**：`ServerSettings` / `config.PUBLIC_PORT` / `.env.example` / 管理端表单与 i18n 提示，不再显示 5588

### 说明
- VPS 现网：仅 `listen 80 default_server`；2052 已从站点与防火墙移除

## [v2.1.24] - 2026-10-12

### 改进
- **对外端口自助切换**：管理员改 `PUBLIC_PORT` 时，nginx 站点只保留 `listen {N}` + 固定 `listen 2052`（Android 默认），其余对外 `listen` 自动清理；`N==80` 时使用 `default_server`，非 80 不抢 default
- 改端口后仍 `nginx -t` 再 reload；失败回滚站点配置；不改动后端 `HTTP_PORT` / `BIND_HOST`
- 防火墙：新端口（及 2052）放行；对已移除的旧对外端口做 best-effort 删除放行（保留 22/25/888 与后端端口）

### 修复
- v2.1.23 仅追加 listen、不清理多余端口，导致 80/2095/2052 并存；现可自助在 80↔其他端口间干净切换

## [v2.1.23] - 2026-10-12

### 修复
- **非宝塔主机改对外端口失败**：`settings._nginx_vhost` / `_NGINX_BIN` 原先只认宝塔路径，系统 nginx（`/etc/nginx/sites-available/mediavault`、`/usr/sbin/nginx`）会报未配置
- `_apply_public_port` 不再清空全部 `listen`（避免误删 80/2052/2095）；仅在缺失时追加 `listen {port};`，再 `nginx -t` + reload（失败时回退 `systemctl reload nginx`）
- 防火墙：无 ufw 时用 iptables ACCEPT，并在有 netfilter-persistent 时保存

## [v2.1.22] - 2026-09-16

### 新增
- **管理员手动续期**：用户管理可查看每名用户的会员状态 / 到期时间 / 剩余天数，并「续期」（不消耗授权码）
  - `GET /api/users/` 每项增加 `access_expires_at`、`access_active`、`access_days_left`、`access_status`（`active`|`expired`|`permanent`|`admin`）
  - `POST /api/admin/users/{id}/renew` body 任选：`{ "duration_days": N }`（从 `max(now, 当前到期)` 顺延）、`{ "expires_at": "ISO8601" }`、`{ "permanent": true }`（清空到期）
  - 管理员目标账户：续期不锁死；可设永久；duration 视为永久/无操作
- **按用户媒体库 ACL**：管理员可为非管理员勾选可访问的媒体库
  - 表 `user_library_access(user_id, library_id)`；迁移时为**所有已有用户**授予**当时全部媒体库**（避免升级后看不到内容）
  - 新注册 / 管理端创建的非管理员：自动授予注册/创建时已存在的全部媒体库；**之后新建的媒体库默认不自动下发**，需管理员在用户管理中勾选
  - 管理员始终可见全部媒体库，忽略 ACL 表
  - `GET/PUT /api/admin/users/{id}/libraries` body `{ "library_ids": [1,2,...] }`；管理员目标返回 `all_libraries: true`
  - `GET /api/libraries/`、媒体 list/detail/stream/海报/字幕/continue/genres、演员相关查询对非管理员按 ACL 过滤；越权媒体返回 **403**，`detail`=`无权访问该媒体所在媒体库`
- 网页：设置 → 用户管理 增加状态列、筛选、续期对话框、媒体库多选

### 说明（Android / 客户端）
- 续期与 ACL 配置为**网页管理端**能力；普通客户端无需改 UI
- `/api/libraries/` 与媒体列表对非管理员变为 ACL 过滤后的子集（管理员不变）；若 Android 用同一列表 API，会自动只看到有权媒体库
- 访问未授权媒体库下的条目：`403` + `无权访问该媒体所在媒体库`

## [v2.1.21] - 2026-09-16

### 新增
- **普通用户自助注销账户**：设置 → 我的账户 →「注销账户」危险区，需输入当前密码并二次确认
- `POST /api/auth/delete-account` body `{ "password": "..." }`（同义 `DELETE /api/auth/me` 相同 body）
- 仅非管理员可注销；管理员自删返回 400「管理员账户不可自行注销」
- 硬删除用户行；注销前将 `invite_codes.used_by` / `created_by` 置空，并清理该用户播放进度与扫库任务；媒体条目随用户 ORM cascade 删除
- 成功返回 200 `{ ok, message }` 后客户端须清除 Token 并登出

### 说明（Android / 客户端）
- `POST /api/auth/delete-account`（推荐）或 `DELETE /api/auth/me`
- Header: `Authorization: Bearer <token>`
- Body: `{ "password": "<当前密码>" }`
- 200: `{ "ok": true, "message": "账户已注销" }` → 清除本地 token / user，跳转登录
- 400 `detail`:
  - `密码错误` — 密码不对
  - `请输入当前密码以确认注销` — 空密码
  - `管理员账户不可自行注销` — 管理员禁止自助注销（请由其他管理员在用户管理中处理，或保留账户）
- 401 — 未登录 / Token 无效

## [v2.1.20] - 2026-09-16

### 新增
- **我的账户始终显示续期表单**：非管理员在设置 → 我的账户即可输入授权码续期/激活（会员仍有效时也可续期），调用 `POST /api/auth/activate`
- 成功后 toast 提示并刷新 `/me`，到期时间与剩余天数即时更新
- 管理员显示「管理员无需续期」；已过期时仍使用警告样式文案，与原先过期续期 UI 统一

## [v2.1.19] - 2026-09-16

### 新增
- **我的账户显示会员剩余时长**：设置 → 我的账户 → 资料增加「会员状态 / 到期时间 / 剩余天数」
- 状态文案：有效 / 已过期 / 永久；管理员显示「管理员不受限」或「永久」
- `access_days_left` 为 `null` 时显示永久；为 `0` 或 `access_active=false` 时显示已到期，并提供授权码续期表单（与全站 AccessRenewBanner 一致）
- 进入账户页时刷新 `GET /api/auth/me`，新注册用户可立即看到时长


## [v2.1.18] - 2026-09-16

### 新增
- **授权码手动清理**：管理端可删除已使用/已撤销/已过期（及单条任意状态）的授权码记录
- `DELETE /api/admin/invite-codes/{id}` — 删除单条（任意状态，含未使用）
- `POST /api/admin/invite-codes/cleanup` body `{ "status": "used" }` 或 `{ "statuses": ["used","revoked","expired"] }` — 批量删除；默认仅 `used`；**不会**批量删除未使用有效码，除非 `statuses` 显式包含 `unused`
- 网页「授权码」：已使用/已撤销/已过期行提供「删除」；「清理已用」按钮确认后批量清理已使用码

### 说明（Android / 客户端）
- 本能力为**网页管理端专用**；Android 端无需改动

## [v2.1.17] - 2026-09-16

### 新增
- **授权码会员时长**：生成授权码时可设 `duration_days`（核销后账户可用天数）；`null`/省略 = 永久。与未使用码货架期 `expires_days` 分离
- 用户表 `access_expires_at`（`null` = 永久）；管理员永不过期；已有普通用户迁移后保持 `null`（永久），避免误锁
- 注册核销：按码的 `duration_days` 写入到期时间
- 登录后续期：`POST /api/auth/activate` body `{ "invite_code" }`（或 `activation_code`）— 消费未使用码，从 `max(now, 当前到期)` 起顺延；已过期也可续
- `/api/auth/me`（及 login/register 的 `user`）增加 `access_expires_at`、`access_active`、`access_days_left`
- 过期非管理员：媒体库/流媒体/演员等接口返回 **HTTP 403**，`detail` 固定为「授权已过期，请使用新的授权码续期」（Android 可映射首页续期横幅）
- 网页：授权码页增加「会员天数」；过期用户首页/全站提示 + 授权码续期表单

### 说明（Android / 客户端）
- `GET /api/auth/me` → `access_expires_at` (ISO8601|null)、`access_active` (bool)、`access_days_left` (int|null；null=永久/管理员，0=已过期)
- 过期时：首页展示续期入口；用户输入授权码调用 `POST /api/auth/activate` `{ "invite_code": "XXXX-XXXX-XXXX" }` → 200 `{ ok, message, user }`
- 媒体相关 API（list/detail/stream/libraries/actors…）过期 → **403** + 上述固定中文 `detail`；登录与 `/me`、`/activate` 仍可用
- 管理端生成：`POST /api/admin/invite-codes` 增加可选 `duration_days`；列表项回显该字段

## [v2.1.16] - 2026-09-16

### 新增
- **注册授权码（邀请码）**：非首个用户注册必须填写有效、未使用、未撤销、未过期的授权码；与用户创建在同一事务中原子核销
- 数据表 `invite_codes`：`code` / `created_by` / `created_at` / `used_by` / `used_at` / `note` / `batch_id` / `expires_at` / `revoked`
- 管理端 API（需管理员 Token）：
  - `POST /api/admin/invite-codes` body `{ count: 1-100, note?, expires_days? }` → 授权码列表（含 `batch_id`）
  - `GET /api/admin/invite-codes?page=&page_size=&status=unused|used|revoked|expired|all`
  - `POST /api/admin/invite-codes/{id}/revoke`（仅未使用）
- 注册：`POST /api/auth/register` 增加 `invite_code`（或 `activation_code`）；首个用户仍可无码引导建站
- 网页：注册页授权码字段；控制台「授权码」页支持批量生成、复制、列表筛选与撤销

### 说明（Android / 客户端）
- 注册请求体示例：`{ "username", "email", "password", "invite_code": "XXXX-XXXX-XXXX" }`（`activation_code` 同义）
- 无码 / 无效 / 已用 / 已撤销 / 已过期 → HTTP 400，`detail` 为中文错误信息
- 管理端生成后把 `code` 分发给用户；列表项 `status` 为 `unused|used|revoked|expired`
- 管理员通过「用户」页直接创建账号仍不消耗授权码（仅公开注册页 /register API 强制）

## [v2.1.15] - 2026-09-11

### 修复
- **选字幕仍全屏转圈**：背景 `mkvextract`/`ffmpeg` 在 rclone 上抢带宽会触发 video `@waiting`；`subPreparingId` 置位期间**不再**把 `@waiting` 映射为全屏 buffering，仅菜单/提示「准备中」，播放继续
- 播放器在 `@waiting` 时请求后端暂停抽取进程组（SIGSTOP），`@canplay` / 准备结束时 SIGCONT 恢复，减轻 Range 饿死
- `selectSubtitle` 明确禁止 `video.load()` / 改 `src`（仅 Blob 挂载 VTT）

### 新增
- `POST /api/media/subtitles/io-priority?prefer=video|extract`：网页播放器在缓冲时让出抽取 IO

### 说明
- 依赖 v2.1.14 的 `async=1` + Blob 挂载；本版补齐「准备中仍 `@waiting`」的 UI/IO 缺口
- Android 可用同一 io-priority 接口；未改选轨逻辑时至少不会被网页 spinner 误导


## [v2.1.14] - 2026-09-09

### 修复
- **选字幕卡顿/全屏转圈**：点选内嵌字幕不再把 `<track src>` 直接挂到同步抽取 URL；改为 `?async=1` 非阻塞准备 → 菜单仅显示「准备中」→ 就绪后用 Blob URL 挂载，**播放不中断、无全屏 loading**
- 内嵌抽取降优先级：`nice -n 19` + `ionice -c3`，全局并发默认 1（`MV_SUB_EXTRACT_MAX`），避免与网页 remux / Range 读抢 rclone 带宽
- 同步抽取改为 `asyncio.to_thread`，避免长时间占死 uvicorn 事件循环

### 新增
- `GET /api/media/subtitles/{id}/{track_id}?async=1`：已缓存/外挂 → 200 WebVTT；未缓存内嵌 → **202** `{status:"preparing"}` 并后台 single-flight 提取
- `GET /api/media/subtitles/{id}/{track_id}/status`：`ready|preparing|error|unavailable|idle`（Android 可同样轮询）
- 字幕列表项增加 `cached` 字段（外挂恒为 true；内嵌已落盘 subcache 为 true）

### 说明
- 默认无 `async` 仍为同步等待（兼容旧客户端）；**建议 Android 改用 async+status**，避免选轨时拖垮播放
- 外挂 sidecar 仍即时可用；二次点选已缓存内嵌轨秒开


## [v2.1.13] - 2026-09-09

### 新增
- **网页 AAC 转封装播放**：`GET /api/media/stream/{id}/web` — ffmpeg 复制视频轨、音轨转 AAC 立体声，输出可边下边播的 fMP4（pipe，不全量落盘）
- 媒体详情增加 `container` / `video_codec` / `audio_codec` / `audio_channels` / `needs_audio_remux`（ffprobe，带磁盘缓存）
- 前端：MKV 或 E-AC3/DTS/TrueHD/AC3 时自动走 `/web`；原始 `/api/media/stream/{id}` 仍留给安卓/外部播放器
- 网页转封装进度条/快进：按时间戳重启 ffmpeg（`?start=`），因 pipe 无字节 Range

### 修复
- 浏览器无声（HEVC+E-AC3 等）：不再依赖「解码错误」才提示；主动 remux 出可听 AAC
- 多音轨时以**第 0 轨**判定是否需要网页 remux（浏览器默认播第 0 轨）；若后续有 AAC 则优先 copy 该轨
- 解码仍失败时明确提示：「浏览器不支持该音轨(E-AC3)，请用安卓/外部播放器」

### 说明
- 并发 remux 默认上限 2（`MV_WEB_REMUX_MAX`）；码率 `MV_WEB_AAC_BITRATE`（默认 192k）
- rclone 上首次起播仍受网盘首字节影响；勿同时跑字幕全量抽取（v2.1.12 已关预热）


## [v2.1.12] - 2026-09-09

### 修复
- **部分片名转圈无声**：F1 /《雷霆特攻队∗》同为 HEVC+E-AC3，并非单纯不支持音轨。根因是网页起播时自动拉取内嵌字幕 + 列表接口后台预热抽取，在 rclone 上与视频 Range 读抢带宽，导致 `waiting` 转圈；Android 侧已改为按需单轨
- 网页：仅自动启用**外挂**字幕；内嵌字幕改为用户点选后再提取（on-demand）
- 后端：`MV_SUB_WARM` 默认关闭；同轨提取改为 single-flight，避免重复 ffmpeg/mkvextract
- 播放器：解码/播放失败时展示明确错误（含 E-AC3/DTS/TrueHD 提示）与重试

### 说明
- 浏览器原生对 E-AC3/DTS/TrueHD 支持仍因平台而异；能起播但无声时优先换 AAC 音轨源或 App
- 需要预热时设环境变量 `MV_SUB_WARM=1`（仅建议本地盘）

## [v2.1.11] - 2026-09-09

### 修复
- **MKV 内嵌字幕播放**：列表正常但选轨失败。根因是 rclone 网盘上完整抽取文本轨常需 3–6 分钟，原 `ffmpeg` 120s 超时后误报「需要 ffmpeg」
- 抽取超时提到 600s；优先 `mkvextract`（MKV）再回退 `ffmpeg -map 0:N` / `0:s:N`；成功后落盘 `data/subcache/`，二次秒开
- 列表时后台预热中文/英文文本轨；图字幕（PGS/VobSub）仍列出并标注「图字幕不可用」，取轨返回 415

### 说明
- 样本《雷霆特攻队∗》含 28 路 subrip；简中 index=4 可抽出 WebVTT
- 首次选轨若文件在网盘，可能仍需等待抽取完成；之后走缓存

## [v2.1.10] - 2026-09-09

### 修复
- **播放卡顿/极慢**：rclone VFS 缓存写到已满的 /tmp (tmpfs 454M)。vfs-cache-mode=full 在 seek 时 ENOSPC/IO error。已改为 cache-dir=/var/cache/rclone-123, vfs-cache-max-size=8G, vfs-read-ahead=128M
- 流式接口 GET /api/media/stream/{id} 读块从 64KiB 提到 1MiB，减少 rclone FUSE syscall；响应增加 Cache-Control: no-store

### 说明
- Nginx :2052 已是 proxy_buffering off + Range 透传，不是瓶颈
- 前端字幕列表异步加载，不阻塞起播

## [v2.1.9] - 2026-09-09

### 新增
- **外挂字幕识别**：同目录 / `Subs` 下 `.srt` `.ass` `.ssa` `.vtt`（含 `影片名.zh.srt` 语言标签）
- **内嵌字幕轨列表**：有 `ffprobe` 时列出嵌入字幕（提取需 `ffmpeg`）
- **播放器字幕选择**：网页播放器可选轨 / 关闭；默认优先中文外挂
- API：`GET /api/media/subtitles/{id}?part=` 列表；`GET /api/media/subtitles/{id}/{track_id}?token=&part=` 返回 WebVTT

### 说明
- Android 可用同一列表接口做原生选轨；外挂可直接下文件或走 VTT 接口
- 无 ffmpeg 时仍可用外挂 SRT/VTT/ASS（ASS 为纯文本粗转）

## [v2.1.8] - 2026-09-09

### 改进
- 外观：更密封面墙、更小圆角/字距，接近 Emby
- 首页：继续观看 + 最新添加横滑 + 全部内容密墙
- 详情演员墙微调

## [v2.1.7] - 2026-09-07

### 新增
- 媒体详情页改为 Emby 风格：大海报横幅 + 简介；下方演员圆形照片墙（`/api/actors/photo`，无图留空剪影）


## [v2.1.6] - 2026-09-07

### 新增
- 演员头像 Emby/Jellyfin 风格多源刮削：TMDB person → 豆瓣名人；管理端 `POST /api/actors/scrape-photos` 批量补刮
- 设置页「立即补刮演员照」

### 修复
- 无真实头像仍返回 404 / 空 `poster_url`，禁止用作品海报冒充


## [v2.1.5] - 2026-09-07

### 新增
- 演员在线头像：`GET /api/actors/photo?name=…`（TMDB person，同源代理）

### 修复
- 演员列表不再用作品海报冒充头像；无在线头像时 `poster_url` 为空，客户端须留空
- 强制刮削时不再用空 `cast_list` 覆盖已有演员表


## [v2.1.4] - 2026-09-07

### 修复
- 海报墙空白：列表/详情的 `poster_url`/`fanart_url` 统一返回同源 `/api/media/poster/{id}`（不再把豆瓣/TMDB 外链直接塞给浏览器，避免防盗链裂图）
- `/api/media/poster|fanart/{id}` 对远程图改为服务端代抓回传，不再 307 跳转


## [v2.1.3] - 2026-09-07

### 修复
- TMDB：国内 AWS 等环境无法访问 `api.themoviedb.org`，改为优先使用 `api.tmdb.org`，并保留官方域名回退
- 豆瓣：从文件夹路径提取中文片名（如 `天才游戏[...].Game.of.Identity...`）优先检索；英文名无结果时回退英文并按年份择优


## v2.1.1
### 改进
- **元数据设置对齐 Emby / Jellyfin**：控制台「元数据」改为「优先本地 NFO」「启用互联网下载器」+ 按源启用的下载器列表（TMDB / 豆瓣 / JavDB），TMDB API Key 放在源详情行；语言偏好、保存图片到媒体夹（占位）、高级 Cookie/代理/顺序折叠
- 文案澄清：识别/刷新与扫库共用这些源；**只补元数据与海报 URL，不替换本地视频文件**；详情按钮改为「识别/刷新元数据」
- **仅管理员**可读取/修改刮削相关服务器设置（`GET/PUT /api/settings/`）；`POST /api/media/{id}/scrape` 改为管理员；非管理员设置页不显示元数据区块（本就无服务器页）
- 新增配置：`SCRAPER_PREFER_LOCAL`、`SCRAPER_INTERNET_ENABLED`、`SCRAPER_METADATA_LANGUAGE`、`SCRAPER_SAVE_ARTWORK`（热更新）；TMDB 请求使用配置的语言

### 说明
- Android **不实现**刮削配置与触发（云端 Web / 管理员操作）
- 各下载器仍 soft-fail；打包避免 element-plus 单独 `manualChunks`



## v2.1.0
### 新增
- **可选云端刮削**：豆瓣（Douban）、TMDB、JavDB。本地 NFO 优先；元数据不足时在扫库 `scrape` 阶段或单片刷新时补全
- 服务器设置页「云端刮削」：开关、TMDB API Key、优先级顺序、可选代理；写入 `.env` 并可热更新
- 单片接口 `POST /api/media/{id}/scrape`（可选 `{ providers?, force? }`），供 Web / Android 调用
- 详情页管理员「刮削元数据」按钮；扫库进度新增 `scrape` 阶段文案（简中 / 繁中 / English / 日本語）

### 说明
- TMDB 启用时必须配置 `TMDB_API_KEY`；豆瓣 / JavDB 为 best-effort，超时或风控时软跳过，不阻塞整库扫描
- 可选 `SCRAPER_DOUBAN_COOKIE` / `SCRAPER_JAVDB_COOKIE` / `SCRAPER_PROXY`（高级，默认空）
- 优先级默认 `SCRAPER_ORDER=nfo,tmdb,douban,javdb`；合并策略为补空字段（`force=true` 可覆盖）
- 打包仍避免 element-plus 单独 `manualChunks`；入口不加 `?v=`


## v2.0.1
### 改进
- **品牌字标重设计**：去掉 Pornhub 式「白字 + 橙底黑字 Web」克隆；改为独立 PornWeb 标识（圆角媒体框 + 播放三角 + 网络节点图标，字标 Web 用强调色下划线）
- 顶栏 Logo、登录/注册页、favicon 同步新标识
- 登录/注册页增加克制动效：卡片淡入上滑、背景柔光脉冲、Logo 轻微呼吸（尊重 `prefers-reduced-motion`）
- 首页保持 v2.0.0 Tube 密集封面墙布局不变

### 说明
- 打包仍避免 element-plus 单独 `manualChunks`；入口脚本不加 `?v=` 缓存破坏（依赖 Nginx 对 `index.html` 的 no-store）

## v2.0.0
### 新增
- 公共浏览 UI 全面改为成人 Tube 站视觉（Pornhub / 法国啄木鸟风格）：炭黑底、橙金强调色、密集封面墙
- 顶栏：PornWeb 字标、搜索框、分类/演员/控制台导航；登录注册页同品牌深色样式
- 封面卡：时长角标、悬停播放层、评分角标、双行标题与类型元信息
- 首页：分类/媒体库 chips、「最新/推荐」密集网格；顶栏搜索联动结果
- 详情页：大图英雄区、演员芯片、下方相关推荐封面墙

### 改进
- 控制台/设置侧栏与按钮强调色对齐 Tube 橙金主题（仍用 Element Plus，功能不变）
- 播放器进度条与倍速角标改为橙金强调色
- 首页默认每页 48 条以适配密集封面墙；布局最大宽度放宽至约 1680px
- 多语言（简中 / 繁中 / English / 日本語）补充搜索占位、全部、相关推荐等文案


## v1.3.0
### 新增
- Emby / Jellyfin 风格**演员表**：从 NFO `cast_list` 聚合全库演员，导航「演员」页展示姓名、作品数与海报缩略图；支持搜索过滤
- 点击演员进入其作品列表（卡片样式同首页）；详情页演员名改为可点击芯片，跳转对应演员页
- 后端 API（Web / Android 共用，Bearer JWT）：
  - `GET /api/actors` → `{ items: [{ name, count, poster_url }], total }`（`poster_url` 如 `/api/media/poster/{id}`，可空）
  - `GET /api/actors/{name}/media` → 与 `/api/media/list` 相同的 `MediaListResponse`（**推荐**；CJK 姓名须 URL 编码）
  - 兼容：`GET /api/actors/{name}`、`GET /api/actors/by-name?name=`
  - 稳健解析 JSON / 分隔符，过滤空占位，保留「佚名」

## v1.2.0
### 新增
- Emby / Jellyfin 风格**自动扫库**：启动时监视各媒体库目录（watchdog），文件系统事件防抖后触发增量扫描；rclone/FUSE 无可靠 inotify 时依赖**定时全库扫描**（默认 15 分钟，可配置）
- 服务器设置页增加「自动扫库」开关与扫描间隔；写入 `.env`（`AUTO_SCAN_ENABLED` / `AUTO_SCAN_INTERVAL_MINUTES`），运行时可热更新
- 扫库进度新增 `metadata` 阶段：UI 显示「正在读取元数据：标题 (3/120)」等文案（简中 / 繁中 / English / 日本語）

### 修复·改进
- NFO 解析改为**一次读入字节**（上限约 2MB）后在内存中尝试多编码，避免 rclone 上反复 `open`；相对海报/fanart 路径直接拼接，**不再**对 FUSE 路径做 `Path.exists()` 阻塞检查；优先使用 `defusedxml`
- 扫库两阶段：先快速入库标题（discover），再元数据 enrichment（metadata）；进度回调节流（约 0.5s），减轻扫库时 DB 写入放大卡顿
- 已有条目且 NFO 未变时可跳过重新解析（新增可选列 `nfo_mtime`）；已有 `file_size > 0` 的条目跳过昂贵的整片 `stat`；`stat` 失败不中断扫描
- 依赖增加 `watchdog`

## v1.1.1
### 修复
- 去掉错误的 Element Plus `manualChunks`（仅拆出 element-plus），修复控制台黑屏（`t is not a function`，Vue 无法挂载）
- 说明：v1.1.0 功能（扫库进度条、播放设置、PotPlayer 风格快捷键等）仍在；本次仅修正打包分块导致的运行时崩溃

## v1.1.0
### 新增
- Emby / Jellyfin 风格扫库进度条：媒体库管理页按库显示进度、阶段文案与 found/added/updated/removed/processed 计数；`found > 0` 时按 `processed/found` 计算百分比，否则扫描中显示条纹不确定进度；顶部可粘性精简进度条；扫描按钮在对应库扫描时保持 loading/禁用；仍为后台非阻塞扫描
- 播放设置（对齐 Android v1.0.6 `PlaybackSettingsScreen` / `PlayerPrefs`）：默认倍速、长按倍速、左右跳过秒数、横向滑动灵敏度；开关含双击快进/快退、左侧长按倒退、打开时自动全屏、有进度时自动续播
- 设置控制台新增「播放设置」页；播放器顶栏齿轮可跳转
- 偏好持久化到 `localStorage` 键 `pw_player`（与 Android SharedPreferences 名一致）
- PotPlayer 风格快捷键：← → 按设定秒数跳转，↑ ↓ 音量，空格播放/暂停（长按临时加速），F 全屏，M 静音；输入框 / Element Plus 弹层聚焦时忽略

### 修复·改进
- 跳过按钮秒数随「左右跳过秒数」设置变化，不再写死 10 秒
- 打开播放器时应用默认倍速；可按设置决定是否自动续播 / 自动全屏
- 视频区域支持双击左右半屏跳转、长按左右半区倒退/加速、横向拖动按灵敏度 seek
- 补充简体 / 繁体 / English / 日本語文案

## v1.0.0
### 新增
- 首个公开 Web 版：媒体库扫库、详情、在线播放、用户与服务器设置、多语言
