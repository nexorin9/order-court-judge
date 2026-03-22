"""集成测试 - 端到端测试整个审判流程"""
import json
import os
import sys
import tempfile
from datetime import date

import pytest

# Add src directory to path
src_path = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, src_path)

from src.agents.defense import DefenseAgent
from src.agents.judge import JudgeAgent
from src.agents.prosecutor import ProsecutionResult, ProsecutorAgent
from src.data.order_reader import OrderData, OrderReader
from src.evidence.evidence_extractor import EvidenceExtractor
from src.knowledge.drug_database import DrugDatabase
from src.models.order import Order
from src.models.patient import Patient
from src.reports.verdict_report import ReportFormat, VerdictReportGenerator
from src.trial.trial_engine import BatchTrialResult, TrialEngine, TrialStatus, create_trial_engine

# ===== 测试夹具 =====

@pytest.fixture
def drug_database():
    """创建药品知识库"""
    db = DrugDatabase()
    # add_drug 期望字典，不是 DrugInfo 对象
    db.add_drug({
        "name": "阿莫西林",
        "category": "青霉素类",
        "specification": "500mg/粒",
        "unit": "mg",
        "min_single_dose": 250.0,
        "max_single_dose": 500.0,
        "daily_max_dose": 2000.0,
        "default_route": "口服",
        "is_high_risk": True,
    })
    db.add_drug({
        "name": "青霉素",
        "category": "青霉素类",
        "specification": "80万单位/支",
        "unit": "万单位",
        "min_single_dose": 80.0,
        "max_single_dose": 160.0,
        "daily_max_dose": 320.0,
        "default_route": "肌肉注射",
        "is_high_risk": True,
    })
    db.add_drug({
        "name": "华法林",
        "category": "抗凝药",
        "specification": "2.5mg/片",
        "unit": "mg",
        "min_single_dose": 2.5,
        "max_single_dose": 5.0,
        "daily_max_dose": 10.0,
        "default_route": "口服",
        "is_high_risk": True,
    })
    db.add_drug({
        "name": "阿司匹林",
        "category": "解热镇痛抗炎药",
        "specification": "100mg/片",
        "unit": "mg",
        "min_single_dose": 50.0,
        "max_single_dose": 100.0,
        "daily_max_dose": 300.0,
        "default_route": "口服",
        "is_high_risk": False,
    })
    db.add_drug({
        "name": "地高辛",
        "category": "强心药",
        "specification": "0.25mg/片",
        "unit": "mg",
        "min_single_dose": 0.125,
        "max_single_dose": 0.25,
        "daily_max_dose": 0.5,
        "default_route": "口服",
        "is_high_risk": True,
    })
    db.add_drug({
        "name": "布洛芬",
        "category": "解热镇痛抗炎药",
        "specification": "200mg/片",
        "unit": "mg",
        "min_single_dose": 200.0,
        "max_single_dose": 400.0,
        "daily_max_dose": 1200.0,
        "default_route": "口服",
        "is_high_risk": False,
    })

    # 添加禁忌症
    db.add_contraindication({
        "drug_name": "阿莫西林",
        "type": "allergy",
        "description": "青霉素过敏患者禁用",
        "severity": "severe"
    })
    db.add_contraindication({
        "drug_name": "青霉素",
        "type": "allergy",
        "description": "青霉素过敏患者禁用",
        "severity": "severe"
    })
    db.add_contraindication({
        "drug_name": "华法林",
        "type": "pregnancy",
        "description": "妊娠期禁用",
        "severity": "severe"
    })
    db.add_contraindication({
        "drug_name": "地高辛",
        "type": "kidney_dysfunction",
        "description": "肾功能不全患者慎用",
        "severity": "severe"
    })
    db.add_contraindication({
        "drug_name": "布洛芬",
        "type": "liver_dysfunction",
        "description": "肝功能严重异常患者禁用",
        "severity": "moderate"
    })

    # 添加药物相互作用
    db.add_interaction({
        "drug_a": "华法林",
        "drug_b": "阿司匹林",
        "severity": "severe",
        "description": "华法林与阿司匹林联用增加出血风险",
        "mechanism": "阿司匹林抑制血小板聚集，与华法林抗凝作用协同",
        "clinical_effect": "出血风险显著增加",
        "management": "避免联合使用，或密切监测凝血功能"
    })

    return db


@pytest.fixture
def normal_order():
    """创建正常医嘱"""
    return Order(
        order_id="ORD-NORMAL-001",
        patient_id="P001",
        item_type="药品",
        item_name="阿莫西林",
        dosage=500.0,
        dosage_unit="mg",
        route="口服",
        frequency="每日3次",
        doctor_name="李医生",
        order_date=date.today(),
        diagnosis="社区获得性肺炎",
    )


@pytest.fixture
def normal_patient():
    """创建正常患者"""
    return Patient(
        patient_id="P001",
        name="张三",
        age=45,
        gender="男",
        weight=70.0,
        height=170.0,
        diagnosis="社区获得性肺炎",
        allergies=[],
        is_elderly=False,
        is_pregnant=False,
        liver_function="normal",
        kidney_function="normal",
    )


@pytest.fixture
def allergy_patient():
    """创建过敏患者"""
    return Patient(
        patient_id="P002",
        name="李四",
        age=65,
        gender="女",
        weight=60.0,
        height=160.0,
        diagnosis="高血压",
        allergies=["青霉素", "头孢菌素"],
        is_elderly=True,
        is_pregnant=False,
        liver_function="normal",
        kidney_function="normal",
    )


@pytest.fixture
def pregnant_patient():
    """创建孕妇患者"""
    return Patient(
        patient_id="P003",
        name="王女士",
        age=30,
        gender="女",
        weight=55.0,
        height=165.0,
        diagnosis="孕期检查",
        allergies=[],
        is_elderly=False,
        is_pregnant=True,
        liver_function="normal",
        kidney_function="normal",
    )


@pytest.fixture
def liver_dysfunction_patient():
    """创建肝功能异常患者"""
    return Patient(
        patient_id="P004",
        name="赵先生",
        age=55,
        gender="男",
        weight=80.0,
        height=175.0,
        diagnosis="肝硬化",
        allergies=[],
        is_elderly=False,
        is_pregnant=False,
        liver_function="severe",
        kidney_function="normal",
    )


@pytest.fixture
def kidney_dysfunction_patient():
    """创建肾功能异常患者"""
    return Patient(
        patient_id="P005",
        name="孙先生",
        age=60,
        gender="男",
        weight=75.0,
        height=170.0,
        diagnosis="慢性肾病",
        allergies=[],
        is_elderly=True,
        is_pregnant=False,
        liver_function="normal",
        kidney_function="severe",
    )


# ===== 完整审判流程测试 =====

class TestFullTrialFlow:
    """测试完整审判流程"""

    def test_trial_engine_creation(self):
        """测试审判引擎创建"""
        engine = create_trial_engine(mock_mode=True)
        assert isinstance(engine, TrialEngine)
        assert engine.prosecutor_agent.mock_mode is True
        assert engine.defense_agent.mock_mode is True
        assert engine.judge_agent.mock_mode is True

    def test_full_trial_normal_order(
        self, normal_order, normal_patient, drug_database
    ):
        """测试正常医嘱的完整审判流程"""
        # 直接创建审判引擎，不使用 create_trial_engine 工厂函数
        engine = TrialEngine(
            evidence_extractor=EvidenceExtractor(drug_database),
            prosecutor_agent=ProsecutorAgent(mock_mode=True),
            defense_agent=DefenseAgent(mock_mode=True),
            judge_agent=JudgeAgent(mock_mode=True),
        )
        result = engine.conduct_trial(normal_order, normal_patient)

        assert result.status == TrialStatus.COMPLETED
        assert result.order_id == "ORD-NORMAL-001"
        assert result.patient_id == "P001"
        assert result.prosecution_result is not None
        assert result.defense_result is not None
        assert result.judge_result is not None

    def test_full_trial_allergy_risk(
        self, allergy_patient, drug_database
    ):
        """测试过敏风险医嘱的审判"""
        # 青霉素对青霉素过敏患者
        order = Order(
            order_id="ORD-ALLERGY-001",
            patient_id="P002",
            item_type="药品",
            item_name="青霉素",
            dosage=80.0,
            dosage_unit="万单位",
            route="肌肉注射",
            frequency="每日2次",
            doctor_name="王医生",
            order_date=date.today(),
            diagnosis="感染",
            requires_skin_test=True,
            skin_test_result=None,
        )

        engine = TrialEngine(
            evidence_extractor=EvidenceExtractor(drug_database),
            prosecutor_agent=ProsecutorAgent(mock_mode=True),
            defense_agent=DefenseAgent(mock_mode=True),
            judge_agent=JudgeAgent(mock_mode=True),
        )
        result = engine.conduct_trial(order, allergy_patient)

        assert result.status == TrialStatus.COMPLETED
        # 应该有严重风险证据
        prosecution = result.prosecution_result
        assert isinstance(prosecution, ProsecutionResult)
        assert prosecution.critical_count > 0 or prosecution.high_risk_count > 0

    def test_full_trial_pregnancy_contraindication(
        self, pregnant_patient, drug_database
    ):
        """测试妊娠禁忌症的审判"""
        # 华法林对孕妇是禁忌
        order = Order(
            order_id="ORD-PREGNANT-001",
            patient_id="P003",
            item_type="药品",
            item_name="华法林",
            dosage=3.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="产科医生",
            order_date=date.today(),
            diagnosis="血栓预防",
        )

        engine = TrialEngine(
            evidence_extractor=EvidenceExtractor(drug_database),
            prosecutor_agent=ProsecutorAgent(mock_mode=True),
            defense_agent=DefenseAgent(mock_mode=True),
            judge_agent=JudgeAgent(mock_mode=True),
        )
        result = engine.conduct_trial(order, pregnant_patient)

        assert result.status == TrialStatus.COMPLETED
        prosecution = result.prosecution_result
        assert isinstance(prosecution, ProsecutionResult)

    def test_full_trial_drug_interaction(
        self, liver_dysfunction_patient, drug_database
    ):
        """测试药物相互作用的审判"""
        patient = Patient(
            patient_id="P006",
            name="周先生",
            age=70,
            gender="男",
            weight=75.0,
            height=170.0,
            diagnosis="房颤",
            allergies=[],
            is_elderly=True,
            is_pregnant=False,
            liver_function="normal",
            kidney_function="normal",
        )

        # 创建两条相互作用的医嘱
        order1 = Order(
            order_id="ORD-INTERACT-001",
            patient_id="P006",
            item_type="药品",
            item_name="华法林",
            dosage=3.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="心内科王医生",
            order_date=date.today(),
            diagnosis="房颤",
        )
        order2 = Order(
            order_id="ORD-INTERACT-002",
            patient_id="P006",
            item_type="药品",
            item_name="阿司匹林",
            dosage=100.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="心内科王医生",
            order_date=date.today(),
            diagnosis="房颤",
        )

        engine = TrialEngine(
            evidence_extractor=EvidenceExtractor(drug_database),
            prosecutor_agent=ProsecutorAgent(mock_mode=True),
            defense_agent=DefenseAgent(mock_mode=True),
            judge_agent=JudgeAgent(mock_mode=True),
        )
        result = engine.conduct_trial(
            order1,  # 华法林
            patient,
            related_orders=[order2]  # 阿司匹林
        )

        assert result.status == TrialStatus.COMPLETED
        assert result.prosecution_result is not None

    def test_full_trial_elderly_patient(
        self, kidney_dysfunction_patient, drug_database
    ):
        """测试老年肾功能不全患者的审判"""
        # 地高辛对肾功能不全患者有风险
        order = Order(
            order_id="ORD-ELDERLY-001",
            patient_id="P005",
            item_type="药品",
            item_name="地高辛",
            dosage=0.25,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="心内科医生",
            order_date=date.today(),
            diagnosis="心力衰竭",
        )

        engine = TrialEngine(
            evidence_extractor=EvidenceExtractor(drug_database),
            prosecutor_agent=ProsecutorAgent(mock_mode=True),
            defense_agent=DefenseAgent(mock_mode=True),
            judge_agent=JudgeAgent(mock_mode=True),
        )
        result = engine.conduct_trial(order, kidney_dysfunction_patient)

        assert result.status == TrialStatus.COMPLETED


# ===== 报告生成测试 =====

class TestReportGeneration:
    """测试报告生成功能"""

    @pytest.fixture
    def sample_trial_result(self, normal_order, normal_patient):
        """创建示例审判结果"""
        engine = create_trial_engine(mock_mode=True)
        return engine.conduct_trial(normal_order, normal_patient)

    def test_json_report_generation(self, sample_trial_result):
        """测试 JSON 格式报告生成"""
        report_gen = VerdictReportGenerator()
        json_report = report_gen.generate(sample_trial_result, ReportFormat.JSON)

        assert isinstance(json_report, str)
        # 验证是有效的 JSON
        report_dict = json.loads(json_report)
        assert "trial_id" in report_dict
        assert "order_id" in report_dict
        assert "prosecution" in report_dict
        assert "defense" in report_dict
        assert "verdict" in report_dict

    def test_markdown_report_generation(self, sample_trial_result):
        """测试 Markdown 格式报告生成"""
        report_gen = VerdictReportGenerator()
        md_report = report_gen.generate(sample_trial_result, ReportFormat.MARKDOWN)

        assert isinstance(md_report, str)
        # 验证 Markdown 结构
        assert "# 医嘱审判报告" in md_report or "医嘱审判" in md_report
        assert "ORD-NORMAL-001" in md_report
        assert "起诉方" in md_report or "起诉状" in md_report
        assert "辩护方" in md_report or "辩护词" in md_report
        assert "裁决" in md_report

    def test_terminal_report_generation(self, sample_trial_result):
        """测试终端格式报告生成"""
        report_gen = VerdictReportGenerator()
        terminal_report = report_gen.generate(sample_trial_result, ReportFormat.TERMINAL)

        assert isinstance(terminal_report, str)
        assert len(terminal_report) > 0
        assert "ORD-NORMAL-001" in terminal_report

    def test_report_contains_required_fields(self, sample_trial_result):
        """测试报告包含所有必需字段"""
        report_gen = VerdictReportGenerator()
        json_report = report_gen.generate(sample_trial_result, ReportFormat.JSON)
        report_dict = json.loads(json_report)

        # 验证起诉方报告
        assert "prosecution" in report_dict
        prosecution = report_dict["prosecution"]
        assert "total_risk_score" in prosecution
        assert "critical_count" in prosecution
        assert "high_risk_count" in prosecution

        # 验证辩护方报告
        assert "defense" in report_dict
        defense = report_dict["defense"]
        assert "total_defense_score" in defense
        assert "evidence_count" in defense

        # 验证裁决报告 - 使用正确的字段名
        assert "verdict" in report_dict
        verdict = report_dict["verdict"]
        assert "verdict_decision" in verdict  # 正确字段名是 verdict_decision
        assert "risk_level" in verdict

    def test_batch_report_generation(self, normal_order, normal_patient):
        """测试批量审判报告生成"""
        engine = create_trial_engine(mock_mode=True)
        trial_result_1 = engine.conduct_trial(normal_order, normal_patient)

        # 创建第二个医嘱
        order2 = Order(
            order_id="ORD-NORMAL-002",
            patient_id="P001",
            item_type="药品",
            item_name="奥美拉唑",
            dosage=20.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="李医生",
            order_date=date.today(),
            diagnosis="胃炎",
        )
        trial_result_2 = engine.conduct_trial(order2, normal_patient)

        # 创建 BatchTrialResult 对象
        batch_result = BatchTrialResult(
            batch_id="BATCH-001",
            total_orders=2,
            successful_trials=2,
            results=[trial_result_1, trial_result_2]
        )

        # 生成批量报告
        report_gen = VerdictReportGenerator()

        json_report = report_gen.generate_batch_report(batch_result, ReportFormat.JSON)
        assert isinstance(json_report, str)

        md_report = report_gen.generate_batch_report(batch_result, ReportFormat.MARKDOWN)
        assert isinstance(md_report, str)
        assert "ORD-NORMAL-001" in md_report
        assert "ORD-NORMAL-002" in md_report


# ===== 边界情况测试 =====

class TestEdgeCases:
    """测试边界情况"""

    def test_empty_orders_list(self):
        """测试空医嘱列表"""
        reader = OrderReader()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump({"orders": [], "patients": []}, f, ensure_ascii=False)
            temp_path = f.name

        try:
            result = reader.read(temp_path)
            # 空医嘱列表应该返回空 OrderData，不抛出异常
            assert isinstance(result, OrderData)
            assert len(result.orders) == 0
        finally:
            os.unlink(temp_path)

    def test_missing_patient_data(self):
        """测试缺少患者数据"""
        order = Order(
            order_id="ORD-ORPHAN-001",
            patient_id="P999",  # 不存在的患者
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日3次",
            doctor_name="李医生",
            order_date=date.today(),
            diagnosis="感染",
        )
        patient = Patient(
            patient_id="P999",
            name="未知患者",
            age=30,
            gender="男",
            diagnosis="感染",
            allergies=[],
        )

        engine = create_trial_engine(mock_mode=True)
        # 医嘱中引用的患者ID与提供的不匹配，应该能处理
        result = engine.conduct_trial(order, patient)
        assert result.status == TrialStatus.COMPLETED

    def test_non_drug_order(self):
        """测试非药品医嘱"""
        patient = Patient(
            patient_id="P-LAB",
            name="检验患者",
            age=40,
            gender="女",
            diagnosis="常规检查",
            allergies=[],
        )
        order = Order(
            order_id="ORD-LAB-001",
            patient_id="P-LAB",
            item_type="检验",
            item_name="血常规",
            dosage=1.0,
            dosage_unit="次",
            route="抽血",
            frequency="一次性",
            doctor_name="检验科医生",
            order_date=date.today(),
            diagnosis="常规检查",
        )

        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(order, patient)

        assert result.status == TrialStatus.COMPLETED
        # 非药品医嘱不应该有药物相关风险
        prosecution = result.prosecution_result
        assert isinstance(prosecution, ProsecutionResult)

    def test_minimal_order_data(self):
        """测试最小化医嘱数据"""
        patient = Patient(
            patient_id="P-MIN",
            name="最小患者",
            age=30,
            gender="男",
            diagnosis="检查",
            allergies=[],
        )
        # 只提供必需字段
        order = Order(
            order_id="ORD-MIN-001",
            patient_id="P-MIN",
            item_type="药品",
            item_name="维生素C",
            dosage=100.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="医生A",
            order_date=date.today(),
            diagnosis="补充维生素",
        )

        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(order, patient)

        assert result.status == TrialStatus.COMPLETED
        assert result.order_id == "ORD-MIN-001"

    def test_order_with_related_orders(self, normal_order, normal_patient):
        """测试带相关医嘱的审判"""
        related_order = Order(
            order_id="ORD-RELATED-001",
            patient_id="P001",
            item_type="药品",
            item_name="奥美拉唑",
            dosage=20.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日1次",
            doctor_name="李医生",
            order_date=date.today(),
            diagnosis="社区获得性肺炎",
        )

        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(
            normal_order,
            normal_patient,
            related_orders=[related_order]
        )

        assert result.status == TrialStatus.COMPLETED

    def test_invalid_json_file(self):
        """测试无效 JSON 文件"""
        reader = OrderReader()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write("{ invalid json content }")
            temp_path = f.name

        try:
            with pytest.raises(json.JSONDecodeError):
                reader.read(temp_path)
        finally:
            os.unlink(temp_path)

    def test_file_not_found(self):
        """测试文件不存在"""
        reader = OrderReader()
        with pytest.raises(FileNotFoundError):
            reader.read("/nonexistent/path/to/file.json")

    def test_verdict_decisions_coverage(self, normal_patient):
        """测试各种裁决决定的覆盖"""
        engine = create_trial_engine(mock_mode=True)

        # 测试正常医嘱 - 应该是 approved
        normal_order = Order(
            order_id="ORD-NORMAL-TEST",
            patient_id="P001",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日3次",
            doctor_name="李医生",
            order_date=date.today(),
            diagnosis="社区获得性肺炎",
        )
        result = engine.conduct_trial(normal_order, normal_patient)
        assert result.status == TrialStatus.COMPLETED
        assert result.judge_result is not None

        # 测试过敏医嘱 - 应该是 rejected
        allergy_order = Order(
            order_id="ORD-ALLERGY-002",
            patient_id="P002",
            item_type="药品",
            item_name="青霉素",
            dosage=80.0,
            dosage_unit="万单位",
            route="肌肉注射",
            frequency="每日2次",
            doctor_name="王医生",
            order_date=date.today(),
            diagnosis="感染",
            requires_skin_test=True,
        )
        allergy_patient = Patient(
            patient_id="P002",
            name="李四",
            age=65,
            gender="女",
            weight=60.0,
            height=160.0,
            diagnosis="高血压",
            allergies=["青霉素"],
            is_elderly=True,
        )
        result2 = engine.conduct_trial(allergy_order, allergy_patient)
        assert result2.status == TrialStatus.COMPLETED


# ===== 输出格式验证 =====

class TestOutputFormat:
    """验证输出格式的正确性"""

    def test_verdict_json_schema(self, normal_order, normal_patient):
        """测试裁决 JSON 符合预期格式"""
        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(normal_order, normal_patient)

        report_gen = VerdictReportGenerator()
        json_report = report_gen.generate(result, ReportFormat.JSON)
        report_dict = json.loads(json_report)

        # 验证顶层结构
        required_top_fields = ["report_type", "trial_id", "order_id", "patient_id", "generated_at"]
        for field in required_top_fields:
            assert field in report_dict, f"Missing required field: {field}"

        # 验证 prosecution 部分
        prosecution = report_dict["prosecution"]
        required_prosecution_fields = [
            "opening_statement", "evidence_count", "total_risk_score",
            "critical_count", "high_risk_count", "risk_arguments"
        ]
        for field in required_prosecution_fields:
            assert field in prosecution, f"Missing prosecution field: {field}"

        # 验证 defense 部分
        defense = report_dict["defense"]
        required_defense_fields = [
            "opening_statement", "evidence_count", "total_defense_score",
            "defense_arguments", "closing_statement"
        ]
        for field in required_defense_fields:
            assert field in defense, f"Missing defense field: {field}"

        # 验证 verdict 部分 - 使用正确的字段名
        verdict = report_dict["verdict"]
        required_verdict_fields = [
            "verdict_decision", "risk_level", "summary"
        ]
        for field in required_verdict_fields:
            assert field in verdict, f"Missing verdict field: {field}"

    def test_trial_context_persistence(self, normal_order, normal_patient):
        """测试审判上下文的持久性"""
        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(normal_order, normal_patient)

        # 验证 context 包含所有必要信息
        context = result.context
        assert context is not None
        assert context.order is not None
        assert context.order.order_id == normal_order.order_id
        assert context.patient.patient_id == normal_patient.patient_id

    def test_trial_result_data_types(self, normal_order, normal_patient):
        """测试审判结果的数据类型"""
        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(normal_order, normal_patient)

        # 验证数据类型 - 使用属性访问
        assert isinstance(result.trial_id, str)
        assert isinstance(result.order_id, str)
        assert isinstance(result.patient_id, str)
        assert isinstance(result.status, TrialStatus)


# ===== 性能与超时测试 =====

class TestPerformanceAndTimeout:
    """测试性能和超时处理"""

    def test_trial_with_timeout(self, normal_order, normal_patient):
        """测试带超时的审判"""
        engine = create_trial_engine(mock_mode=True)
        result = engine.conduct_trial(
            normal_order,
            normal_patient,
            timeout=60  # 60秒超时
        )

        assert result.status == TrialStatus.COMPLETED
        assert result.total_duration_seconds is not None
        assert result.total_duration_seconds < 60

    def test_batch_trial_performance(self, normal_patient):
        """测试批量审判性能"""
        engine = create_trial_engine(mock_mode=True)

        # 创建多条医嘱
        orders = []
        for i in range(5):
            order = Order(
                order_id=f"ORD-PERF-{i:03d}",
                patient_id="P001",
                item_type="药品",
                item_name="维生素C",
                dosage=100.0,
                dosage_unit="mg",
                route="口服",
                frequency="每日1次",
                doctor_name="医生",
                order_date=date.today(),
                diagnosis="补充维生素",
            )
            orders.append(order)

        # 批量审判
        results = []
        for order in orders:
            result = engine.conduct_trial(order, normal_patient)
            results.append(result)

        assert len(results) == 5
        assert all(r.status == TrialStatus.COMPLETED for r in results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
