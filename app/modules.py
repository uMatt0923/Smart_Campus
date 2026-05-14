MODULE_GROUPS = [
    {
        "title": "基础数据",
        "items": ["students", "teachers", "classes", "courses"],
    },
    {
        "title": "教务考务",
        "items": ["attendance", "course_changes", "grades"],
    },
    {
        "title": "教学评价",
        "items": ["evaluations"],
    },
    {
        "title": "教学资源",
        "items": ["teaching_documents", "teaching_resources"],
    },
    {
        "title": "团委德育",
        "items": ["league_members", "clubs", "moral_records", "honors"],
    },
]


MODULES = {
    "students": {
        "title": "学生管理",
        "icon": "学",
        "fields": ["学号", "姓名", "班级", "政治面貌", "联系电话"],
        "default_status": "正常",
    },
    "teachers": {
        "title": "教师管理",
        "icon": "师",
        "fields": ["工号", "姓名", "部门", "职务", "联系电话"],
        "default_status": "正常",
    },
    "classes": {
        "title": "班级管理",
        "icon": "班",
        "fields": ["班级", "年级", "专业部", "班主任"],
        "default_status": "正常",
    },
    "courses": {
        "title": "课程管理",
        "icon": "课",
        "fields": ["课程", "班级", "任课教师", "学期"],
        "default_status": "正常",
    },
    "attendance": {
        "title": "考勤记录",
        "icon": "勤",
        "fields": ["日期", "课程", "班级", "应到", "实到", "缺勤"],
        "default_status": "已记录",
    },
    "course_changes": {
        "title": "课程调整申请",
        "icon": "调",
        "fields": ["类型", "课程", "申请教师", "原时间", "调整后"],
        "statuses": ["草稿", "待审核", "通过", "驳回"],
        "default_status": "草稿",
        "transitions": ["待审核", "通过", "驳回"],
    },
    "grades": {
        "title": "成绩管理",
        "icon": "绩",
        "fields": ["学号", "姓名", "课程", "平时", "期中", "期末", "总评", "总评等级"],
        "statuses": ["暂存", "已提交", "已退回", "已锁定"],
        "default_status": "暂存",
        "transitions": ["已提交", "已退回", "已锁定"],
    },
    "evaluations": {
        "title": "评教任务",
        "icon": "评",
        "fields": ["任务名称", "评价对象", "班级", "开始日期", "结束日期"],
        "statuses": ["未开始", "进行中", "已结束"],
        "default_status": "未开始",
        "transitions": ["进行中", "已结束"],
    },
    "league_members": {
        "title": "团员信息",
        "icon": "团",
        "fields": ["学号", "姓名", "班级", "政治面貌", "入团时间"],
        "default_status": "正常",
    },
    "clubs": {
        "title": "社团活动",
        "icon": "社",
        "fields": ["社团", "指导老师", "招募人数", "活动时间"],
        "statuses": ["草稿", "招募中", "已结束"],
        "default_status": "草稿",
        "transitions": ["招募中", "已结束"],
    },
    "moral_records": {
        "title": "德育实践",
        "icon": "德",
        "fields": ["学生", "活动内容", "日期", "时长", "证明人", "证明材料", "定位说明"],
        "statuses": ["待审核", "通过", "驳回", "补录"],
        "default_status": "待审核",
        "transitions": ["通过", "驳回", "补录"],
    },
    "honors": {
        "title": "表彰记录",
        "icon": "彰",
        "fields": ["学生", "表彰名称", "表彰日期", "发布部门"],
        "default_status": "已发布",
    },
    "club_signups": {
        "title": "社团报名",
        "icon": "报",
        "fields": ["学生", "社团", "报名时间"],
        "statuses": ["已报名", "已取消"],
        "default_status": "已报名",
    },
    "evaluation_responses": {
        "title": "评教提交",
        "icon": "分",
        "fields": ["学生", "评教任务", "评分", "教学态度", "教学内容", "教学方法", "课堂管理", "育人成效", "意见"],
        "statuses": ["已提交"],
        "default_status": "已提交",
    },
    "task_submissions": {
        "title": "任务凭证",
        "icon": "证",
        "fields": ["学生", "任务名称", "说明", "照片/定位说明", "证明材料", "定位说明"],
        "statuses": ["待审核", "通过", "驳回"],
        "default_status": "待审核",
        "transitions": ["通过", "驳回"],
    },
    "teaching_documents": {
        "title": "教学文档",
        "icon": "文",
        "fields": ["教师", "文档类型", "课程", "标题", "附件说明"],
        "statuses": ["草稿", "已提交", "已归档"],
        "default_status": "草稿",
        "transitions": ["已提交", "已归档"],
    },
    "teaching_resources": {
        "title": "教学资源库",
        "icon": "资",
        "fields": ["资源类型", "课程", "标题", "上传人", "文件路径", "说明"],
        "statuses": ["已上传", "已归档"],
        "default_status": "已上传",
        "transitions": ["已归档"],
    },
}


ROLE_MODULES = {
    "student": [
        "courses",
        "attendance",
        "grades",
        "evaluations",
        "clubs",
        "moral_records",
        "honors",
        "club_signups",
        "evaluation_responses",
        "task_submissions",
    ],
    "teacher": [
        "students",
        "classes",
        "courses",
        "attendance",
        "course_changes",
        "grades",
        "evaluations",
        "moral_records",
        "teaching_documents",
        "teaching_resources",
    ],
    "academic": [
        "students",
        "teachers",
        "classes",
        "courses",
        "attendance",
        "course_changes",
        "grades",
        "evaluations",
        "teaching_documents",
        "teaching_resources",
    ],
    "youth": [
        "students",
        "classes",
        "league_members",
        "clubs",
        "club_signups",
        "moral_records",
        "task_submissions",
        "honors",
    ],
    "leader": [
        "students",
        "teachers",
        "classes",
        "courses",
        "attendance",
        "grades",
        "evaluations",
        "teaching_resources",
        "league_members",
        "clubs",
        "moral_records",
        "honors",
    ],
}


ROLE_NAMES = {
    "admin": "系统管理员",
    "student": "学生",
    "teacher": "教师",
    "academic": "教务科",
    "youth": "团委",
    "leader": "校领导",
}


STUDENT_MODULES = ROLE_MODULES["student"]
MANAGEMENT_ROLES = {"admin", "academic", "youth", "leader"}
APPROVAL_ROLES = {"admin", "academic", "youth", "teacher"}
REPORT_ROLES = {"admin", "academic", "youth", "leader"}


def module_keys_for(role: str | None) -> list[str]:
    if role in ROLE_MODULES:
        return ROLE_MODULES[role]
    return list(MODULES.keys())


def can_access_module(role: str | None, module: str) -> bool:
    if role == "admin":
        return True
    return module in module_keys_for(role)


def can_write_module(role: str | None, module: str) -> bool:
    if role in {"student", "leader"}:
        return False
    if role == "teacher" and module in {"evaluations", "evaluation_responses"}:
        return False
    return can_access_module(role, module)


def can_access_management(role: str | None) -> bool:
    return role in MANAGEMENT_ROLES


def can_access_approvals(role: str | None) -> bool:
    return role in APPROVAL_ROLES


def can_access_reports(role: str | None) -> bool:
    return role in REPORT_ROLES


def visible_modules_for(role: str | None) -> dict:
    return {key: MODULES[key] for key in module_keys_for(role)}


def visible_groups_for(role: str | None) -> list[dict]:
    allowed = set(module_keys_for(role))
    groups = []
    for group in MODULE_GROUPS:
        items = [key for key in group["items"] if key in allowed]
        if items:
            groups.append({"title": group["title"], "items": items})
    extra_items = [key for key in allowed if all(key not in group["items"] for group in MODULE_GROUPS)]
    if extra_items:
        groups.append({"title": "个人服务", "items": extra_items})
    return groups
