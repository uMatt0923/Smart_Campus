# 智慧校园部署与运维说明

## 1. 本机启动

开发演示：

```powershell
.\start_dev.bat
```

生产演示：

```powershell
.\start_prod.bat
```

浏览器访问：

```text
http://127.0.0.1:8000
```

## 2. 环境检查

```powershell
.\.venv\bin\python.exe scripts\ops_check.py
```

全部显示 `OK` 后再演示。

## 3. 配置项

可通过环境变量覆盖：


```text
SMART_CAMPUS_SECRET_KEY
SMART_CAMPUS_HOST
SMART_CAMPUS_PORT
SMART_CAMPUS_RELOAD
SMART_CAMPUS_DATA_DIR
SMART_CAMPUS_DB_PATH
SMART_CAMPUS_LOG_DIR
```

示例见 `.env.example`。

## 4. 数据目录

默认数据在：

```text
data/
```

关键目录：

```text
data/smart_campus.db          SQLite 数据库
data/uploads/                 上传文件
data/backups/                 数据库备份
data/logs/app.log             应用访问日志
```

## 5. 备份

管理员登录后进入：

```text
/security/audit
```

点击“生成数据库备份”，系统会复制当前 SQLite 数据库并下载，同时在 `data/backups/` 留存。

## 6. 运维页面

管理员或校领导进入：

```text
/ops
```

可以查看运行地址、数据库大小、数据表数量、上传文件占用、最近备份和日志文件。

## 7. 演示前检查清单

- 能登录 `admin / admin123`
- `/health` 数据结构检查正常
- `/ops` 可打开
- `/reports` 可打开并能导出 Excel
- `/security/audit` 有登录和操作记录
- 上传附件后 `/evidence/audit` 有下载审计
