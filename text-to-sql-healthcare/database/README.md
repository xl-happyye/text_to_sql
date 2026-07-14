# HIS 医疗数据库说明

## 数据库概述

本数据库为**医院信息管理系统（Hospital Information System, HIS）**的模拟 SQLite 数据库，用于测试 Text-to-SQL 大语言模型将自然语言转换为 SQL 的能力。

数据生成脚本：`generate_data.py`
数据库文件：`healthcare.db`
SQL 导出文件：`database.sql`

## 数据规模

| 表名 | 数据量 | 说明 |
|------|--------|------|
| departments | 20 | 科室 |
| patients | 1000 | 患者 |
| doctors | 100 | 医生 |
| appointments | 7000 | 预约记录 |
| medical_records | 5000 | 医疗记录 |
| prescriptions | 7000+ | 处方 |
| prescription_items | 20000 | 处方药品明细 |

## 表结构与关系

### 1. departments（科室表）
```
department_id (PK)  科室ID
department_name     科室名称
description         描述
location            位置
created_at          创建时间
```

### 2. patients（患者信息表）
```
patient_id (PK)  患者ID
full_name        姓名
gender           性别
date_of_birth    出生日期
phone            电话
email            邮箱
address          地址
insurance_id     医保编号
blood_type       血型
created_at       创建时间
```

### 3. doctors（医生表）
```
doctor_id (PK)   医生ID
full_name        姓名
email            邮箱
phone            电话
specialty        专长
department_id (FK -> departments)  科室ID
hire_date        入职日期
salary           工资
status           状态
created_at       创建时间
```

### 4. appointments（预约记录表）
```
appointment_id (PK)  预约ID
patient_id (FK -> patients)     患者ID
doctor_id (FK -> doctors)       医生ID
appointment_date    预约时间
status              状态 (completed/scheduled/cancelled/no_show)
reason              原因
notes               备注
created_at          创建时间
```

### 5. medical_records（医疗记录表）
```
record_id (PK)   记录ID
appointment_id (FK -> appointments)  预约ID
patient_id (FK -> patients)  患者ID
doctor_id (FK -> doctors)    医生ID
visit_date       就诊日期
diagnosis        诊断
symptoms         症状
treatment        治疗方案
notes            备注
created_at       创建时间
```

### 6. prescriptions（处方表）
```
prescription_id (PK)  处方ID
record_id (FK -> medical_records)  医疗记录ID
patient_id (FK -> patients)  患者ID
doctor_id (FK -> doctors)    医生ID
prescription_date  处方日期
diagnosis          诊断
notes              备注
created_at         创建时间
```

### 7. prescription_items（处方药品明细表）
```
item_id (PK)  明细ID
prescription_id (FK -> prescriptions)  处方ID
medication_name  药品名称
dosage           剂量
frequency        服用频率
duration         疗程
quantity         数量
price            单价
instructions     用法说明
```

## 表关系

```
departments 1:N doctors
patients 1:N appointments
patients 1:N medical_records
patients 1:N prescriptions
doctors 1:N appointments
doctors 1:N medical_records
doctors 1:N prescriptions
appointments 1:1 medical_records
medical_records 1:N prescriptions
prescriptions 1:N prescription_items
```

## 数据生成特点

- 使用 faker 生成真实姓名、地址、联系方式
- 年龄分布合理，覆盖各年龄段
- 医生工资与职称挂钩
- 不同科室患者数量存在差异
- 日期覆盖近5年
- 药品使用真实常见药物名称
- 所有外键有效，无孤立记录

## 示例 SQL 查询

### 单表查询
```sql
SELECT * FROM patients LIMIT 10;
```

### JOIN 查询
```sql
SELECT p.full_name, d.full_name AS doctor_name, a.appointment_date
FROM appointments a
JOIN patients p ON a.patient_id = p.patient_id
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.status = 'completed';
```

### 聚合查询
```sql
SELECT d.department_name, COUNT(*) AS doctor_count
FROM doctors doc
JOIN departments d ON doc.department_id = d.department_id
GROUP BY d.department_name;
```

### 子查询
```sql
SELECT full_name
FROM patients
WHERE patient_id IN (
    SELECT patient_id FROM appointments
    GROUP BY patient_id
    HAVING COUNT(*) > (SELECT AVG(cnt) FROM (SELECT COUNT(*) AS cnt FROM appointments GROUP BY patient_id))
);
```

### 时间范围查询
```sql
SELECT * FROM appointments
WHERE appointment_date BETWEEN '2024-01-01' AND '2024-12-31';
```
