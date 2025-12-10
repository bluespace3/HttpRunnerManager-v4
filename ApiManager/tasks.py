# Create your tasks here
from __future__ import absolute_import, unicode_literals

import json
import os
import shutil
import subprocess
import sys
import time

from celery import shared_task
from django.core.exceptions import ObjectDoesNotExist

from ApiManager.models import ProjectInfo
from ApiManager.utils.common import timestamp_to_datetime
from ApiManager.utils.emails import send_email_reports
from ApiManager.utils.operation import add_test_reports
from ApiManager.utils.runner import run_by_project, run_by_module, run_by_suite
from ApiManager.utils.testcase import get_time_stamp
import logging


# Clean up old unused functions that use deprecated HttpRunner API
# Only keep main_hrun which uses the new CLI approach


@shared_task
def main_hrun(testset_path, report_name):
    """
    用例运行
    :param testset_path: dict or list
    :param report_name: str
    :return:
    """
    # 配置日志输出到控制台
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s [%(name)s:%(lineno)d] [%(levelname)s] %(message)s',
        handlers=[
            logging.StreamHandler(),  # 输出到控制台
            logging.FileHandler(os.path.join(os.getcwd(), 'logs', 'task_execution.log'))
        ]
    )

    try:
        # Use virtual environment Python executable
        python_executable = os.path.join(os.getcwd(), 'venv', 'Scripts', 'python.exe')
        if not os.path.exists(python_executable):
            # Fallback to system Python if virtual environment doesn't exist
            python_executable = sys.executable

        # Verify that test files exist before running HttpRunner
        if os.path.exists(testset_path):
            yaml_files = []
            for root, dirs, files in os.walk(testset_path):
                for file in files:
                    if file.endswith('.yml'):
                        yaml_files.append(os.path.join(root, file))
            logging.info(f"Found {len(yaml_files)} YAML test files in {testset_path}: {yaml_files}")
        else:
            logging.error(f"Test directory does not exist: {testset_path}")

        # Run HttpRunner with --json-report to generate summary.json
        # Use direct httprunner command instead of python -m httprunner
        logging.info(f"Starting HttpRunner execution for path: {testset_path}")
        logging.info(f"Report name: {report_name}")
        logging.info(f"Python executable: {python_executable}")
        logging.info(f"Current working directory: {os.getcwd()}")
        logging.info(f"PATH environment: {os.environ.get('PATH', '')[:200]}...")

        # Generate a unique JSON report filename
        import uuid
        json_report_filename = f"{uuid.uuid4()}.summary.json"
        json_report_path = os.path.join(os.getcwd(), 'logs', json_report_filename)

        # Ensure logs directory exists
        logs_dir = os.path.join(os.getcwd(), 'logs')
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir, exist_ok=True)
            logging.info(f"Created logs directory: {logs_dir}")

        # Try direct httprunner command with full path first
        try:
            # Use full path to httprunner.exe in virtual environment
            httprunner_executable = os.path.join(os.getcwd(), 'venv', 'Scripts', 'httprunner.exe')
            if not os.path.exists(httprunner_executable):
                # Fallback to system httprunner if venv executable doesn't exist
                httprunner_executable = 'httprunner'

            logging.info(f"Using HttpRunner executable: {httprunner_executable}")
            logging.info(f"HttpRunner executable exists: {os.path.exists(httprunner_executable)}")

            # Don't capture output - let it go directly to console for real-time debugging
            logging.info(f"Executing HttpRunner command: {httprunner_executable} run {testset_path} --json-report --json-report-file={json_report_path} --log-level DEBUG")
            result = subprocess.run([
                httprunner_executable, 'run', testset_path, '--json-report', f'--json-report-file={json_report_path}', '--log-level', 'DEBUG'
            ], cwd=os.getcwd(), timeout=300)
        except (FileNotFoundError, subprocess.TimeoutExpired) as e:
            # Fallback to python -m httprunner if direct command fails
            logging.warning(f"Direct httprunner command failed with error: {e}, falling back to python -m httprunner")
            logging.info(f"Executing fallback command: {python_executable} -m httprunner run {testset_path} --json-report --json-report-file={json_report_path} --log-level DEBUG")
            result = subprocess.run([
                python_executable, '-m', 'httprunner', 'run', testset_path, '--json-report', f'--json-report-file={json_report_path}', '--log-level', 'DEBUG'
            ], cwd=os.getcwd(), timeout=300)
        logging.info(f"HttpRunner execution completed with return code: {result.returncode}")

        # Use the specific JSON report path we generated
        summary_file = json_report_path

        logging.info(f"Checking JSON report file: {summary_file}")
        logging.info(f"File exists: {os.path.exists(summary_file)}")
        if summary_file and os.path.exists(summary_file):
            logging.info(f"File size: {os.path.getsize(summary_file)} bytes")
            logging.info(f"Filename: {os.path.basename(summary_file)}")
            logging.info(f"UUID length check: {len(os.path.basename(summary_file).split('.')[0]) == 36}")

        # Ensure the file exists and has UUID format filename (to avoid processing all.summary.json)
        if summary_file and os.path.exists(summary_file) and len(os.path.basename(summary_file).split('.')[0]) == 36:
            logging.info(f"Found JSON report file: {summary_file}")
            # Read and parse the summary.json file
            with open(summary_file, 'r', encoding='utf-8') as f:
                summary = json.load(f)

            logging.info(f"Loaded JSON report, keys: {list(summary.keys())}")

            # Check if this is HttpRunner format (has 'details') or pytest-json-report format (has 'tests')
            if 'details' in summary:
                # HttpRunner native format
                logging.info("Detected HttpRunner native format")
                # add_test_reports can handle HttpRunner format directly
                pass
            elif 'tests' in summary:
                # pytest-json-report format
                logging.info("Detected pytest-json-report format")
                # pytest-json-report format
                tests = summary.get('tests', [])
                actual_tests_run = len(tests)
                actual_successes = 0
                actual_failures = 0
                actual_errors = 0
                actual_skipped = 0

                for test in tests:
                    outcome = test.get('outcome', '')
                    if outcome == 'passed':
                        actual_successes += 1
                    elif outcome == 'failed':
                        actual_failures += 1
                    elif outcome == 'error':
                        actual_errors += 1
                    elif outcome == 'skipped':
                        actual_skipped += 1

                # Also check summary section for additional info
                summary_info = summary.get('summary', {})
                if actual_tests_run == 0 and 'total' in summary_info:
                    actual_tests_run = summary_info.get('total', 0)
                    actual_successes = summary_info.get('passed', 0)
                    actual_failures = summary_info.get('failed', 0)
                    actual_errors = summary_info.get('errors', 0)
                    actual_skipped = summary_info.get('skipped', 0)

                # Ensure we have valid test counts
                if actual_tests_run == 0 and actual_successes == 0 and actual_failures == 0:
                    # Fallback: if we have tests array but no summary info, count passed tests
                    actual_tests_run = len(tests)
                    actual_successes = sum(1 for test in tests if test.get('outcome') == 'passed')
                    actual_failures = sum(1 for test in tests if test.get('outcome') == 'failed')
                    actual_errors = sum(1 for test in tests if test.get('outcome') == 'error')

                # Ensure stat dictionary exists and has required fields
                if 'stat' not in summary:
                    summary['stat'] = {}

                summary['stat']['testsRun'] = actual_tests_run
                summary['stat']['successes'] = actual_successes
                summary['stat']['failures'] = actual_failures
                summary['stat']['errors'] = actual_errors
                summary['stat']['skipped'] = actual_skipped

                # Determine overall success based on failures and errors
                summary['success'] = (actual_failures == 0 and actual_errors == 0)

                # Additional validation: if we detected pytest format but got zero tests,
                # check if there are any passed outcomes
                if 'tests' in summary and actual_tests_run == 0:
                    passed_tests = sum(1 for test in summary['tests'] if test.get('outcome') == 'passed')
                    failed_tests = sum(1 for test in summary['tests'] if test.get('outcome') == 'failed')
                    if passed_tests > 0 or failed_tests > 0:
                        summary['stat']['testsRun'] = passed_tests + failed_tests
                        summary['stat']['successes'] = passed_tests
                        summary['stat']['failures'] = failed_tests
                        summary['success'] = (failed_tests == 0)

                logging.info(f"Parsed results - Tests: {actual_tests_run}, Successes: {actual_successes}, Failures: {actual_failures}, Errors: {actual_errors}, Overall Success: {summary['success']}")

            try:
                report_path = add_test_reports(summary, report_name=report_name)
                # 注释掉自动删除报告的代码，保留HTML报告
                # if report_path:
                #     os.remove(report_path)
                logging.info(f"Report generated successfully: {report_path}")
                return 'ok'
            except Exception as report_error:
                logging.error(f"Failed to generate report: {str(report_error)}", exc_info=True)
                # 报告生成失败不应该影响整体结果，但需要记录
                return 'ok'  # 测试已经成功执行，只是报告生成失败
        else:
            # If no summary file found, create a basic failure report
            current_time = time.time()
            summary = {
                'success': False,
                'stat': {'testsRun': 0, 'successes': 0, 'failures': 0, 'errors': 0, 'skipped': 0},
                'time': {'start_at': current_time, 'duration': 0},
                'platform': {},
                'details': [{'name': 'Test Execution Failed', 'error': result.stderr or 'No summary file generated'}]
            }
            report_path = add_test_reports(summary, report_name=report_name)
            if report_path:
                os.remove(report_path)
            return 'error'

    except Exception as e:
        # Handle exceptions
        logging.error(f"Exception in main_hrun: {str(e)}", exc_info=True)
        current_time = time.time()
        summary = {
            'success': False,
            'stat': {'testsRun': 0, 'successes': 0, 'failures': 0, 'errors': 0, 'skipped': 0},
            'time': {'start_at': current_time, 'duration': 0},
            'platform': {},
            'details': [{'name': 'Test Execution Exception', 'error': str(e)}]
        }
        # 只有在真正出错时才生成异常报告
        if "No tests were executed" not in str(e) and "testsRun=0" not in str(e):
            report_path = add_test_reports(summary, report_name=report_name)
            if report_path:
                os.remove(report_path)
        return 'error'
    finally:
        if os.path.exists(testset_path) and os.path.isdir(testset_path):
            try:
                shutil.rmtree(testset_path)
            except Exception as e:
                logging.warning(f"Failed to remove testset directory {testset_path}: {str(e)}")
                # Don't let cleanup errors affect the main result


@shared_task
def scheduled_test_execution(testcase_dir_path, report_name, execution_type, execution_data, base_url, receiver=''):
    """
    定时任务执行测试用例
    :param testcase_dir_path: 临时测试用例目录路径
    :param report_name: 报告名称
    :param execution_type: 执行类型 ('project', 'module', 'suite')
    :param execution_data: 执行数据 (项目ID、模块列表或套件列表)
    :param base_url: 环境URL
    :param receiver: 邮件接收者
    :return: 执行结果
    """
    from ApiManager.utils.runner import run_by_project, run_by_module, run_by_suite
    from ApiManager.utils.operation import add_test_reports
    from ApiManager.utils.emails import send_email_reports

    try:
        # 根据执行类型生成测试用例
        if execution_type == 'project':
            run_by_project(execution_data, base_url, testcase_dir_path)
        elif execution_type == 'module':
            for module_id in execution_data:
                run_by_module(module_id, base_url, testcase_dir_path)
        elif execution_type == 'suite':
            for suite_id in execution_data:
                run_by_suite(suite_id, base_url, testcase_dir_path)

        # 执行测试
        result = main_hrun(testcase_dir_path, report_name)

        # 发送邮件（如果需要）
        if receiver and result == 'ok':
            # 获取最新的报告文件
            reports_dir = os.path.join(os.getcwd(), 'reports')
            if os.path.exists(reports_dir):
                report_files = [f for f in os.listdir(reports_dir) if f.endswith('.html')]
                if report_files:
                    latest_report = max(report_files, key=lambda f: os.path.getctime(os.path.join(reports_dir, f)))
                    report_path = os.path.join(reports_dir, latest_report)
                    send_email_reports(receiver, report_path)

        return result

    except Exception as e:
        logging.error(f"Scheduled test execution failed: {str(e)}")
        return 'error'
    finally:
        if os.path.exists(testcase_dir_path) and os.path.isdir(testcase_dir_path):
            try:
                shutil.rmtree(testcase_dir_path)
            except Exception as e:
                logging.error(f"Failed to remove testcase directory {testcase_dir_path}: {str(e)}")
                # Don't let cleanup errors affect the main result
