# Smart Campus

智慧校园管理系统。当前版本使用 FastAPI + SQLite，先完成可演示主流程，同时保留后续升级空间。

## 启动

```powershell
.\start_dev.bat
```

生产演示：

```powershell
.\start_prod.bat
```

浏览器打开：

```text
http://127.0.0.1:8000
```

## 演示账号

```text
账号：admin
密码：admin123
```

```text
学生账号：student
学生密码：student123
```

```text
教师账号：teacher / teacher123
教务科账号：academic / academic123
团委账号：youth / youth123
校领导账号：leader / leader123
```

## 当前模块

- 首页仪表盘
- 学生管理
- 教师管理
- 班级管理
- 课程管理
- 考勤记录
- 课程调整申请
- 成绩管理
- 评教任务
- 团员信息
- 社团活动
- 德育实践
- 表彰记录
- Excel 模板下载、批量导入、导出

## 演示说明

见：

```text
docs/demo_script.md
```

部署与运维：

```text
docs/deployment.md
```

系统操作手册：

```text
docs/user_manual.md
```
