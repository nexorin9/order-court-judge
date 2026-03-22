"""单元测试 - 证据提取引擎"""

import os
import sys
from datetime import date
from unittest.mock import MagicMock

import pytest

# Add src directory to path
src_path = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, src_path)

# Import using full module paths after adding to path
from src.evidence.evidence_extractor import EvidenceExtractionResult, EvidenceExtractor
from src.knowledge.drug_database import (
    Contraindication,
    ContraindicationType,
    DrugDatabase,
    DrugInfo,
    DrugInteraction,
    InteractionSeverity,
)
from src.models.evidence import Evidence, EvidenceSeverity, EvidenceType
from src.models.order import Order
from src.models.patient import Patient


class TestEvidenceExtractorInit:
    """测试 EvidenceExtractor 初始化"""

    def test_init_with_default_drug_database(self):
        """测试使用默认药品知识库初始化"""
        extractor = EvidenceExtractor()
        assert extractor.drug_database is not None
        assert extractor._evidence_counter == 0

    def test_init_with_custom_drug_database(self):
        """测试使用自定义药品知识库初始化"""
        mock_db = MagicMock(spec=DrugDatabase)
        extractor = EvidenceExtractor(drug_database=mock_db)
        assert extractor.drug_database is mock_db


class TestEvidenceScoringAlgorithm:
    """测试证据评分算法"""

    def test_severity_scores_prosecutor(self):
        """测试起诉方严重程度评分映射"""
        extractor = EvidenceExtractor()

        assert extractor.SEVERITY_SCORES[EvidenceSeverity.CRITICAL] == -10.0
        assert extractor.SEVERITY_SCORES[EvidenceSeverity.HIGH] == -7.0
        assert extractor.SEVERITY_SCORES[EvidenceSeverity.MODERATE] == -4.0
        assert extractor.SEVERITY_SCORES[EvidenceSeverity.LOW] == -2.0
        assert extractor.SEVERITY_SCORES[EvidenceSeverity.INFO] == 0.0

    def test_rationale_scores_defense(self):
        """测试辩护方合理性评分映射"""
        extractor = EvidenceExtractor()

        assert extractor.RATIONALE_SCORES[EvidenceSeverity.INFO] == 0.5
        assert extractor.RATIONALE_SCORES[EvidenceSeverity.LOW] == 1.0
        assert extractor.RATIONALE_SCORES[EvidenceSeverity.MODERATE] == 2.0
        assert extractor.RATIONALE_SCORES[EvidenceSeverity.HIGH] == 3.0
        assert extractor.RATIONALE_SCORES[EvidenceSeverity.CRITICAL] == 4.0


class TestEvidenceExtractionResult:
    """测试证据提取结果"""

    def test_result_has_critical_issues(self):
        """测试严重问题检测"""
        result = EvidenceExtractionResult(
            order_id="ORD001",
            patient_id="P001",
            critical_issues_count=1
        )
        assert result.has_critical_issues() is True

    def test_result_no_critical_issues(self):
        """测试无严重问题"""
        result = EvidenceExtractionResult(
            order_id="ORD001",
            patient_id="P001",
            critical_issues_count=0
        )
        assert result.has_critical_issues() is False

    def test_result_has_high_risk_issues(self):
        """测试高风险问题检测"""
        result = EvidenceExtractionResult(
            order_id="ORD001",
            patient_id="P001",
            high_risk_issues_count=2
        )
        assert result.has_high_risk_issues() is True

    def test_result_no_high_risk_issues(self):
        """测试无高风险问题"""
        result = EvidenceExtractionResult(
            order_id="ORD001",
            patient_id="P001",
            high_risk_issues_count=0
        )
        assert result.has_high_risk_issues() is False


class TestAllergyRiskExtraction:
    """测试过敏风险提功能"""

    def test_no_allergy_when_no_patient_allergies(self):
        """测试患者无过敏史时无过敏风险证据"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)
        allergy_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.ALLERGY]
        # 无过敏史时不应该有过敏风险证据（除非需要皮试未做）
        assert len(allergy_evidences) == 0

    def test_allergy_risk_detected(self):
        """测试检测到过敏风险"""
        # Mock drug database to return drug info with matching generic name
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.get_drug.return_value = DrugInfo(
            name="阿莫西林",
            generic_name="青霉素类抗生素",  # 青霉素 in generic name
            unit="mg"
        )
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
            allergies=["青霉素"],
            allergic_reactions={"青霉素": "皮疹"}
        )

        result = extractor.extract(order, patient)
        allergy_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.ALLERGY]

        assert len(allergy_evidences) >= 1
        # 过敏检测应为严重
        allergy_with_penicillin = [e for e in allergy_evidences if "青霉素" in e.title]
        assert len(allergy_with_penicillin) >= 1

    def test_skin_test_required_but_not_done(self):
        """测试需要皮试但未做"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="青霉素",
            dosage=80.0,
            dosage_unit="万单位",
            doctor_name="李医生",
            order_date=date.today(),
            requires_skin_test=True,
            skin_test_result=None  # 未做皮试
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)
        allergy_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.ALLERGY]

        skin_test_evidences = [e for e in allergy_evidences if "皮试" in e.title]
        assert len(skin_test_evidences) >= 1


class TestDosageRiskExtraction:
    """测试剂量风险提取"""

    def test_dosage_in_range_no_risk(self):
        """测试剂量在安全范围内无风险证据"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)
        dosage_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.DOSAGE]
        # 剂量在安全范围内时不应该有剂量风险证据
        assert len(dosage_evidences) == 0


class TestInteractionRiskExtraction:
    """测试药物相互作用风险提取"""

    def test_no_interaction_without_related_orders(self):
        """测试无相关医嘱时无相互作用证据"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="华法林",
            dosage=5.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient, related_orders=[])
        interaction_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.INTERACTION]
        assert len(interaction_evidences) == 0

    def test_interaction_detected_with_related_orders(self):
        """测试有关联医嘱时检测相互作用"""
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.check_interactions.return_value = [
            DrugInteraction(
                drug_a="华法林",
                drug_b="阿司匹林",
                severity=InteractionSeverity.SEVERE,
                description="华法林与阿司匹林合用增加出血风险"
            )
        ]
        extractor = EvidenceExtractor(drug_database=mock_db)

        order1 = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="华法林",
            dosage=5.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        order2 = Order(
            order_id="ORD002",
            patient_id="P001",
            item_type="药品",
            item_name="阿司匹林",
            dosage=100.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order1, patient, related_orders=[order2])
        interaction_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.INTERACTION]

        assert len(interaction_evidences) == 1
        assert interaction_evidences[0].severity == EvidenceSeverity.HIGH


class TestContraindicationExtraction:
    """测试禁忌症风险提取"""

    def test_pregnancy_contraindication_detected(self):
        """测试妊娠期禁忌检测"""
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.check_contraindications.return_value = [
            Contraindication(
                drug_name="沙利度胺",
                type=ContraindicationType.PREGNANCY,
                description="妊娠期禁用"
            )
        ]
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="沙利度胺",
            dosage=50.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=28,
            gender="女",
            is_pregnant=True,
        )

        result = extractor.extract(order, patient)
        contraindication_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.CONTRAINDICATION]

        assert len(contraindication_evidences) >= 1
        preg_evidences = [e for e in contraindication_evidences if "妊娠" in e.title]
        assert len(preg_evidences) == 1
        assert preg_evidences[0].severity == EvidenceSeverity.CRITICAL


class TestRationaleExtraction:
    """测试合理性证据提取"""

    def test_diagnosis_match_evidence(self):
        """测试诊断匹配证据"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
            indication="肺炎",
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
            diagnosis="肺炎",
        )

        result = extractor.extract(order, patient)
        rationale_evidences = [e for e in result.rationale_evidences if e.evidence_type == EvidenceType.CLINICAL_RATIONALE]

        # 检查是否有诊断匹配证据
        match_evidences = [e for e in rationale_evidences if "匹配" in e.title]
        assert len(match_evidences) >= 1

    def test_guideline_basis_evidence(self):
        """测试指南依据证据"""
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.get_drug.return_value = DrugInfo(
            name="阿莫西林",
            category="抗生素",
            is_antibiotic=True
        )
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)
        guideline_evidences = [e for e in result.rationale_evidences if e.evidence_type == EvidenceType.GUIDELINE]

        assert len(guideline_evidences) >= 1
        antibiotic_evidences = [e for e in guideline_evidences if "抗菌药物" in e.title]
        assert len(antibiotic_evidences) == 1


class TestEvidencePriorityOrdering:
    """测试证据优先级排序"""

    def test_critical_evidence_first(self):
        """测试严重证据排在前面"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        if len(result.risk_evidences) > 1:
            # 第一个证据应该是最严重的
            first_severity = result.risk_evidences[0].severity
            priorities = {
                EvidenceSeverity.CRITICAL: 0,
                EvidenceSeverity.HIGH: 1,
                EvidenceSeverity.MODERATE: 2,
                EvidenceSeverity.LOW: 3,
                EvidenceSeverity.INFO: 4,
            }
            first_priority = priorities.get(first_severity, 5)

            for evidence in result.risk_evidences[1:]:
                evidence_priority = priorities.get(evidence.severity, 5)
                assert first_priority <= evidence_priority

    def test_sort_algorithm(self):
        """测试排序算法"""
        extractor = EvidenceExtractor()

        evidence1 = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="低风险",
            description="测试",
            party="prosecutor",
            severity=EvidenceSeverity.LOW,
            score=-2.0
        )

        evidence2 = Evidence(
            evidence_id="EV002",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="高风险",
            description="测试",
            party="prosecutor",
            severity=EvidenceSeverity.HIGH,
            score=-7.0
        )

        evidence3 = Evidence(
            evidence_id="EV003",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="中等风险",
            description="测试",
            party="prosecutor",
            severity=EvidenceSeverity.MODERATE,
            score=-4.0
        )

        evidences = [evidence1, evidence2, evidence3]
        sorted_evidences = extractor._sort_evidences_by_priority(evidences)

        assert sorted_evidences[0].severity == EvidenceSeverity.HIGH
        assert sorted_evidences[1].severity == EvidenceSeverity.MODERATE
        assert sorted_evidences[2].severity == EvidenceSeverity.LOW


class TestEvidenceBundleBuilding:
    """测试证据包构建"""

    def test_prosecution_bundle_creation(self):
        """测试起诉方证据包创建"""
        mock_db = MagicMock(spec=DrugDatabase)
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        assert result.prosecution_bundle is not None
        assert result.prosecution_bundle.bundle_type == "prosecution"
        assert result.prosecution_bundle.order_id == "ORD001"
        assert len(result.prosecution_bundle.evidences) == len(result.risk_evidences)

    def test_defense_bundle_creation(self):
        """测试辩护方证据包创建"""
        mock_db = MagicMock(spec=DrugDatabase)
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        assert result.defense_bundle is not None
        assert result.defense_bundle.bundle_type == "defense"
        assert result.defense_bundle.order_id == "ORD001"

    def test_bundle_severity_summary(self):
        """测试证据包严重程度汇总"""
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.get_drug.return_value = DrugInfo(
            name="阿莫西林",
            category="抗生素",
            is_antibiotic=True
        )
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
            indication="肺炎",
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
            diagnosis="肺炎",
        )

        result = extractor.extract(order, patient)

        # 验证严重程度汇总存在
        assert result.prosecution_bundle.severity_summary is not None
        assert isinstance(result.prosecution_bundle.severity_summary, dict)


class TestSpecialPopulationRisk:
    """测试特殊人群风险"""

    def test_elderly_risk_extraction(self):
        """测试老年患者风险提取"""
        mock_db = MagicMock(spec=DrugDatabase)
        mock_db.get_drug.return_value = DrugInfo(
            name="地西泮",
            category="镇静药"
        )
        # Mock check_contraindications to return elderly contraindication
        mock_db.check_contraindications.return_value = [
            Contraindication(
                drug_name="地西泮",
                type=ContraindicationType.ELDERLY,
                description="老年人慎用"
            )
        ]
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="地西泮",
            dosage=5.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=75,
            gender="男",
            is_elderly=True,
        )

        result = extractor.extract(order, patient)
        risk_evidences = result.risk_evidences

        # 应该有针对老年患者的证据
        elderly_evidences = [e for e in risk_evidences if "老年" in e.title or "老年人" in e.description]
        assert len(elderly_evidences) >= 1


class TestEvidenceExtractionStatistics:
    """测试证据提取统计"""

    def test_risk_score_calculation(self):
        """测试风险评分计算"""
        mock_db = MagicMock(spec=DrugDatabase)
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        # 验证总分计算
        expected_risk_score = sum(e.score for e in result.risk_evidences)
        assert result.total_risk_score == expected_risk_score

    def test_rationale_score_calculation(self):
        """测试合理性评分计算"""
        mock_db = MagicMock(spec=DrugDatabase)
        extractor = EvidenceExtractor(drug_database=mock_db)

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        # 验证合理性总分计算
        expected_rationale_score = sum(e.score for e in result.rationale_evidences)
        assert result.total_rationale_score == expected_rationale_score


class TestNonDrugOrderExtraction:
    """测试非药品医嘱提取"""

    def test_non_drug_order_no_risk_evidences(self):
        """测试非药品医嘱无风险证据"""
        extractor = EvidenceExtractor()

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            item_type="检验",
            item_name="血常规",
            doctor_name="李医生",
            order_date=date.today(),
        )

        patient = Patient(
            patient_id="P001",
            name="张三",
            age=30,
            gender="男",
        )

        result = extractor.extract(order, patient)

        # 非药品医嘱不应该有过敏、剂量等风险证据
        allergy_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.ALLERGY]
        dosage_evidences = [e for e in result.risk_evidences if e.evidence_type == EvidenceType.DOSAGE]

        assert len(allergy_evidences) == 0
        assert len(dosage_evidences) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
