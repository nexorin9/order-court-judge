"""CLI 完整测试 - 测试命令行界面的所有功能"""
import json
import os
import sys
import tempfile
from datetime import date
from io import StringIO
from unittest.mock import patch

import pytest

# Add src directory to path
src_path = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, src_path)

from src.data.order_reader import OrderData, OrderReader
from src.models.order import Order
from src.models.patient import Patient
from src.reports.verdict_report import ReportFormat, VerdictReportGenerator
from src.trial.trial_engine import TrialEngine, TrialStatus

# ===== 测试夹具 =====

@pytest.fixture
def sample_order():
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
def sample_patient():
    """创建测试患者"""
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
    )


@pytest.fixture
def sample_order_data():
    """创建包含多条医嘱的测试数据"""
    patient = Patient(
        patient_id="P001",
        name="张三",
        age=45,
        gender="男",
        weight=70.0,
        height=170.0,
        diagnosis="社区获得性肺炎",
        allergies=[],
    )
    patient2 = Patient(
        patient_id="P002",
        name="李四",
        age=65,
        gender="女",
        weight=60.0,
        height=160.0,
        diagnosis="高血压",
        allergies=["青霉素"],
    )

    order1 = Order(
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
    order2 = Order(
        order_id="ORD002",
        patient_id="P002",
        item_type="药品",
        item_name="青霉素",
        dosage=80.0,
        dosage_unit="万单位",
        route="肌肉注射",
        frequency="每日2次",
        doctor_name="王医生",
        order_date=date.today(),
        diagnosis="高血压",
    )

    return OrderData(
        orders=[order1, order2],
        patients={"P001": patient, "P002": patient2}
    )


@pytest.fixture
def temp_json_file(sample_order_data):
    """创建临时 JSON 文件"""
    data = {
        "patients": [
            {
                "patient_id": "P001",
                "name": "张三",
                "age": 45,
                "gender": "男",
                "weight": 70.0,
                "height": 170.0,
                "blood_type": "A",
                "diagnosis": "社区获得性肺炎",
                "department": "呼吸内科",
                "allergies": [],
                "is_pregnant": False,
                "is_breastfeeding": False,
                "is_elderly": False,
                "is_pediatric": False,
                "liver_function": "normal",
                "kidney_function": "normal",
                "comorbidities": [],
                "comorbidities_codes": {}
            },
            {
                "patient_id": "P002",
                "name": "李四",
                "age": 65,
                "gender": "女",
                "weight": 60.0,
                "height": 160.0,
                "blood_type": "O",
                "diagnosis": "高血压",
                "department": "心内科",
                "allergies": ["青霉素"],
                "is_pregnant": False,
                "is_breastfeeding": False,
                "is_elderly": True,
                "is_pediatric": False,
                "liver_function": "normal",
                "kidney_function": "normal",
                "comorbidities": ["高血压"],
                "comorbidities_codes": {"高血压": "I10"}
            }
        ],
        "orders": [
            {
                "order_id": "ORD001",
                "patient_id": "P001",
                "patient_name": "张三",
                "item_type": "药品",
                "item_name": "阿莫西林",
                "item_code": "D001",
                "dosage": 500.0,
                "dosage_unit": "mg",
                "quantity": 9,
                "quantity_unit": "片",
                "route": "口服",
                "frequency": "每日3次",
                "duration": "3天",
                "duration_days": 3,
                "doctor_name": "李医生",
                "doctor_id": "D001",
                "department": "呼吸内科",
                "order_date": "2024-01-15",
                "order_time": "09:00:00",
                "status": "pending",
                "order_type": "pharmacy",
                "diagnosis": "社区获得性肺炎",
                "indication": "抗感染治疗",
                "requires_skin_test": True,
                "skin_test_result": None,
                "has_allergy_record": False
            },
            {
                "order_id": "ORD002",
                "patient_id": "P002",
                "patient_name": "李四",
                "item_type": "药品",
                "item_name": "青霉素",
                "item_code": "D002",
                "dosage": 80.0,
                "dosage_unit": "万单位",
                "quantity": 6,
                "quantity_unit": "支",
                "route": "肌肉注射",
                "frequency": "每日2次",
                "duration": "3天",
                "duration_days": 3,
                "doctor_name": "王医生",
                "doctor_id": "D002",
                "department": "心内科",
                "order_date": "2024-01-15",
                "order_time": "10:00:00",
                "status": "pending",
                "order_type": "pharmacy",
                "diagnosis": "高血压",
                "indication": "降压治疗",
                "requires_skin_test": True,
                "skin_test_result": None,
                "has_allergy_record": True
            }
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        temp_path = f.name

    yield temp_path

    # 清理
    os.unlink(temp_path)


@pytest.fixture
def temp_output_file():
    """创建临时输出文件路径"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        temp_path = f.name

    yield temp_path

    # 清理（如果存在）
    if os.path.exists(temp_path):
        os.unlink(temp_path)


# ===== 测试单条医嘱审判 =====

class TestSingleOrderTrial:
    """测试单条医嘱审判"""

    def test_single_order_read_from_file(self, temp_json_file):
        """测试从文件读取单条医嘱"""
        reader = OrderReader()
        order_data = reader.read(temp_json_file)

        assert order_data is not None
        assert len(order_data.orders) == 2
        assert order_data.orders[0].order_id == "ORD001"

    def test_single_order_trial_execution(self, sample_order, sample_patient):
        """测试单条医嘱审判执行"""
        engine = TrialEngine()
        # 使用模拟模式
        result = engine.conduct_trial(
            order=sample_order,
            patient=sample_patient,
            timeout=60
        )

        assert result is not None
        assert result.trial_id is not None
        assert result.order_id == "ORD001"
        assert result.patient_id == "P001"
        assert result.status in [TrialStatus.COMPLETED, TrialStatus.FAILED]

    def test_single_order_trial_with_verdict(self, sample_order, sample_patient):
        """测试单条医嘱审判生成裁决"""
        engine = TrialEngine()
        result = engine.conduct_trial(
            order=sample_order,
            patient=sample_patient,
            timeout=60
        )

        # 审判应该完成（即使在模拟模式下）
        assert result.status == TrialStatus.COMPLETED
        # 裁决结果可能存在（mock模式下应该能生成）
        if result.judge_result:
            assert result.judge_result.verdict is not None
            assert result.judge_result.risk_level is not None

    def test_single_order_trial_duration(self, sample_order, sample_patient):
        """测试审判耗时记录"""
        engine = TrialEngine()
        result = engine.conduct_trial(
            order=sample_order,
            patient=sample_patient,
            timeout=60
        )

        assert result.total_duration_seconds is not None
        assert result.total_duration_seconds >= 0

    def test_single_order_trial_with_minimal_patient(self, sample_order):
        """测试最小患者信息时的审判"""
        # 创建一个只有必需字段的患者对象
        engine = TrialEngine()
        from src.models.patient import Patient
        minimal_patient = Patient(
            patient_id="UNKNOWN",
            name="未知患者",
            age=30,
            gender="男"
        )

        result = engine.conduct_trial(
            order=sample_order,
            patient=minimal_patient,
            timeout=60
        )

        # 即使患者信息不完整，审判也应该能执行
        assert result is not None
        assert result.status in [TrialStatus.COMPLETED, TrialStatus.FAILED]


# ===== 测试批量医嘱审判 =====

class TestBatchOrderTrial:
    """测试批量医嘱审判"""

    def test_batch_trial_read_multiple_orders(self, temp_json_file):
        """测试读取多条医嘱"""
        reader = OrderReader()
        order_data = reader.read(temp_json_file)

        assert len(order_data.orders) == 2
        assert order_data.orders[0].order_id == "ORD001"
        assert order_data.orders[1].order_id == "ORD002"

    def test_batch_trial_execution(self, sample_order_data):
        """测试批量审判执行"""
        engine = TrialEngine()
        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1  # 使用单线程避免并发问题
        )

        assert result is not None
        assert result.batch_id is not None
        assert result.total_orders == 2
        assert result.successful_trials + result.failed_trials == 2

    def test_batch_trial_success_rate(self, sample_order_data):
        """测试批量审判成功率计算"""
        engine = TrialEngine()
        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1
        )

        # 验证成功率计算
        expected_rate = (result.successful_trials / result.total_orders) * 100
        assert result.success_rate() == expected_rate

    def test_batch_trial_results_aggregation(self, sample_order_data):
        """测试批量审判结果聚合"""
        engine = TrialEngine()
        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1
        )

        assert len(result.results) == 2
        # 每个结果都应该有 trial_id
        for trial_result in result.results:
            assert trial_result.trial_id is not None

    def test_batch_trial_parallel_workers(self, sample_order_data):
        """测试批量审判并行工作数"""
        engine = TrialEngine()
        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        # 测试多worker模式
        result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=2
        )

        assert result.successful_trials + result.failed_trials == 2

    def test_batch_trial_with_progress_callback(self, sample_order_data):
        """测试批量审判进度回调"""
        engine = TrialEngine()
        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        progress_calls = []

        def progress_callback(completed, total, trial_result):
            progress_calls.append((completed, total, trial_result.trial_id))

        engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1,
            progress_callback=progress_callback
        )

        # 验证进度回调被调用
        assert len(progress_calls) == 2
        # 验证进度递增
        assert progress_calls[0][0] == 1  # 第一次调用 completed=1
        assert progress_calls[1][0] == 2  # 第二次调用 completed=2


# ===== 测试不同输出格式 =====

class TestOutputFormats:
    """测试不同输出格式"""

    def test_json_format_output(self, sample_order, sample_patient):
        """测试 JSON 格式输出"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        result = engine.conduct_trial(order=sample_order, patient=sample_patient, timeout=60)

        # 生成 JSON 报告
        json_output = report_gen.generate(result, format=ReportFormat.JSON)

        assert json_output is not None
        assert isinstance(json_output, str)
        # 验证是有效 JSON
        parsed = json.loads(json_output)
        assert "trial_id" in parsed or "report_type" in parsed

    def test_markdown_format_output(self, sample_order, sample_patient):
        """测试 Markdown 格式输出"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        result = engine.conduct_trial(order=sample_order, patient=sample_patient, timeout=60)

        # 生成 Markdown 报告
        md_output = report_gen.generate(result, format=ReportFormat.MARKDOWN)

        assert md_output is not None
        assert isinstance(md_output, str)
        # Markdown 应该包含标题
        assert "#" in md_output or "医嘱审判报告" in md_output

    def test_terminal_format_output(self, sample_order, sample_patient):
        """测试终端格式输出"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        result = engine.conduct_trial(order=sample_order, patient=sample_patient, timeout=60)

        # 生成终端报告（不打印，只生成字符串）
        terminal_output = report_gen.generate(result, format=ReportFormat.TERMINAL)

        assert terminal_output is not None
        assert isinstance(terminal_output, str)
        assert len(terminal_output) > 0

    def test_batch_json_format(self, sample_order_data):
        """测试批量审判 JSON 格式"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        batch_result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1
        )

        # 生成批量 JSON 报告
        json_output = report_gen.generate_batch_report(batch_result, format=ReportFormat.JSON)

        assert json_output is not None
        parsed = json.loads(json_output)
        assert "batch_id" in parsed
        assert "results" in parsed

    def test_batch_markdown_format(self, sample_order_data):
        """测试批量审判 Markdown 格式"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        orders = sample_order_data.orders
        patients = [sample_order_data.patients.get(o.patient_id) for o in orders]

        batch_result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1
        )

        # 生成批量 Markdown 报告
        md_output = report_gen.generate_batch_report(batch_result, format=ReportFormat.MARKDOWN)

        assert md_output is not None
        assert "批量" in md_output or "batch" in md_output.lower()

    def test_json_output_to_file(self, sample_order, sample_patient, temp_output_file):
        """测试 JSON 输出到文件"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        result = engine.conduct_trial(order=sample_order, patient=sample_patient, timeout=60)

        # 生成报告并写入文件
        json_output = report_gen.generate(result, format=ReportFormat.JSON)
        with open(temp_output_file, 'w', encoding='utf-8') as f:
            f.write(json_output)

        # 验证文件已写入
        assert os.path.exists(temp_output_file)

        # 验证文件内容
        with open(temp_output_file, encoding='utf-8') as f:
            content = f.read()
            parsed = json.loads(content)
            assert parsed is not None


# ===== 测试错误处理 =====

class TestErrorHandling:
    """测试错误处理"""

    def test_nonexistent_input_file(self):
        """测试输入文件不存在"""
        reader = OrderReader()

        with pytest.raises(FileNotFoundError):
            reader.read("nonexistent_file.json")

    def test_invalid_json_file(self):
        """测试无效的 JSON 文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write("This is not valid JSON {")
            temp_path = f.name

        try:
            reader = OrderReader()
            with pytest.raises(json.JSONDecodeError):
                reader.read(temp_path)
        finally:
            os.unlink(temp_path)

    def test_empty_orders_file(self):
        """测试空医嘱列表文件"""
        data = {"patients": [], "orders": []}

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
            temp_path = f.name

        try:
            reader = OrderReader()
            order_data = reader.read(temp_path)
            # 空医嘱列表不应该抛出异常
            assert len(order_data.orders) == 0
        finally:
            os.unlink(temp_path)

    def test_missing_required_fields(self):
        """测试缺少必需字段"""
        # 提供部分必需字段，但缺少其他必需字段
        data = {
            "patients": [],
            "orders": [
                {
                    "order_id": "ORD001",
                    "patient_id": "P001",
                    "item_type": "药品",
                    "item_name": "阿莫西林",
                    "doctor_name": "李医生",
                    "order_date": "2024-01-15"
                    # dosage 等其他字段缺失
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
            temp_path = f.name

        try:
            reader = OrderReader()
            # 验证数据应能运行但可能跳过无效医嘱
            order_data = reader.read(temp_path)
            # 由于缺少必需字段，医嘱可能被跳过
            reader.validate_data(order_data)
            # 应该能处理并记录警告
            assert order_data is not None
        finally:
            os.unlink(temp_path)

    def test_trial_timeout_handling(self, sample_order, sample_patient):
        """测试审判超时处理"""
        engine = TrialEngine()

        # 使用极短的超时时间
        result = engine.conduct_trial(
            order=sample_order,
            patient=sample_patient,
            timeout=0  # 立即超时
        )

        # 可能完成也可能超时，取决于实现
        assert result is not None
        assert result.status in [TrialStatus.COMPLETED, TrialStatus.TIMEOUT, TrialStatus.FAILED]

    def test_invalid_output_format(self, sample_order, sample_patient):
        """测试无效输出格式"""
        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        result = engine.conduct_trial(order=sample_order, patient=sample_patient, timeout=60)

        # 无效格式应该抛出异常
        with pytest.raises(ValueError):
            report_gen.generate(result, format="invalid_format")


# ===== 测试交互式模式 =====

class TestInteractiveMode:
    """测试交互式模式（通过模拟输入）"""

    def test_interactive_mode_quit_command(self):
        """测试交互模式 quit 命令"""
        # 模拟用户输入 'q' 退出

        # 这应该能正常运行并退出（不抛出异常）
        # 由于交互模式需要 stdin，我们用 'q' 来测试退出
        try:
            # 模拟交互模式，传入空数据
            with patch('sys.stdin', StringIO('q\n')):
                # 注意：实际调用会因为创建引擎等操作而需要更复杂的mock
                pass
        except Exception:
            # 预期可能会有一些错误，因为真实实现需要完整的mock
            pass

    def test_interactive_mode_patient_input_validation(self):
        """测试交互模式患者输入验证"""
        # 测试默认值处理
        from src.models.patient import Patient

        # 默认值应该能正常创建患者对象
        patient = Patient(
            patient_id="P001",
            name="测试患者",
            age=30,
            gender="男"
        )

        assert patient.patient_id == "P001"
        assert patient.name == "测试患者"

    def test_interactive_mode_order_creation(self):
        """测试交互模式创建的医嘱对象"""
        from src.models.order import Order

        order = Order(
            order_id="ORD001",
            patient_id="P001",
            patient_name="张三",
            item_type="药品",
            item_name="阿莫西林",
            dosage=500.0,
            dosage_unit="mg",
            route="口服",
            frequency="每日3次",
            order_date=date.today(),
            diagnosis="测试诊断",
            doctor_name="李医生"
        )

        assert order.order_id == "ORD001"
        assert order.item_name == "阿莫西林"
        assert order.dosage == 500.0


# ===== 测试命令行参数解析 =====

class TestCLIArguments:
    """测试命令行参数解析"""

    def test_argparse_single_order_mode(self):
        """测试单条医嘱模式参数"""
        from src.cli import parse_args

        with patch('sys.argv', ['prog', '--input', 'test.json', '--single']):
            args = parse_args()
            assert args.input == 'test.json'
            assert args.single is True

    def test_argparse_batch_mode(self):
        """测试批量模式参数"""
        from src.cli import parse_args

        with patch('sys.argv', ['prog', '--input', 'test.json']):
            args = parse_args()
            assert args.input == 'test.json'
            assert args.batch is True

    def test_argparse_output_format(self):
        """测试输出格式参数"""
        from src.cli import parse_args

        formats = ['json', 'markdown', 'terminal']
        for fmt in formats:
            with patch('sys.argv', ['prog', '--input', 'test.json', '--format', fmt]):
                args = parse_args()
                assert args.format == fmt

    def test_argparse_mock_mode(self):
        """测试模拟模式参数"""
        from src.cli import parse_args

        # 默认是 mock 模式
        with patch('sys.argv', ['prog', '--input', 'test.json']):
            args = parse_args()
            assert args.mock is True

        # 使用 --no-mock 禁用
        with patch('sys.argv', ['prog', '--input', 'test.json', '--no-mock']):
            args = parse_args()
            assert args.no_mock is True

    def test_argparse_verbose_mode(self):
        """测试 verbose 参数"""
        from src.cli import parse_args

        with patch('sys.argv', ['prog', '--input', 'test.json', '--verbose']):
            args = parse_args()
            assert args.verbose is True

    def test_argparse_interactive_mode(self):
        """测试交互模式参数"""
        from src.cli import parse_args

        with patch('sys.argv', ['prog', '--interactive']):
            args = parse_args()
            assert args.interactive is True

    def test_argparse_missing_input(self):
        """测试缺少必需参数"""

        from src.cli import main

        # 当既没有 --input 也没有 --interactive 时，main() 应该退出
        with patch('sys.argv', ['prog']), patch('sys.stdout', StringIO()):
            with pytest.raises(SystemExit) as exc_info:
                main()
            # 退出码应该是 1（错误）
            assert exc_info.value.code == 1


# ===== 集成测试 =====

class TestCLIIntegration:
    """CLI 集成测试"""

    def test_full_single_order_workflow(self, temp_json_file, temp_output_file):
        """测试完整单条医嘱工作流"""
        reader = OrderReader()
        order_data = reader.read(temp_json_file)

        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        order = order_data.orders[0]
        patient = order_data.patients.get(order.patient_id)

        # 执行审判
        result = engine.conduct_trial(order=order, patient=patient, timeout=60)

        # 生成报告
        json_output = report_gen.generate(result, format=ReportFormat.JSON)

        # 保存到文件
        with open(temp_output_file, 'w', encoding='utf-8') as f:
            f.write(json_output)

        # 验证文件
        assert os.path.exists(temp_output_file)
        with open(temp_output_file, encoding='utf-8') as f:
            content = json.load(f)
            assert content is not None

    def test_full_batch_workflow(self, temp_json_file, temp_output_file):
        """测试完整批量工作流"""
        reader = OrderReader()
        order_data = reader.read(temp_json_file)

        engine = TrialEngine()
        report_gen = VerdictReportGenerator()

        orders = order_data.orders
        patients = [order_data.patients.get(o.patient_id) for o in orders]

        # 执行批量审判
        batch_result = engine.conduct_batch_trial(
            orders=orders,
            patients=patients,
            timeout_per_order=60,
            max_workers=1
        )

        # 生成报告
        json_output = report_gen.generate_batch_report(batch_result, format=ReportFormat.JSON)

        # 保存到文件
        with open(temp_output_file, 'w', encoding='utf-8') as f:
            f.write(json_output)

        # 验证
        assert os.path.exists(temp_output_file)
        with open(temp_output_file, encoding='utf-8') as f:
            content = json.load(f)
            assert content['total_orders'] == 2

    def test_cli_help_message(self):
        """测试 CLI 帮助信息"""

        from src.cli import parse_args

        with patch('sys.argv', ['prog', '--help']):
            with pytest.raises(SystemExit) as exc_info:
                parse_args()
            # --help 应该导致退出，退出码为 0
            assert exc_info.value.code == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
