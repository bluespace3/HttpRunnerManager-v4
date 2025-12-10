[根目录](../CLAUDE.md) > **HttpRunnerManager**

# HttpRunnerManager 配置模块文档

## 模块职责
HttpRunnerManager 模块是 Django 项目的配置核心，负责整个应用的设置、URL 路由和 WSGI 配置。

## 入口与启动
- **manage.py**: Django 项目管理脚本，设置 `DJANGO_SETTINGS_MODULE` 为 `HttpRunnerManager.settings`
- **wsgi.py**: WSGI 应用入口，用于生产部署
- **activator.py**: 自定义 URL 路由处理器，实现动态视图分发

## 对外接口
### URL 路由
- `/admin/` - Django 管理后台
- `/favicon.ico` - 网站图标
- `/` - 根路径重定向到登录页面
- `/<app>/<function>/` - 动态路由，通过 activator.process 处理
- `/<app>/<function>/<id>/` - 带 ID 的动态路由

### 静态文件
- `/static/` - 静态文件服务（开发环境）

## 关键依赖与配置
### Django 设置 (settings.py)
- **数据库**: 开发使用 SQLite，生产使用 PostgreSQL
- **静态文件**: 配置 STATICFILES_DIRS 和 STATIC_ROOT
- **中间件**: 包含安全、会话、认证等标准中间件，以及自定义的 WebSocket 中间件
- **Celery 配置**: 设置 broker URL、结果后端和任务序列化
- **日志配置**: 详细的日志记录，包括文件和控制台输出
- **国际化**: 中文界面 (zh-Hans)，亚洲/上海时区

### 安全配置
- **DEBUG**: 开发环境为 True，生产环境应设为 False
- **SECRET_KEY**: 硬编码在 settings.py 中（安全风险）
- **ALLOWED_HOSTS**: 开发环境设置为 ['*']（安全风险）
- **CSRF 保护**: 被注释掉（安全风险）

## 数据模型
此模块不包含数据模型，所有模型都在 ApiManager 模块中定义。

## 测试与质量
作为配置模块，主要通过 Django 的配置验证和应用启动测试来确保正确性。

## 常见问题 (FAQ)
**Q: 如何切换到生产环境？**
A: 设置 DEBUG=False，配置正确的 ALLOWED_HOSTS，使用 PostgreSQL 数据库，并确保 SECRET_KEY 安全。

**Q: 静态文件如何收集？**
A: 运行 `python manage.py collectstatic` 命令，静态文件会被收集到 STATIC_ROOT 目录。

**Q: Celery 配置在哪里？**
A: 在 settings.py 中，包含 broker URL、结果后端、序列化格式等配置。

**Q: 日志文件存储在哪里？**
A: 主要日志文件存储在 `logs/` 目录下，包括 all.log、script.log 和 task_execution.log。

## 相关文件清单
- `__init__.py` - 模块初始化
- `settings.py` - Django 项目设置
- `urls.py` - URL 路由配置
- `wsgi.py` - WSGI 应用配置
- `activator.py` - 自定义 URL 处理器

## 变更记录 (Changelog)
- **2025-12-05**: 初始化模块文档，完成配置分析