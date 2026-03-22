from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EvidenceType(str, Enum):
    """证据类型枚举"""
    RISK = "risk"  # 风险证据
    BENEFIT = "benefit"  # 受益证据
    CONTRAINDICATION = "contraindication"  # 禁忌证据
    INTERACTION = "interaction"  # 相互作用证据
    DOSAGE = "dosage"  # 剂量相关证据
    ALLERGY = "allergy"  # 过敏证据
    GUIDELINE = "guideline"  # 指南证据
    CLINICAL_RATIONALE = "clinical_rationale"  # 临床依据


class EvidenceSeverity(str, Enum):
    """证据严重程度枚举"""
    CRITICAL = "critical"  # 致命/严重
    HIGH = "high"  # 高风险
    MODERATE = "moderate"  # 中等风险
    LOW = "low"  # 低风险
    INFO = "info"  # 信息性


class Evidence(BaseModel):
    """证据模型 - 用于存储起诉方和辩护方提起的证据"""

    evidence_id: str = Field(..., description="证据唯一标识")
    order_id: str = Field(..., description="关联医嘱ID")
    evidence_type: EvidenceType = Field(..., description="证据类型")

    # 证据内容
    title: str = Field(..., description="证据标题")
    description: str = Field(..., description="证据详细描述")
    source: str | None = Field(None, description="证据来源(指南/文献/药品说明书等)")
    source_reference: str | None = Field(None, description="来源引用(具体条款/页码)")

    # 证据评估
    severity: EvidenceSeverity = Field(EvidenceSeverity.MODERATE, description="严重程度")
    score: float = Field(0.0, ge=-10.0, le=10.0, description="证据评分(-10到10)")

    # 证据归属
    party: str = Field(..., description="提出方(prosecutor/defense/judge)")
    is_rebutted: bool = Field(False, description="是否已被反驳")

    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")

    # 关联信息
    related_evidence: list[str] = Field(default_factory=list, description="关联证据ID列表")
    tags: list[str] = Field(default_factory=list, description="标签")

    # 扩展字段
    extra: dict[str, Any] = Field(default_factory=dict, description="额外扩展字段")

    class Config:
        json_schema_extra = {
            "example": {
                "evidence_id": "EV20240001",
                "order_id": "ORD20240001",
                "evidence_type": "risk",
                "title": "剂量超出最大安全剂量",
                "description": "阿莫西林日剂量3000mg超出推荐最大剂量1500mg的2倍",
                "source": "药品说明书",
                "source_reference": "【用法用量】项",
                "severity": "high",
                "score": -7.5,
                "party": "prosecutor",
                "is_rebutted": False,
                "tags": ["剂量", "超剂量", "安全"]
            }
        }


class EvidenceBundle(BaseModel):
    """证据包 - 整合一组相关证据"""

    bundle_id: str = Field(..., description="证据包ID")
    order_id: str = Field(..., description="关联医嘱ID")
    bundle_type: str = Field(..., description="证据包类型(prosecution/defense/joint)")

    # 证据列表
    evidences: list[Evidence] = Field(default_factory=list, description="包含的证据列表")

    # 汇总信息
    total_score: float = Field(0.0, description="证据包总分")
    severity_summary: dict[str, int] = Field(default_factory=dict, description="严重程度汇总")
    has_rebuttal: bool = Field(False, description="是否存在反驳证据")

    class Config:
        json_schema_extra = {
            "example": {
                "bundle_id": "EB20240001",
                "order_id": "ORD20240001",
                "bundle_type": "prosecution",
                "evidences": [],
                "total_score": -12.5,
                "severity_summary": {"critical": 0, "high": 2, "moderate": 1, "low": 0, "info": 1}
            }
        }
