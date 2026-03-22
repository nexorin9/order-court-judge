from datetime import date, time
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class OrderStatus(str, Enum):
    """医嘱状态枚举"""
    PENDING = "pending"  # 待审核
    APPROVED = "approved"  # 已通过
    REJECTED = "rejected"  # 已拒绝
    MODIFIED = "modified"  # 已修改
    CANCELLED = "cancelled"  # 已取消


class OrderType(str, Enum):
    """医嘱类型枚举"""
    PHARMACY = "pharmacy"  # 药学医嘱
    LAB = "lab"  # 检验医嘱
    IMAGING = "imaging"  # 影像医嘱
    TREATMENT = "treatment"  # 治疗医嘱
    NURSING = "nursing"  # 护理医嘱
    DIET = "diet"  # 饮食医嘱


class Route(str, Enum):
    """给药途径枚举"""
    ORAL = "口服"  # 口服
    IV = "静脉注射"  # 静脉注射
    IM = "肌肉注射"  # 肌肉注射
    SC = "皮下注射"  # 皮下注射
    TOPICAL = "外用"  # 外用
    INHALATION = "吸入"  # 吸入
    RECTAL = "直肠给药"  # 直肠给药


class Frequency(str, Enum):
    """给药频率枚举"""
    QD = "每日1次"  # 每日1次
    BID = "每日2次"  # 每日2次
    TID = "每日3次"  # 每日3次
    QID = "每日4次"  # 每日4次
    Q12H = "每12小时1次"  # 每12小时1次
    Q8H = "每8小时1次"  # 每8小时1次
    Q6H = "每6小时1次"  # 每6小时1次
    Q4H = "每4小时1次"  # 每4小时1次
    PRN = "必要时"  # 必要时
    STAT = "立即"  # 立即


class Order(BaseModel):
    """医嘱数据模型"""

    order_id: str = Field(..., description="医嘱唯一标识")
    patient_id: str = Field(..., description="患者ID")
    patient_name: str | None = Field(None, description="患者姓名")

    # 药品/项目信息
    item_type: str = Field(..., description="项目类型(药品/检验/检查/治疗)")
    item_name: str = Field(..., description="项目名称")
    item_code: str | None = Field(None, description="项目编码")

    # 剂量信息
    dosage: float | None = Field(None, description="单次剂量")
    dosage_unit: str | None = Field(None, description="剂量单位")
    quantity: int | None = Field(1, description="数量")
    quantity_unit: str | None = Field(None, description="数量单位")

    # 用法信息
    route: str | None = Field(None, description="给药途径")
    frequency: str | None = Field(None, description="给药频率")
    duration: str | None = Field(None, description="疗程")
    duration_days: int | None = Field(None, ge=0, description="疗程天数")

    # 医生信息
    doctor_name: str = Field(..., description="开嘱医生姓名")
    doctor_id: str | None = Field(None, description="开嘱医生ID")
    department: str | None = Field(None, description="开嘱科室")

    # 时间信息
    order_date: date = Field(..., description="开嘱日期")
    order_time: time | None = Field(None, description="开嘱时间")
    start_date: date | None = Field(None, description="开始日期")
    end_date: date | None = Field(None, description="结束日期")

    # 状态信息
    status: OrderStatus = Field(OrderStatus.PENDING, description="医嘱状态")
    order_type: str | None = Field(None, description="医嘱分类")

    # 附加信息
    diagnosis: str | None = Field(None, description="诊断")
    indication: str | None = Field(None, description="用药目的/适应症")
    instructions: str | None = Field(None, description="特殊说明")
    notes: str | None = Field(None, description="备注")

    # 关联医嘱
    parent_order_id: str | None = Field(None, description="关联主医嘱ID")
    related_orders: list[str] = Field(default_factory=list, description="关联医嘱列表")

    # 皮试相关
    requires_skin_test: bool = Field(False, description="是否需要皮试")
    skin_test_result: str | None = Field(None, description="皮试结果(阴性/阳性)")
    has_allergy_record: bool = Field(False, description="是否有过敏记录")

    # 费用信息
    unit_price: float | None = Field(None, description="单价")
    total_price: float | None = Field(None, description="总价")

    # 附加字段
    extra: dict[str, Any] = Field(default_factory=dict, description="额外扩展字段")

    class Config:
        json_schema_extra = {
            "example": {
                "order_id": "ORD20240001",
                "patient_id": "P20240001",
                "patient_name": "张三",
                "item_type": "药品",
                "item_name": "阿莫西林胶囊",
                "item_code": "D001",
                "dosage": 500.0,
                "dosage_unit": "mg",
                "quantity": 12,
                "quantity_unit": "粒",
                "route": "口服",
                "frequency": "每日3次",
                "duration": "7天",
                "duration_days": 7,
                "doctor_name": "李医生",
                "doctor_id": "D001",
                "department": "呼吸内科",
                "order_date": "2024-01-15",
                "order_time": "09:30:00",
                "status": "pending",
                "order_type": "pharmacy",
                "diagnosis": "社区获得性肺炎",
                "indication": "抗感染治疗",
                "requires_skin_test": True,
                "skin_test_result": None,
                "has_allergy_record": False
            }
        }
