"""医嘱审判官 - 命令行主程序入口

用法:
    python -m src.cli --input data/sample_orders.json
    python -m src.cli --input data/sample_orders.json --output result.json --format json
    python -m src.cli --interactive
"""

import argparse
import logging
import os
import sys
from pathlib import Path

from .data.order_reader import OrderReader
from .exceptions import (
    APIKeyError,
    ConfigurationError,
    FileFormatError,
    OrderCourtError,
    TrialTimeoutError,
)
from .reports.verdict_report import ReportFormat, VerdictReportGenerator
from .trial.trial_engine import create_trial_engine


def setup_logging(verbose: bool = False, log_file: str | None = None) -> None:
    """配置日志输出

    Args:
        verbose: 是否输出详细日志
        log_file: 可选的日志文件路径
    """
    level = logging.DEBUG if verbose else logging.INFO

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # 清除现有处理器
    root_logger.handlers.clear()

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # 文件处理器（可选）
    if log_file:
        try:
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setLevel(level)
            file_formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)
        except Exception as e:
            print(f"警告: 无法创建日志文件 {log_file}: {e}", file=sys.stderr)


def print_error(message: str, code: str | None = None, details: dict | None = None) -> None:
    """格式化输出错误信息

    Args:
        message: 错误消息
        code: 错误代码
        details: 额外详情
    """
    if code:
        print(f"\n错误 [{code}]: {message}", file=sys.stderr)
    else:
        print(f"\n错误: {message}", file=sys.stderr)

    if details:
        for key, value in details.items():
            print(f"  {key}: {value}", file=sys.stderr)


def graceful_exit(exit_code: int = 1, error: Exception | None = None) -> None:
    """优雅退出程序

    Args:
        exit_code: 退出码
        error: 可选的异常对象
    """
    logger = logging.getLogger(__name__)

    if error:
        if isinstance(error, OrderCourtError):
            print_error(error.message, error.code, error.details)
            logger.error(f"程序异常退出: [{error.code}] {error.message}", exc_info=True)
        elif isinstance(error, TrialTimeoutError):
            print_error(str(error), "TRIAL_TIMEOUT")
            logger.error(f"审判超时: {error}")
        elif isinstance(error, FileFormatError):
            print_error(str(error), "FILE_FORMAT_ERROR", error.details)
            logger.error(f"文件格式错误: {error}", exc_info=True)
        elif isinstance(error, APIKeyError):
            print_error(str(error), "API_KEY_ERROR", error.details)
            logger.error(f"API 密钥错误: {error}")
        elif isinstance(error, ConfigurationError):
            print_error(str(error), "CONFIG_ERROR", error.details)
            logger.error(f"配置错误: {error}", exc_info=True)
        elif isinstance(error, KeyboardInterrupt):
            print("\n\n操作已取消", file=sys.stderr)
            logger.info("用户取消操作")
        else:
            print_error(str(error))
            logger.error(f"未预期的错误: {error}", exc_info=True)
    else:
        logger.info(f"程序正常退出 (exit_code={exit_code})")

    sys.exit(exit_code)


def parse_args() -> argparse.Namespace:
    """解析命令行参数

    Returns:
        argparse.Namespace: 解析后的参数
    """
    parser = argparse.ArgumentParser(
        prog="order-court-judge",
        description="医嘱审判官 - 用法律推理框架审判每个用药决策",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 审判单个文件中的所有医嘱
  python -m src.cli --input data/sample_orders.json

  # 输出为 Markdown 格式
  python -m src.cli --input data/sample_orders.json --format markdown

  # 保存结果到文件
  python -m src.cli --input data/sample_orders.json --output result.json --format json

  # 使用特定模型
  python -m src.cli --input data/sample_orders.json --model claude-opus-4-5

  # 交互式审判模式
  python -m src.cli --interactive

  # Verbose 日志输出
  python -m src.cli --input data/sample_orders.json --verbose
        """
    )

    # 输入输出参数
    parser.add_argument(
        "-i", "--input",
        type=str,
        help="输入文件路径（支持 JSON、CSV、Excel 格式）"
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        help="输出文件路径（默认输出到终端）"
    )

    parser.add_argument(
        "-f", "--format",
        type=str,
        choices=["json", "markdown", "terminal"],
        default="terminal",
        help="输出格式（默认: terminal）"
    )

    # 模型参数
    parser.add_argument(
        "-m", "--model",
        type=str,
        default="claude-opus-4-5",
        help="使用的 LLM 模型（默认: claude-opus-4-5）"
    )

    # API 密钥
    parser.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Anthropic API 密钥（也可通过 ANTHROPIC_API_KEY 环境变量设置）"
    )

    # Mock 模式
    parser.add_argument(
        "--mock",
        action="store_true",
        default=True,
        help="使用模拟模式（默认开启，不消耗 API 额度）"
    )

    parser.add_argument(
        "--no-mock",
        action="store_true",
        help="禁用模拟模式，使用真实 API"
    )

    # 交互式模式
    parser.add_argument(
        "--interactive", "-I",
        action="store_true",
        help="启动交互式审判模式"
    )

    # 详细输出
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="输出详细日志信息"
    )

    # 批量参数
    parser.add_argument(
        "--batch",
        action="store_true",
        default=True,
        help="启用批量审判模式（默认）"
    )

    parser.add_argument(
        "--single",
        action="store_true",
        help="只审判第一条医嘱"
    )

    # 超时设置
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="单条医嘱审判超时时间（秒，默认 300）"
    )

    # 并行数
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="批量审判并行工作数（默认 4）"
    )

    return parser.parse_args()


def get_report_format(format_str: str) -> ReportFormat:
    """将字符串转换为 ReportFormat 枚举

    Args:
        format_str: 格式字符串

    Returns:
        ReportFormat: 报告格式枚举
    """
    format_map = {
        "json": ReportFormat.JSON,
        "markdown": ReportFormat.MARKDOWN,
        "terminal": ReportFormat.TERMINAL,
    }
    return format_map.get(format_str, ReportFormat.TERMINAL)


def run_file_mode(
    input_file: str,
    output_file: str | None,
    format_str: str,
    model: str,
    api_key: str | None,
    mock_mode: bool,
    timeout: int,
    workers: int,
    single: bool,
    verbose: bool
) -> None:
    """文件审判模式

    Args:
        input_file: 输入文件路径
        output_file: 输出文件路径
        format_str: 报告格式
        model: 使用的模型
        api_key: API 密钥
        mock_mode: 是否使用模拟模式
        timeout: 超时时间
        workers: 并行工作数
        single: 是否只审判第一条
        verbose: 是否输出详细日志
    """
    logger = logging.getLogger(__name__)

    # 读取数据
    logger.info(f"读取输入文件: {input_file}")
    try:
        reader = OrderReader()
        order_data = reader.read(input_file)
    except FileNotFoundError:
        logger.error(f"文件不存在: {input_file}")
        print_error(f"文件不存在: {input_file}", "FILE_NOT_FOUND")
        sys.exit(1)
    except FileFormatError as e:
        logger.error(f"文件格式错误: {e}")
        print_error(str(e), "FILE_FORMAT_ERROR", e.details)
        sys.exit(1)
    except Exception as e:
        logger.error(f"读取文件失败: {e}")
        print_error(f"读取文件失败: {e}")
        sys.exit(1)

    if not order_data.orders:
        logger.warning("文件中没有找到医嘱数据")
        print("警告: 文件中没有找到医嘱数据", file=sys.stderr)
        sys.exit(0)

    logger.info(f"成功读取 {len(order_data.orders)} 条医嘱")

    # 验证数据
    warnings = reader.validate_data(order_data)
    for warning in warnings:
        logger.warning(warning)

    # 创建审判引擎
    logger.info(f"创建审判引擎 (model={model}, mock={mock_mode})")
    engine = create_trial_engine(
        api_key=api_key,
        model=model,
        mock_mode=mock_mode
    )

    # 创建报告生成器
    report_generator = VerdictReportGenerator()

    # 确定要审判的医嘱
    orders_to_judge = order_data.orders
    patients_list = [order_data.patients.get(o.patient_id) for o in orders_to_judge]

    if single:
        orders_to_judge = [orders_to_judge[0]]
        patients_list = [patients_list[0]]
        logger.info("单条审判模式，只审判第一条医嘱")

    logger.info(f"开始审判，共 {len(orders_to_judge)} 条医嘱")

    # 执行审判
    if len(orders_to_judge) == 1:
        # 单条审判
        order = orders_to_judge[0]
        patient = patients_list[0]

        if patient is None:
            # 创建最小化患者对象
            from .models.patient import Patient
            patient = Patient(patient_id=order.patient_id)

        result = engine.conduct_trial(
            order=order,
            patient=patient,
            timeout=timeout
        )

        # 生成报告
        report_format = get_report_format(format_str)
        if output_file:
            report = report_generator.generate(result, format=report_format)
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(report)
            logger.info(f"报告已保存到: {output_file}")
        else:
            # 输出到终端
            if report_format == ReportFormat.TERMINAL:
                report_generator.print_terminal(result)
            else:
                report = report_generator.generate(result, format=report_format)
                print(report)

        # 输出摘要
        _print_trial_summary(result)

    else:
        # 批量审判
        def progress_callback(completed: int, total: int, result):
            pct = completed / total * 100
            print(f"\r进度: {completed}/{total} ({pct:.1f}%)", end="", flush=True)

        print(f"开始批量审判 {len(orders_to_judge)} 条医嘱...")

        batch_result = engine.conduct_batch_trial(
            orders=orders_to_judge,
            patients=patients_list,
            timeout_per_order=timeout,
            max_workers=workers,
            progress_callback=progress_callback
        )

        print()  # 换行

        # 生成批量报告
        report_format = get_report_format(format_str)
        if output_file:
            report = report_generator.generate_batch_report(batch_result, format=report_format)
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(report)
            logger.info(f"批量报告已保存到: {output_file}")
        else:
            if report_format == ReportFormat.TERMINAL:
                # 终端输出：逐个打印详细报告
                for trial_result in batch_result.results:
                    print("\n" + "=" * 60)
                    report_generator.print_terminal(trial_result)
            else:
                report = report_generator.generate_batch_report(batch_result, format=report_format)
                print(report)

        # 输出批量摘要
        _print_batch_summary(batch_result)


def run_interactive_mode(
    model: str,
    api_key: str | None,
    mock_mode: bool,
    timeout: int,
    verbose: bool
) -> None:
    """交互式审判模式

    Args:
        model: 使用的模型
        api_key: API 密钥
        mock_mode: 是否使用模拟模式
        timeout: 超时时间
        verbose: 是否输出详细日志
    """
    logging.getLogger(__name__)

    print("=" * 60)
    print("  医嘱审判官 - 交互式审判模式")
    print("=" * 60)
    print()
    print("请输入医嘱信息（直接回车使用默认值）")
    print()

    # 创建审判引擎
    engine = create_trial_engine(
        api_key=api_key,
        model=model,
        mock_mode=mock_mode
    )

    report_generator = VerdictReportGenerator()

    while True:
        print()
        print("-" * 40)
        print("输入医嘱信息（输入 'q' 退出）")
        print("-" * 40)

        # 读取医嘱信息
        order_id = input("医嘱ID [ORD001]: ").strip() or "ORD001"
        if order_id.lower() == 'q':
            break

        patient_id = input("患者ID [P001]: ").strip() or "P001"
        if patient_id.lower() == 'q':
            break

        patient_name = input("患者姓名 [张三]: ").strip() or "张三"
        if patient_name.lower() == 'q':
            break

        # 读取性别
        gender_input = input("性别 (M/F) [M]: ").strip() or "M"
        if gender_input.lower() == 'q':
            break
        gender = "男" if gender_input.upper() == "M" else "女"

        # 读取年龄
        age_input = input("年龄 [65]: ").strip() or "65"
        if age_input.lower() == 'q':
            break
        try:
            age = int(age_input)
        except ValueError:
            age = 65

        # 读取诊断
        diagnosis = input("诊断 [高血压，冠心病]: ").strip() or "高血压，冠心病"
        if diagnosis.lower() == 'q':
            break

        # 读取药品名称
        drug_name = input("药品名称 [阿司匹林]: ").strip() or "阿司匹林"
        if drug_name.lower() == 'q':
            break

        # 读取剂量
        dosage = input("剂量 [100]: ").strip() or "100"
        if dosage.lower() == 'q':
            break

        # 读取单位
        unit = input("单位 [mg]: ").strip() or "mg"
        if unit.lower() == 'q':
            break

        # 读取给药途径
        route = input("给药途径 (口服/静脉/肌肉/皮下/外用) [口服]: ").strip() or "口服"
        if route.lower() == 'q':
            break

        # 读取频率
        frequency = input("频率 (每日1次/每日2次/每日3次/必要时) [每日1次]: ").strip() or "每日1次"
        if frequency.lower() == 'q':
            break

        # 构建医嘱对象
        from datetime import date

        from .models.order import Order
        from .models.patient import Patient

        patient = Patient(
            patient_id=patient_id,
            name=patient_name,
            gender=gender,
            age=age,
            diagnosis=diagnosis
        )

        order = Order(
            order_id=order_id,
            patient_id=patient_id,
            patient_name=patient_name,
            item_type="药品",
            item_name=drug_name,
            dosage=float(dosage),
            unit=unit,
            route=route,
            frequency=frequency,
            order_date=date.today(),
            diagnosis=diagnosis
        )

        print()
        print("正在审判，请稍候...")

        # 执行审判
        result = engine.conduct_trial(
            order=order,
            patient=patient,
            timeout=timeout
        )

        # 输出报告
        print()
        report_generator.print_terminal(result)
        _print_trial_summary(result)

        print()
        print("审判完成！")


def _print_trial_summary(result) -> None:
    """打印审判结果摘要

    Args:
        result: 审判结果
    """
    print()
    print("=" * 60)
    print("  审判摘要")
    print("=" * 60)

    print(f"审判ID: {result.trial_id}")
    print(f"状态: {result.status.value if result.status else '未知'}")

    if result.error:
        print(f"错误: {result.error}")
    elif result.judge_result and result.judge_result.verdict:
        verdict = result.judge_result.verdict
        decision_text = {
            "approved": "批准",
            "rejected": "拒绝",
            "modified": "建议修改",
            "conditional": "有条件批准",
            "deferred": "暂缓决定"
        }.get(verdict.decision.value, verdict.decision.value)
        print(f"裁决: {decision_text}")
        print(f"风险等级: {result.judge_result.risk_level}")
        print(f"净得分: {verdict.net_score:.1f}")

    if result.total_duration_seconds:
        print(f"耗时: {result.total_duration_seconds:.1f}秒")


def _print_batch_summary(batch_result) -> None:
    """打印批量审判结果摘要

    Args:
        batch_result: 批量审判结果
    """
    print()
    print("=" * 60)
    print("  批量审判摘要")
    print("=" * 60)

    print(f"批次ID: {batch_result.batch_id}")
    print(f"总医嘱数: {batch_result.total_orders}")
    print(f"成功: {batch_result.successful_trials}")
    print(f"失败: {batch_result.failed_trials}")
    print(f"超时: {batch_result.timed_out_trials}")
    print(f"成功率: {batch_result.success_rate():.1f}%")


def main() -> None:
    """主程序入口"""
    try:
        args = parse_args()

        # 配置日志
        setup_logging(verbose=args.verbose)

        # 获取 API 密钥
        api_key = args.api_key or os.environ.get("ANTHROPIC_API_KEY")

        # 确定 mock 模式
        mock_mode = not args.no_mock

        # 交互式模式
        if args.interactive:
            run_interactive_mode(
                model=args.model,
                api_key=api_key,
                mock_mode=mock_mode,
                timeout=args.timeout,
                verbose=args.verbose
            )
            return

        # 文件模式需要输入文件
        if not args.input:
            print("错误: --interactive 或 --input 参数必须指定其中一个", file=sys.stderr)
            print("使用 --help 查看帮助信息", file=sys.stderr)
            sys.exit(1)

        # 执行文件审判
        run_file_mode(
            input_file=args.input,
            output_file=args.output,
            format_str=args.format,
            model=args.model,
            api_key=api_key,
            mock_mode=mock_mode,
            timeout=args.timeout,
            workers=args.workers,
            single=args.single,
            verbose=args.verbose
        )

    except KeyboardInterrupt:
        graceful_exit(exit_code=130, error=KeyboardInterrupt())
    except OrderCourtError as e:
        graceful_exit(exit_code=1, error=e)
    except Exception as e:
        graceful_exit(exit_code=1, error=e)


if __name__ == "__main__":
    main()
