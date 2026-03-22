"""单元测试 - 数据模型"""

import os
import sys
from datetime import date

import pytest
from pydantic import ValidationError

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from models.drug import Drug
from models.evidence import Evidence, EvidenceBundle, EvidenceSeverity, EvidenceType
from models.order import Frequency, Order, OrderStatus, OrderType, Route
from models.patient import Patient
from models.verdict import Recommendation, TrialRecord, Verdict, VerdictDecision, VerdictReasoning


class TestOrderModel:
    """测试 Order 医嘱数据模型"""

    def test_order_creation_valid(self):
        """测试有效医嘱创建"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
            status=OrderStatus.PENDING,
        )
        assert order.order_id == "ORD001"
        assert order.patient_id == "P001"
        assert order.item_name == "阿莫西林"
        assert order.dosage == 500.0
        assert order.status == OrderStatus.PENDING

    def test_order_default_status(self):
        """测试默认状态为待审核"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            doctor_name="李医生",
            order_date=date.today(),
        )
        assert order.status == OrderStatus.PENDING

    def test_order_quantity_default(self):
        """测试数量默认为1"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            doctor_name="李医生",
            order_date=date.today(),
        )
        assert order.quantity == 1

    def test_order_missing_required_field(self):
        """测试缺少必填字段"""
        with pytest.raises(ValidationError) as exc_info:
            Order(
                order_id="ORD001",
                patient_id="P001",
                item_type="药品",
                # item_name 缺失
                doctor_name="李医生",
                order_date=date.today(),
            )
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("item_name",) for e in errors)

    def test_order_status_enum(self):
        """测试医嘱状态枚举"""
        assert OrderStatus.PENDING.value == "pending"
        assert OrderStatus.APPROVED.value == "approved"
        assert OrderStatus.REJECTED.value == "rejected"
        assert OrderStatus.MODIFIED.value == "modified"
        assert OrderStatus.CANCELLED.value == "cancelled"

    def test_order_type_enum(self):
        """测试医嘱类型枚举"""
        assert OrderType.PHARMACY.value == "pharmacy"
        assert OrderType.LAB.value == "lab"
        assert OrderType.IMAGING.value == "imaging"
        assert OrderType.TREATMENT.value == "treatment"
        assert OrderType.NURSING.value == "nursing"
        assert OrderType.DIET.value == "diet"

    def test_route_enum(self):
        """测试给药途径枚举"""
        assert Route.ORAL.value == "口服"
        assert Route.IV.value == "静脉注射"
        assert Route.IM.value == "肌肉注射"
        assert Route.SC.value == "皮下注射"

    def test_frequency_enum(self):
        """测试给药频率枚举"""
        assert Frequency.QD.value == "每日1次"
        assert Frequency.BID.value == "每日2次"
        assert Frequency.TID.value == "每日3次"
        assert Frequency.QID.value == "每日4次"
        assert Frequency.PRN.value == "必要时"
        assert Frequency.STAT.value == "立即"

    def test_order_duration_days_validation(self):
        """测试疗程天数非负验证"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            doctor_name="李医生",
            order_date=date.today(),
            duration_days=7,
        )
        assert order.duration_days == 7

    def test_order_duration_days_invalid(self):
        """测试疗程天数负数应报错"""
        with pytest.raises(ValidationError):
            Order(
                order_id="ORD001",
                patient_id="P001",
                item_type="药品",
                item_name="阿莫西林",
                doctor_name="李医生",
                order_date=date.today(),
                duration_days=-1,
            )

    def test_order_skin_test_fields(self):
        """测试皮试相关字段"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="青霉素",
            doctor_name="李医生",
            order_date=date.today(),
            requires_skin_test=True,
            skin_test_result="阴性",
        )
        assert order.requires_skin_test is True
        assert order.skin_test_result == "阴性"

    def test_order_to_dict(self):
        """测试医嘱转字典"""
        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            doctor_name="李医生",
            order_date=date.today(),
        )
        data = order.model_dump()
        assert isinstance(data, dict)
        assert data["order_id"] == "ORD001"


class TestPatientModel:
    """测试 Patient 患者信息模型"""

    def test_patient_creation_valid(self):
        """测试有效患者创建"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            weight=70.0,
            height=170.0,
        )
        assert patient.patient_id == "P001"
        assert patient.name == "张三"
        assert patient.age == 65
        assert patient.gender == "男"

    def test_patient_gender_validation_valid(self):
        """测试性别验证-有效值"""
        for gender in ["男", "女", "其他"]:
            patient = Patient(
                patient_id="P001",
                name="张三",
                age=30,
                gender=gender,
            )
            assert patient.gender == gender

    def test_patient_gender_validation_invalid(self):
        """测试性别验证-无效值"""
        with pytest.raises(ValidationError):
            Patient(
                patient_id="P001",
                name="张三",
                age=30,
                gender="未知",
            )

    def test_patient_age_validation(self):
        """测试年龄范围验证"""
        # 有效范围
        patient = Patient(patient_id="P001", name="张三", age=0, gender="男")
        assert patient.age == 0

        patient = Patient(patient_id="P001", name="张三", age=150, gender="男")
        assert patient.age == 150

        # 无效范围
        with pytest.raises(ValidationError):
            Patient(patient_id="P001", name="张三", age=-1, gender="男")

        with pytest.raises(ValidationError):
            Patient(patient_id="P001", name="张三", age=151, gender="男")

    def test_patient_weight_height_optional(self):
        """测试体重身高可选"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )
        assert patient.weight is None
        assert patient.height is None

    def test_patient_allergies(self):
        """测试过敏史"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
            allergies=["青霉素", "磺胺类"],
            allergic_reactions={"青霉素": "皮疹", "磺胺类": "瘙痒"},
        )
        assert len(patient.allergies) == 2
        assert "青霉素" in patient.allergies
        assert patient.allergic_reactions["青霉素"] == "皮疹"

    def test_patient_special_status(self):
        """测试特殊状态"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=70,
            gender="男",
            is_pregnant=False,
            is_breastfeeding=False,
            is_elderly=True,
            is_pediatric=False,
        )
        assert patient.is_elderly is True
        assert patient.is_pediatric is False

    def test_patient_liver_kidney_function(self):
        """测试肝肾功能"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            liver_function="mild",
            kidney_function="moderate",
        )
        assert patient.liver_function == "mild"
        assert patient.kidney_function == "moderate"

    def test_patient_comorbidities(self):
        """测试基础疾病"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            comorbidities=["高血压", "2型糖尿病"],
            comorbidities_codes={"高血压": "I10", "2型糖尿病": "E11.9"},
        )
        assert len(patient.comorbidities) == 2
        assert patient.comorbidities_codes["高血压"] == "I10"

    def test_patient_required_fields(self):
        """测试必填字段"""
        with pytest.raises(ValidationError):
            Patient(
                patient_id="P001",
                name="张三",
                # age 缺失
                gender="男",
            )

    def test_patient_to_dict(self):
        """测试患者转字典"""
        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )
        data = patient.model_dump()
        assert isinstance(data, dict)
        assert data["patient_id"] == "P001"


class TestDrugModel:
    """测试 Drug 药品信息模型"""

    def test_drug_creation_valid(self):
        """测试有效药品创建"""
        drug = Drug(
            name="阿莫西林",
            unit="mg",
        )
        assert drug.name == "阿莫西林"
        assert drug.unit == "mg"

    def test_drug_with_full_info(self):
        """测试完整药品信息"""
        drug = Drug(
            name="阿莫西林",
            generic_name="Amoxicillin",
            brand_name="阿莫西林胶囊",
            dosage_form="胶囊",
            specification="250mg/粒",
            unit="mg",
            default_route="口服",
            default_frequency="每日3次",
            min_single_dose=250.0,
            max_single_dose=500.0,
            daily_max_dose=1500.0,
            contraindications=["青霉素过敏"],
            interactions=["华法林"],
            category="抗生素",
            is_antibiotic=True,
            is_high_risk=False,
        )
        assert drug.generic_name == "Amoxicillin"
        assert drug.min_single_dose == 250.0
        assert drug.max_single_dose == 500.0
        assert drug.daily_max_dose == 1500.0
        assert "青霉素过敏" in drug.contraindications
        assert drug.is_antibiotic is True

    def test_drug_optional_fields(self):
        """测试可选字段默认为空"""
        drug = Drug(
            name="阿莫西林",
            unit="mg",
        )
        assert drug.generic_name is None
        assert drug.contraindications == []
        assert drug.interactions == []
        assert drug.is_antibiotic is False
        assert drug.is_high_risk is False

    def test_drug_dose_range(self):
        """测试剂量范围"""
        drug = Drug(
            name="阿莫西林",
            unit="mg",
            min_single_dose=250.0,
            max_single_dose=500.0,
            daily_max_dose=1500.0,
        )
        assert drug.min_single_dose < drug.max_single_dose
        assert drug.max_single_dose <= drug.daily_max_dose

    def test_drug_to_dict(self):
        """测试药品转字典"""
        drug = Drug(
            name="阿莫西林",
            unit="mg",
        )
        data = drug.model_dump()
        assert isinstance(data, dict)
        assert data["name"] == "阿莫西林"


class TestEvidenceModel:
    """测试 Evidence 证据模型"""

    def test_evidence_creation_valid(self):
        """测试有效证据创建"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="剂量超限",
            description="日剂量超出最大安全剂量",
            party="prosecutor",
        )
        assert evidence.evidence_id == "EV001"
        assert evidence.evidence_type == EvidenceType.RISK
        assert evidence.party == "prosecutor"

    def test_evidence_type_enum(self):
        """测试证据类型枚举"""
        assert EvidenceType.RISK.value == "risk"
        assert EvidenceType.BENEFIT.value == "benefit"
        assert EvidenceType.CONTRAINDICATION.value == "contraindication"
        assert EvidenceType.INTERACTION.value == "interaction"
        assert EvidenceType.DOSAGE.value == "dosage"
        assert EvidenceType.ALLERGY.value == "allergy"
        assert EvidenceType.GUIDELINE.value == "guideline"
        assert EvidenceType.CLINICAL_RATIONALE.value == "clinical_rationale"

    def test_evidence_severity_enum(self):
        """测试证据严重程度枚举"""
        assert EvidenceSeverity.CRITICAL.value == "critical"
        assert EvidenceSeverity.HIGH.value == "high"
        assert EvidenceSeverity.MODERATE.value == "moderate"
        assert EvidenceSeverity.LOW.value == "low"
        assert EvidenceSeverity.INFO.value == "info"

    def test_evidence_default_severity(self):
        """测试默认严重程度为中等"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
        )
        assert evidence.severity == EvidenceSeverity.MODERATE

    def test_evidence_score_range(self):
        """测试证据评分范围"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            score=5.0,
        )
        assert evidence.score == 5.0

    def test_evidence_score_validation(self):
        """测试证据评分范围验证"""
        # 有效范围
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            score=-10.0,
        )
        assert evidence.score == -10.0

        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            score=10.0,
        )
        assert evidence.score == 10.0

        # 超出范围应报错
        with pytest.raises(ValidationError):
            Evidence(
                evidence_id="EV001",
                order_id="ORD001",
                evidence_type=EvidenceType.RISK,
                title="测试",
                description="测试证据",
                party="prosecutor",
                score=15.0,
            )

    def test_evidence_rebuttal(self):
        """测试证据反驳状态"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            is_rebutted=False,
        )
        assert evidence.is_rebutted is False

    def test_evidence_related_evidence(self):
        """测试关联证据"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            related_evidence=["EV002", "EV003"],
        )
        assert len(evidence.related_evidence) == 2

    def test_evidence_tags(self):
        """测试证据标签"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            tags=["剂量", "超剂量"],
        )
        assert "剂量" in evidence.tags

    def test_evidence_extra_field(self):
        """测试额外扩展字段"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="测试",
            description="测试证据",
            party="prosecutor",
            extra={"custom_field": "custom_value"},
        )
        assert evidence.extra["custom_field"] == "custom_value"


class TestEvidenceBundleModel:
    """测试 EvidenceBundle 证据包模型"""

    def test_evidence_bundle_creation(self):
        """测试证据包创建"""
        bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
        )
        assert bundle.bundle_id == "EB001"
        assert bundle.bundle_type == "prosecution"
        assert bundle.evidences == []

    def test_evidence_bundle_with_evidences(self):
        """测试带证据的证据包"""
        evidence1 = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="证据1",
            description="测试证据1",
            party="prosecutor",
        )
        evidence2 = Evidence(
            evidence_id="EV002",
            order_id="ORD001",
            evidence_type=EvidenceType.DOSAGE,
            title="证据2",
            description="测试证据2",
            party="prosecutor",
        )

        bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[evidence1, evidence2],
        )
        assert len(bundle.evidences) == 2
        assert bundle.total_score == 0.0

    def test_evidence_bundle_severity_summary(self):
        """测试证据包严重程度汇总"""
        bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            severity_summary={"critical": 1, "high": 2, "moderate": 3},
        )
        assert bundle.severity_summary["critical"] == 1
        assert bundle.severity_summary["high"] == 2


class TestVerdictModel:
    """测试 Verdict 裁决结果模型"""

    def test_verdict_creation_valid(self):
        """测试有效裁决创建"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.APPROVED,
            summary="安全有效",
            detailed_reasoning="经审查，该医嘱符合用药规范",
            prosecution_score=-5.0,
            defense_score=8.0,
            net_score=3.0,
        )
        assert verdict.verdict_id == "V001"
        assert verdict.decision == VerdictDecision.APPROVED
        assert verdict.net_score == 3.0

    def test_verdict_decision_enum(self):
        """测试裁决决定枚举"""
        assert VerdictDecision.APPROVED.value == "approved"
        assert VerdictDecision.REJECTED.value == "rejected"
        assert VerdictDecision.MODIFIED.value == "modified"
        assert VerdictDecision.CONDITIONAL.value == "conditional"
        assert VerdictDecision.DEFERRED.value == "deferred"

    def test_verdict_reasoning_enum(self):
        """测试裁决理由枚举"""
        assert VerdictReasoning.SAFE.value == "safe"
        assert VerdictReasoning.CLINICALLY_JUSTIFIED.value == "clinically_justified"
        assert VerdictReasoning.DOSE_ADJUSTED.value == "dose_adjusted"
        assert VerdictReasoning.CONTRAINDICATED.value == "contraindicated"
        assert VerdictReasoning.RISK_BENEFIT_UNFAVORABLE.value == "risk_benefit_unfavorable"

    def test_verdict_default_risk_level(self):
        """测试默认风险等级为低"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.APPROVED,
            summary="安全有效",
            detailed_reasoning="经审查，该医嘱符合用药规范",
        )
        assert verdict.risk_level == "low"

    def test_verdict_with_reasoning(self):
        """测试带理由的裁决"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.CONDITIONAL,
            reasoning=[VerdictReasoning.DOSE_ADJUSTED, VerdictReasoning.MONITORING_REQUIRED],
            summary="有条件批准",
            detailed_reasoning="建议调整剂量并加强监测",
        )
        assert len(verdict.reasoning) == 2
        assert VerdictReasoning.DOSE_ADJUSTED in verdict.reasoning

    def test_verdict_evidence_counts(self):
        """测试证据计数"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.APPROVED,
            summary="安全有效",
            detailed_reasoning="经审查，该医嘱符合用药规范",
            prosecution_evidence_count=3,
            defense_evidence_count=5,
        )
        assert verdict.prosecution_evidence_count == 3
        assert verdict.defense_evidence_count == 5

    def test_verdict_conditional_approval(self):
        """测试有条件批准"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.CONDITIONAL,
            summary="有条件批准",
            detailed_reasoning="需调整剂量",
            has_conditional_approval=True,
            conditions=["调整剂量至500mg/次", "每日监测血压"],
        )
        assert verdict.has_conditional_approval is True
        assert len(verdict.conditions) == 2

    def test_verdict_risk_factors(self):
        """测试风险因素"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.CONDITIONAL,
            summary="有条件批准",
            detailed_reasoning="存在风险因素",
            risk_level="moderate",
            risk_factors=["老年患者", "肾功能轻度受损"],
        )
        assert verdict.risk_level == "moderate"
        assert "老年患者" in verdict.risk_factors

    def test_verdict_default_judge_name(self):
        """测试默认裁决者名称"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.APPROVED,
            summary="安全有效",
            detailed_reasoning="经审查，该医嘱符合用药规范",
        )
        assert verdict.judge_name == "AI Judge"


class TestRecommendationModel:
    """测试 Recommendation 建议模型"""

    def test_recommendation_creation(self):
        """测试建议创建"""
        rec = Recommendation(
            recommendation_id="R001",
            order_id="ORD001",
            recommendation_type="dosage_adjustment",
            title="建议调整剂量",
            description="将剂量调整为500mg/次",
            priority="high",
        )
        assert rec.recommendation_id == "R001"
        assert rec.priority == "high"

    def test_recommendation_alternative(self):
        """测试替代方案"""
        rec = Recommendation(
            recommendation_id="R001",
            order_id="ORD001",
            recommendation_type="alternative",
            title="建议更换药品",
            description="可考虑使用替代药品",
            alternative_item="头孢克肟",
            alternative_dosage="100mg/次",
        )
        assert rec.alternative_item == "头孢克肟"
        assert rec.alternative_dosage == "100mg/次"

    def test_recommendation_monitoring(self):
        """测试监测建议"""
        rec = Recommendation(
            recommendation_id="R001",
            order_id="ORD001",
            recommendation_type="monitoring",
            title="建议加强监测",
            description="需定期监测血压",
            requires_monitoring=True,
            monitoring_items=["血压", "心率"],
            follow_up_required=True,
            follow_up_days=7,
        )
        assert rec.requires_monitoring is True
        assert "血压" in rec.monitoring_items
        assert rec.follow_up_required is True
        assert rec.follow_up_days == 7


class TestTrialRecordModel:
    """测试 TrialRecord 审判记录模型"""

    def test_trial_record_creation(self):
        """测试审判记录创建"""
        record = TrialRecord(
            trial_id="TR001",
            order_id="ORD001",
            patient_id="P001",
        )
        assert record.trial_id == "TR001"
        assert record.prosecution_opening == ""
        assert record.verdict is None

    def test_trial_record_with_verdict(self):
        """测试带裁决的审判记录"""
        verdict = Verdict(
            verdict_id="V001",
            order_id="ORD001",
            patient_id="P001",
            decision=VerdictDecision.APPROVED,
            summary="安全有效",
            detailed_reasoning="经审查，该医嘱符合用药规范",
        )

        record = TrialRecord(
            trial_id="TR001",
            order_id="ORD001",
            patient_id="P001",
            verdict=verdict,
            model_used="claude-opus-4-5",
            total_tokens_used=5000,
        )
        assert record.verdict is not None
        assert record.model_used == "claude-opus-4-5"
        assert record.total_tokens_used == 5000

    def test_trial_record_phase_times(self):
        """测试审判各阶段时间"""
        record = TrialRecord(
            trial_id="TR001",
            order_id="ORD001",
            patient_id="P001",
        )
        assert record.trial_start_time is not None
        assert record.prosecution_end_time is None
        assert record.defense_end_time is None
        assert record.trial_end_time is None

    def test_trial_record_arguments(self):
        """测试审判论点"""
        record = TrialRecord(
            trial_id="TR001",
            order_id="ORD001",
            patient_id="P001",
            prosecution_opening="被告存在超剂量用药行为",
            defense_opening="该用药方案有临床依据",
            prosecution_closing="综上所述，被告用药风险大于收益",
            defense_closing="该用药方案符合最新临床指南",
        )
        assert "超剂量" in record.prosecution_opening
        assert "临床依据" in record.defense_opening


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
