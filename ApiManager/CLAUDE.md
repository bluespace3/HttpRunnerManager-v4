[根目录](../CLAUDE.md) > **ApiManager**

# ApiManager 模块文档

## 模块职责
ApiManager 是 HttpRunnerManager 的核心业务模块，负责处理所有 API 测试相关的功能，包括：
- 项目、模块、用例、配置的 CRUD 操作
- 测试执行和报告生成
- 定时任务管理
- 用户认证和权限控制
- 环境配置管理

## 入口与启动
该模块作为 Django 应用注册在 `HttpRunnerManager/settings.py` 的 `INSTALLED_APPS` 中。主要入口是 `views.py` 中的各种视图函数，通过 URL 路由分发请求。

## 对外接口
### Web 接口
- `/api/login/` - 用户登录
- `/api/register/` - 用户注册
- `/api/index/` - 首页
- `/api/project_list/` - 项目列表管理
- `/api/module_list/` - 模块列表管理
- `/api/test_list/` - 用例列表管理
- `/api/config_list/` - 配置列表管理
- `/api/report_list/` - 报告列表管理
- `/api/periodictask/` - 定时任务管理
- `/api/run_test/` - 执行单个测试
- `/api/run_batch_test/` - 批量执行测试

### WebSocket 接口
- `/api/echo/` - 远程命令执行（通过 SSH）

## 关键依赖与配置
### 外部依赖
- **HttpRunner**: API 测试执行引擎
- **Celery**: 异步任务处理
- **dwebsocket**: WebSocket 支持
- **paramiko**: SSH 客户端（用于远程命令执行）

### 内部配置
- **数据库模型**: 在 `models.py` 中定义了完整的数据模型
- **中间件**: `CompatibleWebSocketMiddleware` 提供 WebSocket 支持
- **模板标签**: `custom_tags.py` 提供自定义 Django 模板过滤器
- **工具函数**: `utils/` 目录包含各种业务逻辑处理函数

## 数据模型
### 核心模型
- **UserInfo**: 用户信息
- **ProjectInfo**: 项目信息
- **ModuleInfo**: 模块信息
- **TestCaseInfo**: 测试用例和配置信息
- **TestReports**: 测试报告
- **EnvInfo**: 环境配置
- **DebugTalk**: 自定义 Python 函数（debugtalk.py）
- **TestSuite**: 测试套件

### 模型关系
- ProjectInfo → ModuleInfo (一对多)
- ModuleInfo → TestCaseInfo (一对多)
- ProjectInfo → DebugTalk (一对一)
- ProjectInfo → TestSuite (一对多)

## 测试与质量
当前模块缺乏单元测试。主要测试方式是通过 Web 界面手动测试功能，以及通过 HttpRunner 执行集成测试。

### 质量问题
- 缺少自动化测试覆盖
- 密码以明文存储（UserInfo.password）
- CSRF 保护被禁用（settings.py 中注释掉了 CsrfViewMiddleware）
- 硬编码的邮箱密码和数据库凭证

## 常见问题 (FAQ)
**Q: 如何添加新的测试用例？**
A: 通过 Web 界面的 "添加用例" 功能，或者上传 YAML/JSON 格式的测试文件。

**Q: 定时任务如何工作？**
A: 使用 Celery Beat 调度任务，任务执行时会调用 `scheduled_test_execution` 函数，生成临时测试目录并执行 HttpRunner。

**Q: 测试报告存储在哪里？**
A: HTML 报告存储在 `reports/` 目录，同时报告内容也保存在数据库的 TestReports 表中。

**Q: 如何配置不同的测试环境？**
A: 在 "环境管理" 页面添加不同的环境配置，每个环境包含 base_url 和其他参数。

## 相关文件清单
- `__init__.py` - 模块初始化
- `admin.py` - Django admin 配置
- `apps.py` - Django 应用配置
- `managers.py` - 自定义模型管理器
- `middleware.py` - WebSocket 中间件
- `models.py` - 数据库模型
- `tasks.py` - Celery 任务
- `views.py` - 视图函数
- `templatetags/custom_tags.py` - 自定义模板标签
- `utils/common.py` - 通用工具函数
- `utils/emails.py` - 邮件发送功能
- `utils/pagination.py` - 分页功能
- `migrations/` - 数据库迁移文件

## 变更记录 (Changelog)
- **2025-12-05**: 初始化模块文档，完成核心功能分析