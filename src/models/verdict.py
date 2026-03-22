from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VerdictDecision(str, Enum):
    """裁决决定枚举"""
    APPROVED = "approved"  # 批准
    REJECTED = "rejected"  # 拒绝
    MODIFIED = "modified"  # 建议修改
    CONDITIONAL = "conditional"  # 有条件批准
    DEFERRED = "deferred"  # 暂缓


class VerdictReasoning(str, Enum):
    """裁决理由枚举"""
    SAFE = "safe"  # 安全有效
    CLINICALLY_JUSTIFIED = "clinically_justified"  # 临床合理
    DOSE_ADJUSTED = "dose_adjusted"  # 需调整剂量
    ROUTE_ADJUSTED = "route_adjusted"  # 需调整途径
    MONITORING_REQUIRED = "monitoring_required"  # 需监测
    ALTERNATIVE_RECOMMENDED = "alternative_recommended"  # 建议替代
    CONTRAINDICATED = "contraindicated"  # 禁忌
    RISK_BENEFIT_UNFAVORABLE = "risk_benefit_unfavorable"  # 风险大于收益


class Recommendation(BaseModel):
    """建议模型"""

    recommendation_id: str = Field(..., description="建议ID")
    order_id: str = Field(..., description="关联医嘱ID")
    recommendation_type: str = Field(..., description="建议类型")

    # 建议内容
    title: str = Field(..., description="建议标题")
    description: str = Field(..., description="建议详细描述")
    priority: str = Field("medium", description="优先级(high/medium/low)")

    # 替代方案（如果有）
    alternative_item: str | None = Field(None, description="替代药品/项目")
    alternative_dosage: str | None = Field(None, description="替代剂量")
    alternative_route: str | None = Field(None, description="替代途径")
    alternative_frequency: str | None = Field(None, description="替代频率")

    # 附加建议
    requires_monitoring: bool = Field(False, description="是否需要监测")
    monitoring_items: list[str] = Field(default_factory=list, description="监测项目")
    follow_up_required: bool = Field(False, description="是否需要随访")
    follow_up_days: int | None = Field(None, description="随访天数")


class Verdict(BaseModel):
    """裁决结果模型 - 法官的最终裁决"""

    verdict_id: str = Field(..., description="裁决ID")
    order_id: str = Field(..., description="关联医嘱ID")
    patient_id: str = Field(..., description="患者ID")

    # 裁决决定
    decision: VerdictDecision = Field(..., description="裁决决定")
    reasoning: list[VerdictReasoning] = Field(default_factory=list, description="裁决理由")

    # 裁决详情
    summary: str = Field(..., description="裁决摘要")
    detailed_reasoning: str = Field(..., description="详细推理过程")

    # 证据权衡
    prosecution_score: float = Field(0.0, description="起诉方总分")
    defense_score: float = Field(0.0, description="辩护方总分")
    net_score: float = Field(0.0, description="净得分(辩护-起诉)")

    # 证据计数
    prosecution_evidence_count: int = Field(0, description="起诉方证据数量")
    defense_evidence_count: int = Field(0, description="辩护方证据数量")

    # 建议
    recommendations: list[Recommendation] = Field(default_factory=list, description="建议列表")
    has_conditional_approval: bool = Field(False, description="是否有条件批准")
    conditions: list[str] = Field(default_factory=list, description="批准条件")

    # 风险等级
    risk_level: str = Field("low", description="风险等级(low/moderate/high/critical)")
    risk_factors: list[str] = Field(default_factory=list, description="风险因素列表")

    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now, description="裁决时间")
    judge_name: str = Field("AI Judge", description="裁决者名称")

    # 审判信息
    trial_duration_seconds: float | None = Field(None, description="审判耗时(秒)")

    # 扩展字段
    extra: dict[str, Any] = Field(default_factory=dict, description="额外扩展字段")

    class Config:
        json_schema_extra = {
            "example": {
                "verdict_id": "V20240001",
                "order_id": "ORD20240001",
                "patient_id": "P20240001",
                "decision": "conditional",
                "reasoning": ["dose_adjusted", "monitoring_required"],
                "summary": "有条件批准，建议调整剂量并加强监测",
                "detailed_reasoning": "虽然该用药方案在临床上具有一定合理性，但存在剂量偏高的问题...",
                "prosecution_score": -8.5,
                "defense_score": 6.2,
                "net_score": -2.3,
                "prosecution_evidence_count": 3,
                "defense_evidence_count": 2,
                "recommendations": [],
                "has_conditional_approval": True,
                "conditions": ["调整剂量至500mg/次", "每日监测血压"],
                "risk_level": "moderate",
                "risk_factors": ["老年患者", "肾功能轻度受损"]
            }
        }


class TrialRecord(BaseModel):
    """审判记录 - 完整记录一次审判的全过程"""

    trial_id: str = Field(..., description="审判记录ID")
    order_id: str = Field(..., description="关联医嘱ID")
    patient_id: str = Field(..., description="患者ID")

    # 阶段时间戳
    trial_start_time: datetime = Field(default_factory=datetime.now, description="审判开始时间")
    prosecution_end_time: datetime | None = Field(None, description="起诉阶段结束时间")
    defense_end_time: datetime | None = Field(None, description="辩护阶段结束时间")
    trial_end_time: datetime | None = Field(None, description="审判结束时间")

    # 各方论点
    prosecution_opening: str = Field("", description="起诉方开场陈述")
    defense_opening: str = Field("", description="辩护方开场陈述")
    prosecution_evidence_bundle: dict[str, Any] | None = Field(None, description="起诉方证据包")
    defense_evidence_bundle: dict[str, Any] | None = Field(None, description="辩护方证据包")
    prosecution_closing: str = Field("", description="起诉方结案陈词")
    defense_closing: str = Field("", description="辩护方结案陈词")

    # 最终裁决
    verdict: Verdict | None = Field(None, description="最终裁决")

    # 元信息
    model_used: str | None = Field(None, description="使用的LLM模型")
    total_tokens_used: int = Field(0, description="总token消耗")
    estimated_cost: float | None = Field(None, description="估算成本(USD)")

    class Config:
        json_schema_extra = {
            "example": {
                "trial_id": "TR20240001",
                "order_id": "ORD20240001",
                "patient_id": "P20240001",
                "trial_start_time": "2024-01-15T10:00:00",
                "prosecution_end_time": "2024-01-15T10:01:30",
                "defense_end_time": "2024-01-15T10:03:00",
                "trial_end_time": "2024-01-15T10:05:00",
                "verdict": None,
                "model_used": "claude-opus-4-5",
                "total_tokens_used": 5000,
                "estimated_cost": 0.15
            }
        }
