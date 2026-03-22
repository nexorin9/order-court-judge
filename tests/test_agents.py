"""单元测试 - Agents"""
import os
import sys
from datetime import date

import pytest

# Add src directory to path
src_path = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, src_path)

# Import using full module paths after adding to path (like test_evidence.py)
from src.agents.defense import DefenseAgent, DefenseResult
from src.agents.judge import JudgeAgent, JudgeResult
from src.agents.prosecutor import ProsecutionResult, ProsecutorAgent
from src.models.evidence import Evidence, EvidenceBundle, EvidenceSeverity, EvidenceType
from src.models.order import Order
from src.models.patient import Patient
from src.models.verdict import VerdictDecision


class TestProsecutorAgent:
    """测试起诉方 Agent"""

    @pytest.fixture
    def sample_order(self):
        """创建测试医嘱"""
        return Order(
            order_id="ORD001",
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
    def sample_patient(self):
        """创建测试患者"""
        return Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            weight=70.0,
            height=170.0,
            diagnosis="社区获得性肺炎",
            allergies=["青霉素"],
            is_elderly=True,
        )

    @pytest.fixture
    def sample_evidence_bundle(self):
        """创建测试证据包"""
        evidence1 = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="剂量超出安全范围",
            description="阿莫西林日剂量1500mg超出推荐最大剂量",
            source="药品说明书",
            severity=EvidenceSeverity.HIGH,
            score=-7.5,
            party="prosecutor",
        )
        evidence2 = Evidence(
            evidence_id="EV002",
            order_id="ORD001",
            evidence_type=EvidenceType.ALLERGY,
            title="患者有青霉素过敏史",
            description="患者过敏史显示对青霉素类药物过敏",
            source="病历记录",
            severity=EvidenceSeverity.CRITICAL,
            score=-10.0,
            party="prosecutor",
        )
        return EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[evidence1, evidence2],
            total_score=-17.5,
            severity_summary={"critical": 1, "high": 1, "moderate": 0, "low": 0, "info": 0},
        )

    def test_prosecutor_init(self):
        """测试起诉方 Agent 初始化"""
        agent = ProsecutorAgent(mock_mode=True)
        assert agent.mock_mode is True
        assert agent.model == "claude-opus-4-5"

    def test_prosecutor_init_with_api_key(self):
        """测试带 API 密钥的初始化"""
        agent = ProsecutorAgent(api_key="test-key", mock_mode=False)
        assert agent.api_key == "test-key"
        assert agent.mock_mode is False

    def test_prosecutor_prosecute_returns_prosecution_result(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方 prosecute 返回 ProsecutionResult"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert isinstance(result, ProsecutionResult)
        assert result.order_id == "ORD001"
        assert result.patient_id == "P001"

    def test_prosecutor_opening_statement(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方开场陈述包含案件信息"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert "ORD001" in result.opening_statement
        assert "阿莫西林" in result.opening_statement
        assert "张三" in result.opening_statement
        assert "李医生" in result.opening_statement

    def test_prosecutor_risk_arguments(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方生成风险论证"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert len(result.risk_arguments) == 2
        assert "剂量超出安全范围" in result.risk_arguments[0]
        assert "青霉素过敏史" in result.risk_arguments[1]

    def test_prosecutor_closing_statement(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方结案陈词"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert len(result.closing_statement) > 0
        assert "证据" in result.closing_statement
        assert "风险评分" in result.closing_statement

    def test_prosecutor_total_risk_score(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方计算风险总分"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert result.total_risk_score == -17.5

    def test_prosecutor_critical_high_count(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方统计严重问题数量"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert result.critical_count == 1
        assert result.high_risk_count == 1

    def test_prosecutor_has_critical_issues(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试 has_critical_issues 方法"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert result.has_critical_issues() is True

    def test_prosecutor_mock_mode_flag(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试模拟模式标记"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        assert result.model_used == "mock"

    def test_prosecutor_output_format(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试起诉方输出格式结构"""
        agent = ProsecutorAgent(mock_mode=True)
        result = agent.prosecute(sample_order, sample_patient, sample_evidence_bundle)

        # 验证输出包含所有必需字段
        assert hasattr(result, "order_id")
        assert hasattr(result, "patient_id")
        assert hasattr(result, "opening_statement")
        assert hasattr(result, "evidence_list")
        assert hasattr(result, "risk_arguments")
        assert hasattr(result, "closing_statement")
        assert hasattr(result, "total_risk_score")
        assert hasattr(result, "critical_count")
        assert hasattr(result, "high_risk_count")
        assert hasattr(result, "model_used")

    def test_prosecutor_with_no_evidence(self, sample_order, sample_patient):
        """测试无证据时的起诉方行为"""
        agent = ProsecutorAgent(mock_mode=True)
        empty_bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[],
            total_score=0.0,
            severity_summary={},
        )
        result = agent.prosecute(sample_order, sample_patient, empty_bundle)

        assert result.evidence_list == []
        assert result.total_risk_score == 0.0
        assert result.critical_count == 0
        assert result.has_critical_issues() is False


class TestDefenseAgent:
    """测试辩护方 Agent"""

    @pytest.fixture
    def sample_order(self):
        """创建测试医嘱"""
        return Order(
            order_id="ORD001",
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
    def sample_patient(self):
        """创建测试患者"""
        return Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            weight=70.0,
            height=170.0,
            diagnosis="社区获得性肺炎",
            allergies=["青霉素"],
            is_elderly=True,
        )

    @pytest.fixture
    def sample_evidence_bundle(self):
        """创建辩护方证据包"""
        evidence1 = Evidence(
            evidence_id="EV003",
            order_id="ORD001",
            evidence_type=EvidenceType.GUIDELINE,
            title="指南推荐用药",
            description="根据《中国成人社区获得性肺炎指南》，阿莫西林为推荐用药",
            source="临床指南",
            severity=EvidenceSeverity.HIGH,
            score=7.5,
            party="defense",
        )
        evidence2 = Evidence(
            evidence_id="EV004",
            order_id="ORD001",
            evidence_type=EvidenceType.CLINICAL_RATIONALE,
            title="临床指征明确",
            description="患者诊断为社区获得性肺炎，有明确用药指征",
            source="临床评估",
            severity=EvidenceSeverity.MODERATE,
            score=5.0,
            party="defense",
        )
        return EvidenceBundle(
            bundle_id="EB002",
            order_id="ORD001",
            bundle_type="defense",
            evidences=[evidence1, evidence2],
            total_score=12.5,
            severity_summary={"critical": 0, "high": 1, "moderate": 1, "low": 0, "info": 0},
        )

    def test_defense_init(self):
        """测试辩护方 Agent 初始化"""
        agent = DefenseAgent(mock_mode=True)
        assert agent.mock_mode is True
        assert agent.model == "claude-opus-4-5"

    def test_defense_init_with_api_key(self):
        """测试带 API 密钥的初始化"""
        agent = DefenseAgent(api_key="test-key", mock_mode=False)
        assert agent.api_key == "test-key"
        assert agent.mock_mode is False

    def test_defense_defend_returns_defense_result(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方 defend 返回 DefenseResult"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert isinstance(result, DefenseResult)
        assert result.order_id == "ORD001"
        assert result.patient_id == "P001"

    def test_defense_opening_statement(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方开场陈述"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert "ORD001" in result.opening_statement
        assert "阿莫西林" in result.opening_statement
        assert "张三" in result.opening_statement

    def test_defense_arguments(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方生成辩护论证"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert len(result.defense_arguments) == 2
        assert "指南推荐用药" in result.defense_arguments[0]
        assert "临床指征明确" in result.defense_arguments[1]

    def test_defense_closing_statement(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方结案陈词"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert len(result.closing_statement) > 0
        assert "证据" in result.closing_statement
        assert "支持评分" in result.closing_statement

    def test_defense_total_defense_score(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方计算支持总分"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert result.total_defense_score == 12.5

    def test_defense_support_counts(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方统计支持证据数量"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        # HIGH + CRITICAL = strong_support_count
        assert result.strong_support_count == 1
        assert result.moderate_support_count == 1

    def test_defense_has_strong_support(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试 has_strong_support 方法"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert result.has_strong_support() is True

    def test_defense_mock_mode_flag(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试模拟模式标记"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        assert result.model_used == "mock"

    def test_defense_output_format(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方输出格式结构"""
        agent = DefenseAgent(mock_mode=True)
        result = agent.defend(sample_order, sample_patient, sample_evidence_bundle)

        # 验证输出包含所有必需字段
        assert hasattr(result, "order_id")
        assert hasattr(result, "patient_id")
        assert hasattr(result, "opening_statement")
        assert hasattr(result, "evidence_list")
        assert hasattr(result, "defense_arguments")
        assert hasattr(result, "closing_statement")
        assert hasattr(result, "total_defense_score")
        assert hasattr(result, "strong_support_count")
        assert hasattr(result, "moderate_support_count")
        assert hasattr(result, "model_used")

    def test_defense_with_prosecution_evidence(
        self, sample_order, sample_patient, sample_evidence_bundle
    ):
        """测试辩护方反驳起诉方证据"""
        agent = DefenseAgent(mock_mode=True)

        prosecution_evidence = [
            Evidence(
                evidence_id="EV001",
                order_id="ORD001",
                evidence_type=EvidenceType.RISK,
                title="剂量偏高",
                description="剂量超出一般推荐",
                severity=EvidenceSeverity.HIGH,
                score=-5.0,
                party="prosecutor",
            )
        ]

        result = agent.defend(
            sample_order, sample_patient, sample_evidence_bundle, prosecution_evidence=prosecution_evidence
        )

        # 应该有反驳内容
        assert len(result.defense_arguments) >= 2  # 原证据 + 反驳

    def test_defense_with_no_evidence(self, sample_order, sample_patient):
        """测试无证据时的辩护方行为"""
        agent = DefenseAgent(mock_mode=True)
        empty_bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="defense",
            evidences=[],
            total_score=0.0,
            severity_summary={},
        )
        result = agent.defend(sample_order, sample_patient, empty_bundle)

        assert result.evidence_list == []
        assert result.total_defense_score == 0.0
        assert result.has_strong_support() is False


class TestJudgeAgent:
    """测试法官 Agent"""

    @pytest.fixture
    def sample_order(self):
        """创建测试医嘱"""
        return Order(
            order_id="ORD001",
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
    def sample_patient(self):
        """创建测试患者"""
        return Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            weight=70.0,
            height=170.0,
            diagnosis="社区获得性肺炎",
            allergies=["青霉素"],
            is_elderly=True,
        )

    @pytest.fixture
    def prosecution_result_critical(self):
        """创建有致命问题的起诉结果"""
        evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="严重超剂量",
            description="剂量超出最大安全剂量10倍",
            severity=EvidenceSeverity.CRITICAL,
            score=-10.0,
            party="prosecutor",
        )
        bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[evidence],
            total_score=-10.0,
            severity_summary={"critical": 1, "high": 0, "moderate": 0, "low": 0, "info": 0},
        )
        return ProsecutionResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[evidence],
            evidence_bundle=bundle,
            total_risk_score=-10.0,
            critical_count=1,
            high_risk_count=0,
        )

    @pytest.fixture
    def defense_result_with_support(self):
        """创建有支持证据的辩护结果"""
        evidence = Evidence(
            evidence_id="EV002",
            order_id="ORD001",
            evidence_type=EvidenceType.GUIDELINE,
            title="指南推荐",
            description="符合临床指南",
            severity=EvidenceSeverity.HIGH,
            score=8.0,
            party="defense",
        )
        bundle = EvidenceBundle(
            bundle_id="EB002",
            order_id="ORD001",
            bundle_type="defense",
            evidences=[evidence],
            total_score=8.0,
            severity_summary={"critical": 0, "high": 1, "moderate": 0, "low": 0, "info": 0},
        )
        return DefenseResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[evidence],
            evidence_bundle=bundle,
            total_defense_score=8.0,
            strong_support_count=1,
            moderate_support_count=0,
        )

    @pytest.fixture
    def prosecution_result_high_risk(self):
        """创建高风险起诉结果"""
        evidence = Evidence(
            evidence_id="EV003",
            order_id="ORD001",
            evidence_type=EvidenceType.DOSAGE,
            title="剂量偏高",
            description="超出常规剂量",
            severity=EvidenceSeverity.HIGH,
            score=-6.0,
            party="prosecutor",
        )
        bundle = EvidenceBundle(
            bundle_id="EB003",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[evidence],
            total_score=-6.0,
            severity_summary={"critical": 0, "high": 1, "moderate": 0, "low": 0, "info": 0},
        )
        return ProsecutionResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[evidence],
            evidence_bundle=bundle,
            total_risk_score=-6.0,
            critical_count=0,
            high_risk_count=1,
        )

    @pytest.fixture
    def defense_result_low_support(self):
        """创建低支持辩护结果"""
        evidence = Evidence(
            evidence_id="EV004",
            order_id="ORD001",
            evidence_type=EvidenceType.BENEFIT,
            title="信息性证据",
            description="仅提供参考信息",
            severity=EvidenceSeverity.INFO,
            score=2.0,
            party="defense",
        )
        bundle = EvidenceBundle(
            bundle_id="EB004",
            order_id="ORD001",
            bundle_type="defense",
            evidences=[evidence],
            total_score=2.0,
            severity_summary={"critical": 0, "high": 0, "moderate": 0, "low": 0, "info": 1},
        )
        return DefenseResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[evidence],
            evidence_bundle=bundle,
            total_defense_score=2.0,
            strong_support_count=0,
            moderate_support_count=0,
        )

    def test_judge_init(self):
        """测试法官 Agent 初始化"""
        agent = JudgeAgent(mock_mode=True)
        assert agent.mock_mode is True
        assert agent.model == "claude-opus-4-5"

    def test_judge_init_with_api_key(self):
        """测试带 API 密钥的初始化"""
        agent = JudgeAgent(api_key="test-key", mock_mode=False)
        assert agent.api_key == "test-key"
        assert agent.mock_mode is False

    def test_judge_returns_judge_result(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试法官 judge 返回 JudgeResult"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert isinstance(result, JudgeResult)
        assert result.order_id == "ORD001"
        assert result.patient_id == "P001"

    def test_judge_opening_statement(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试法官开场陈述"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert "ORD001" in result.opening_statement
        assert "阿莫西林" in result.opening_statement
        assert "张三" in result.opening_statement

    def test_judge_verdict_rejected_critical(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试法官裁决 - 致命问题导致拒绝"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert result.verdict is not None
        assert result.verdict.decision == VerdictDecision.REJECTED
        assert result.risk_level == "critical"

    def test_judge_verdict_conditional_high_risk_low_support(
        self, sample_order, sample_patient, prosecution_result_high_risk, defense_result_low_support
    ):
        """测试法官裁决 - 高风险+低支持导致有条件批准"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_high_risk, defense_result_low_support)

        assert result.verdict is not None
        # 高风险+无强力支持 → modified
        assert result.verdict.decision == VerdictDecision.MODIFIED

    def test_judge_evidence_weights(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试证据权重计算"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert "prosecution_weight" in result.evidence_weights
        assert "defense_weight" in result.evidence_weights
        assert "net_score" in result.evidence_weights
        # net_score = defense_score - abs(prosecution_score) = 8.0 - 10.0 = -2.0
        assert result.evidence_weights["net_score"] == -2.0

    def test_judge_risk_level_critical(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试风险等级判定 - critical"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert result.risk_level == "critical"

    def test_judge_mock_mode_flag(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试模拟模式标记"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert result.model_used == "mock"

    def test_judge_output_format(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试法官输出格式结构"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        # 验证输出包含所有必需字段
        assert hasattr(result, "order_id")
        assert hasattr(result, "patient_id")
        assert hasattr(result, "opening_statement")
        assert hasattr(result, "evidence_weights")
        assert hasattr(result, "verdict")
        assert hasattr(result, "detailed_reasoning")
        assert hasattr(result, "closing_statement")
        assert hasattr(result, "summary")
        assert hasattr(result, "risk_level")
        assert hasattr(result, "model_used")

    def test_judge_verdict_contains_reasoning(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试裁决包含推理过程"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        assert len(result.detailed_reasoning) > 0
        assert result.verdict is not None
        assert len(result.verdict.detailed_reasoning) > 0

    def test_judge_calculates_net_score(self):
        """测试净得分计算逻辑"""
        agent = JudgeAgent(mock_mode=True)

        prosecution = ProsecutionResult(
            order_id="ORD001",
            patient_id="P001",
            total_risk_score=-5.0,
            critical_count=0,
            high_risk_count=1,
        )
        defense = DefenseResult(
            order_id="ORD001",
            patient_id="P001",
            total_defense_score=8.0,
            strong_support_count=1,
            moderate_support_count=0,
        )

        weights = agent._calculate_evidence_weights(prosecution, defense)

        # net_score = defense_score - abs(prosecution_score) = 8.0 - 5.0 = 3.0
        assert weights["net_score"] == 3.0

    def test_judge_verdict_build(
        self, sample_order, sample_patient, prosecution_result_critical, defense_result_with_support
    ):
        """测试 Verdict 对象构建"""
        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution_result_critical, defense_result_with_support)

        verdict = result.verdict
        assert verdict.order_id == "ORD001"
        assert verdict.patient_id == "P001"
        assert verdict.prosecution_score == -10.0
        assert verdict.defense_score == 8.0
        assert verdict.net_score == -2.0
        assert verdict.prosecution_evidence_count == 1
        assert verdict.defense_evidence_count == 1

    def test_judge_approve_when_safe(
        self, sample_order, sample_patient
    ):
        """测试安全医嘱批准"""
        # 无风险证据，无支持证据
        prosecution = ProsecutionResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[],
            total_risk_score=0.0,
            critical_count=0,
            high_risk_count=0,
        )
        defense = DefenseResult(
            order_id="ORD001",
            patient_id="P001",
            evidence_list=[],
            total_defense_score=0.0,
            strong_support_count=0,
            moderate_support_count=0,
        )

        agent = JudgeAgent(mock_mode=True)
        result = agent.judge(sample_order, sample_patient, prosecution, defense)

        assert result.verdict.decision == VerdictDecision.APPROVED
        assert result.risk_level == "low"


class TestAgentIntegration:
    """测试 Agent 集成场景"""

    @pytest.fixture
    def sample_order(self):
        """创建测试医嘱"""
        return Order(
            order_id="ORD001",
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
    def sample_patient(self):
        """创建测试患者"""
        return Patient(
            patient_id="P001",
            name="张三",
            age=65,
            gender="男",
            weight=70.0,
            height=170.0,
            diagnosis="社区获得性肺炎",
            allergies=["青霉素"],
            is_elderly=True,
        )

    def test_full_trial_flow(
        self, sample_order, sample_patient
    ):
        """测试完整审判流程"""
        # 创建证据
        risk_evidence = Evidence(
            evidence_id="EV001",
            order_id="ORD001",
            evidence_type=EvidenceType.RISK,
            title="患者过敏",
            description="患者有青霉素过敏史",
            severity=EvidenceSeverity.CRITICAL,
            score=-10.0,
            party="prosecutor",
        )
        prosecution_bundle = EvidenceBundle(
            bundle_id="EB001",
            order_id="ORD001",
            bundle_type="prosecution",
            evidences=[risk_evidence],
            total_score=-10.0,
            severity_summary={"critical": 1, "high": 0, "moderate": 0, "low": 0, "info": 0},
        )

        benefit_evidence = Evidence(
            evidence_id="EV002",
            order_id="ORD001",
            evidence_type=EvidenceType.GUIDELINE,
            title="指南推荐",
            description="符合指南推荐",
            severity=EvidenceSeverity.HIGH,
            score=8.0,
            party="defense",
        )
        defense_bundle = EvidenceBundle(
            bundle_id="EB002",
            order_id="ORD001",
            bundle_type="defense",
            evidences=[benefit_evidence],
            total_score=8.0,
            severity_summary={"critical": 0, "high": 1, "moderate": 0, "low": 0, "info": 0},
        )

        # 执行起诉
        prosecutor = ProsecutorAgent(mock_mode=True)
        prosecution_result = prosecutor.prosecute(sample_order, sample_patient, prosecution_bundle)

        # 执行辩护
        defense = DefenseAgent(mock_mode=True)
        defense_result = defense.defend(sample_order, sample_patient, defense_bundle)

        # 执行裁决
        judge = JudgeAgent(mock_mode=True)
        judge_result = judge.judge(sample_order, sample_patient, prosecution_result, defense_result)

        # 验证结果
        assert isinstance(prosecution_result, ProsecutionResult)
        assert isinstance(defense_result, DefenseResult)
        assert isinstance(judge_result, JudgeResult)
        assert judge_result.verdict is not None
        assert judge_result.verdict.decision == VerdictDecision.REJECTED


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
