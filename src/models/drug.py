
from pydantic import BaseModel, Field


class Drug(BaseModel):
    """药品信息模型"""

    name: str = Field(..., description="药品通用名称")
    generic_name: str | None = Field(None, description="药品通用名（学名）")
    brand_name: str | None = Field(None, description="商品名/品牌名")
    dosage_form: str | None = Field(None, description="剂型（片剂、胶囊、注射液等）")
    specification: str | None = Field(None, description="规格（如 500mg/片）")
    unit: str = Field(..., description="单位（mg、ml、IU等）")
    default_route: str | None = Field(None, description="默认给药途径")
    default_frequency: str | None = Field(None, description="默认给药频率")
    min_single_dose: float | None = Field(None, description="单次最小剂量")
    max_single_dose: float | None = Field(None, description="单次最大剂量")
    daily_max_dose: float | None = Field(None, description="日最大剂量")
    contraindications: list[str] = Field(default_factory=list, description="禁忌症列表")
    interactions: list[str] = Field(default_factory=list, description="药物相互作用列表")
    category: str | None = Field(None, description="药品分类（抗生素、止痛药等）")
    is_antibiotic: bool = Field(False, description="是否为抗生素")
    is_high_risk: bool = Field(False, description="是否为高危药品")
    storage_conditions: str | None = Field(None, description="储存条件")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "阿莫西林",
                "generic_name": "Amoxicillin",
                "brand_name": "阿莫西林胶囊",
                "dosage_form": "胶囊",
                "specification": "250mg/粒",
                "unit": "mg",
                "default_route": "口服",
                "default_frequency": "每日3次",
                "min_single_dose": 250.0,
                "max_single_dose": 500.0,
                "daily_max_dose": 1500.0,
                "contraindications": ["青霉素过敏"],
                "interactions": ["华法林"],
                "category": "抗生素",
                "is_antibiotic": True,
                "is_high_risk": False
            }
        }
