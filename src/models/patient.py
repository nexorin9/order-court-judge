from datetime import date

from pydantic import BaseModel, Field


class Patient(BaseModel):
    """患者信息模型"""

    patient_id: str = Field(..., description="患者唯一标识")
    name: str = Field(..., description="患者姓名")
    age: int = Field(..., ge=0, le=150, description="年龄")
    gender: str = Field(..., pattern="^(男|女|其他)$", description="性别")
    weight: float | None = Field(None, ge=0, description="体重(kg)")
    height: float | None = Field(None, ge=0, description="身高(cm)")
    blood_type: str | None = Field(None, description="血型")
    diagnosis: str | None = Field(None, description="主要诊断")
    diagnosis_date: date | None = Field(None, description="诊断日期")
    department: str | None = Field(None, description="科室")
    ward: str | None = Field(None, description="病区")
    bed_number: str | None = Field(None, description="床号")
    admission_date: date | None = Field(None, description="入院日期")

    # 过敏史
    allergies: list[str] = Field(default_factory=list, description="过敏史")
    allergic_reactions: dict[str, str] = Field(default_factory=dict, description="过敏反应描述")

    # 特殊状态
    is_pregnant: bool = Field(False, description="是否孕期")
    is_breastfeeding: bool = Field(False, description="是否哺乳期")
    is_elderly: bool = Field(False, description="是否老年患者(>=65岁)")
    is_pediatric: bool = Field(False, description="是否儿童患者(<18岁)")

    # 肝肾功能
    liver_function: str | None = Field(None, description="肝功能状态(normal/mild/moderate/severe)")
    kidney_function: str | None = Field(None, description="肾功能状态(normal/mild/moderate/severe/severe_esrd)")

    # 基础疾病
    comorbidities: list[str] = Field(default_factory=list, description="基础疾病列表")
    comorbidities_codes: dict[str, str] = Field(default_factory=dict, description="疾病编码映射(ICD-10)")

    # 既往史
    surgical_history: list[str] = Field(default_factory=list, description="手术史")
    family_history: list[str] = Field(default_factory=list, description="家族史")

    class Config:
        json_schema_extra = {
            "example": {
                "patient_id": "P20240001",
                "name": "张三",
                "age": 65,
                "gender": "男",
                "weight": 70.0,
                "height": 170.0,
                "blood_type": "O",
                "diagnosis": "社区获得性肺炎",
                "department": "呼吸内科",
                "ward": "呼吸内科病区",
                "bed_number": "12床",
                "allergies": ["青霉素", "磺胺类"],
                "allergic_reactions": {"青霉素": "皮疹", "磺胺类": "瘙痒"},
                "is_pregnant": False,
                "is_breastfeeding": False,
                "is_elderly": True,
                "is_pediatric": False,
                "liver_function": "normal",
                "kidney_function": "mild",
                "comorbidities": ["高血压", "2型糖尿病"],
                "comorbidities_codes": {"高血压": "I10", "2型糖尿病": "E11.9"}
            }
        }
