import datetime
import json
import logging
import os

from django.core.exceptions import ObjectDoesNotExist
from django.db import DataError

from ApiManager import separator
from ApiManager.models import ProjectInfo, ModuleInfo, TestCaseInfo, UserInfo, EnvInfo, TestReports, DebugTalk, \
    TestSuite


logger = logging.getLogger('HttpRunnerManager')


def add_register_data(**kwargs):
    """
    用户注册信息逻辑判断及落地
    :param kwargs: dict
    :return: ok or tips
    """
    user_info = UserInfo.objects
    try:
        username = kwargs.pop('account')
        password = kwargs.pop('password')
        email = kwargs.pop('email')

        if user_info.filter(username__exact=username).filter(status=1).count() > 0:
            logger.debug('{username} 已被其他用户注册'.format(username=username))
            return '该用户名已被注册，请更换用户名'
        if user_info.filter(email__exact=email).filter(status=1).count() > 0:
            logger.debug('{email} 昵称已被其他用户注册'.format(email=email))
            return '邮箱已被其他用户注册，请更换邮箱'
        user_info.create(username=username, password=password, email=email)
        logger.info('新增用户：{user_info}'.format(user_info=user_info))
        return 'ok'
    except DataError:
        logger.error('信息输入有误：{user_info}'.format(user_info=user_info))
        return '字段长度超长，请重新编辑'


def add_project_data(type, **kwargs):
    """
    项目信息落地 新建时必须默认添加debugtalk.py
    :param type: true: 新增， false: 更新
    :param kwargs: dict
    :return: ok or tips
    """
    project_opt = ProjectInfo.objects
    project_name = kwargs.get('project_name')
    if type:
        if project_opt.get_pro_name(project_name) < 1:
            try:
                project_opt.insert_project(**kwargs)
                belong_project = project_opt.get(project_name=project_name)
                DebugTalk.objects.create(belong_project=belong_project, debugtalk='# debugtalk.py')
            except DataError:
                return '项目信息过长'
            except Exception:
                logging.error('项目添加异常：{kwargs}'.format(kwargs=kwargs))
                return '添加失败，请重试'
            logger.info('项目添加成功：{kwargs}'.format(kwargs=kwargs))
        else:
            return '该项目已存在，请重新编辑'
    else:
        if project_name != project_opt.get_pro_name('', type=False, id=kwargs.get(
                'index')) and project_opt.get_pro_name(project_name) > 0:
            return '该项目已存在， 请重新命名'
        try:
            project_opt.update_project(kwargs.pop('index'), **kwargs)  # testcaseinfo的belong_project也得更新，这个字段设计的有点坑了
        except DataError:
            return '项目信息过长'
        except Exception:
            logging.error('更新失败：{kwargs}'.format(kwargs=kwargs))
            return '更新失败，请重试'
        logger.info('项目更新成功：{kwargs}'.format(kwargs=kwargs))

    return 'ok'


'''模块数据落地'''


def add_module_data(type, **kwargs):
    """
    模块信息落地
    :param type: boolean: true: 新增， false: 更新
    :param kwargs: dict
    :return: ok or tips
    """
    module_opt = ModuleInfo.objects
    belong_project = kwargs.pop('belong_project')
    module_name = kwargs.get('module_name')
    if type:
        if module_opt.filter(belong_project__project_name__exact=belong_project) \
                .filter(module_name__exact=module_name).count() < 1:
            try:
                belong_project = ProjectInfo.objects.get_pro_name(belong_project, type=False)
            except ObjectDoesNotExist:
                logging.error('项目信息读取失败：{belong_project}'.format(belong_project=belong_project))
                return '项目信息读取失败，请重试'
            kwargs['belong_project'] = belong_project
            try:
                module_opt.insert_module(**kwargs)
            except DataError:
                return '模块信息过长'
            except Exception:
                logging.error('模块添加异常：{kwargs}'.format(kwargs=kwargs))
                return '添加失败，请重试'
            logger.info('模块添加成功：{kwargs}'.format(kwargs=kwargs))
        else:
            return '该模块已在项目中存在，请重新编辑'
    else:
        if module_name != module_opt.get_module_name('', type=False, id=kwargs.get('index')) \
                and module_opt.filter(belong_project__project_name__exact=belong_project) \
                .filter(module_name__exact=module_name).count() > 0:
            return '该模块已存在，请重新命名'
        try:
            module_opt.update_module(kwargs.pop('index'), **kwargs)
        except DataError:
            return '模块信息过长'
        except Exception:
            logging.error('更新失败：{kwargs}'.format(kwargs=kwargs))
            return '更新失败，请重试'
        logger.info('模块更新成功：{kwargs}'.format(kwargs=kwargs))
    return 'ok'


'''用例数据落地'''


def add_case_data(type, **kwargs):
    """
    用例信息落地
    :param type: boolean: true: 添加新用例， false: 更新用例
    :param kwargs: dict
    :return: ok or tips
    """
    case_info = kwargs.get('test').get('case_info')
    case_opt = TestCaseInfo.objects
    name = kwargs.get('test').get('name')
    module = case_info.get('module')
    project = case_info.get('project')
    belong_module = ModuleInfo.objects.get_module_name(module, type=False)
    config = case_info.get('config', '')
    if config != '':
        case_info.get('include')[0] = eval(config)

    try:
        if type:

            if case_opt.get_case_name(name, module, project) < 1:
                case_opt.insert_case(belong_module, **kwargs)
                logger.info('{name}用例添加成功: {kwargs}'.format(name=name, kwargs=kwargs))
            else:
                return '用例或配置已存在，请重新编辑'
        else:
            index = case_info.get('test_index')
            if name != case_opt.get_case_by_id(index, type=False) \
                    and case_opt.get_case_name(name, module, project) > 0:
                return '用例或配置已在该模块中存在，请重新命名'
            case_opt.update_case(belong_module, **kwargs)
            logger.info('{name}用例更新成功: {kwargs}'.format(name=name, kwargs=kwargs))

    except DataError:
        logger.error('用例信息：{kwargs}过长！！'.format(kwargs=kwargs))
        return '字段长度超长，请重新编辑'
    return 'ok'


'''配置数据落地'''


def add_config_data(type, **kwargs):
    """
    配置信息落地
    :param type: boolean: true: 添加新配置， fasle: 更新配置
    :param kwargs: dict
    :return: ok or tips
    """
    case_opt = TestCaseInfo.objects
    config_info = kwargs.get('config').get('config_info')
    name = kwargs.get('config').get('name')
    module = config_info.get('module')
    project = config_info.get('project')
    belong_module = ModuleInfo.objects.get_module_name(module, type=False)

    try:
        if type:
            if case_opt.get_case_name(name, module, project) < 1:
                case_opt.insert_config(belong_module, **kwargs)
                logger.info('{name}配置添加成功: {kwargs}'.format(name=name, kwargs=kwargs))
            else:
                return '用例或配置已存在，请重新编辑'
        else:
            index = config_info.get('test_index')
            if name != case_opt.get_case_by_id(index, type=False) \
                    and case_opt.get_case_name(name, module, project) > 0:
                return '用例或配置已在该模块中存在，请重新命名'
            case_opt.update_config(belong_module, **kwargs)
            logger.info('{name}配置更新成功: {kwargs}'.format(name=name, kwargs=kwargs))
    except DataError:
        logger.error('{name}配置信息过长：{kwargs}'.format(name=name, kwargs=kwargs))
        return '字段长度超长，请重新编辑'
    return 'ok'


def add_suite_data(**kwargs):
    belong_project = kwargs.pop('project')
    suite_name = kwargs.get('suite_name')
    kwargs['belong_project'] = ProjectInfo.objects.get(project_name=belong_project)

    try:
        if TestSuite.objects.filter(belong_project__project_name=belong_project, suite_name=suite_name).count() > 0:
            return 'Suite已存在, 请重新命名'
        TestSuite.objects.create(**kwargs)
        logging.info('suite添加成功: {kwargs}'.format(kwargs=kwargs))
    except Exception:
        return 'suite添加异常，请重试'
    return 'ok'


def edit_suite_data(**kwargs):
    id = kwargs.pop('id')
    project_name = kwargs.pop('project')
    suite_name = kwargs.get('suite_name')
    include = kwargs.pop('include')
    belong_project = ProjectInfo.objects.get(project_name=project_name)

    suite_obj = TestSuite.objects.get(id=id)
    try:
        if suite_name != suite_obj.suite_name and \
                TestSuite.objects.filter(belong_project=belong_project, suite_name=suite_name).count() > 0:
            return 'Suite已存在, 请重新命名'
        suite_obj.suite_name = suite_name
        suite_obj.belong_project = belong_project
        suite_obj.include = include
        suite_obj.save()
        logging.info('suite更新成功: {kwargs}'.format(kwargs=kwargs))
    except Exception:
        return 'suite添加异常，请重试'
    return 'ok'


'''环境信息落地'''


def env_data_logic(**kwargs):
    """
    环境信息逻辑判断及落地
    :param kwargs: dict
    :return: ok or tips
    """
    id = kwargs.get('id', None)
    if id:
        try:
            EnvInfo.objects.delete_env(id)
        except ObjectDoesNotExist:
            return '删除异常，请重试'
        return 'ok'
    index = kwargs.pop('index')
    env_name = kwargs.get('env_name')
    if env_name == '':
        return '环境名称不可为空'
    elif kwargs.get('base_url') == '':
        return '请求地址不可为空'
    elif kwargs.get('simple_desc') == '':
        return '请添加环境描述'

    if index == 'add':
        try:
            if EnvInfo.objects.filter(env_name=env_name).count() < 1:
                EnvInfo.objects.insert_env(**kwargs)
                logging.info('环境添加成功：{kwargs}'.format(kwargs=kwargs))
                return 'ok'
            else:
                return '环境名称重复'
        except DataError:
            return '环境信息过长'
        except Exception:
            logging.error('添加环境异常：{kwargs}'.format(kwargs=kwargs))
            return '环境信息添加异常，请重试'
    else:
        try:
            if EnvInfo.objects.get_env_name(index) != env_name and EnvInfo.objects.filter(
                    env_name=env_name).count() > 0:
                return '环境名称已存在'
            else:
                EnvInfo.objects.update_env(index, **kwargs)
                logging.info('环境信息更新成功：{kwargs}'.format(kwargs=kwargs))
                return 'ok'
        except DataError:
            return '环境信息过长'
        except ObjectDoesNotExist:
            logging.error('环境信息查询失败：{kwargs}'.format(kwargs=kwargs))
            return '更新失败，请重试'


def del_module_data(id):
    """
    根据模块索引删除模块数据，强制删除其下所有用例及配置
    :param id: str or int:模块索引
    :return: ok or tips
    """
    try:
        module_name = ModuleInfo.objects.get_module_name('', type=False, id=id)
        TestCaseInfo.objects.filter(belong_module__module_name=module_name).delete()
        ModuleInfo.objects.get(id=id).delete()
    except ObjectDoesNotExist:
        return '删除异常，请重试'
    logging.info('{module_name} 模块已删除'.format(module_name=module_name))
    return 'ok'


def del_project_data(id):
    """
    根据项目索引删除项目数据，强制删除其下所有用例、配置、模块、Suite
    :param id: str or int: 项目索引
    :return: ok or tips
    """
    try:
        project_name = ProjectInfo.objects.get_pro_name('', type=False, id=id)

        belong_modules = ModuleInfo.objects.filter(belong_project__project_name=project_name).values_list('module_name')
        for obj in belong_modules:
            TestCaseInfo.objects.filter(belong_module__module_name=obj).delete()

        TestSuite.objects.filter(belong_project__project_name=project_name).delete()

        ModuleInfo.objects.filter(belong_project__project_name=project_name).delete()

        DebugTalk.objects.filter(belong_project__project_name=project_name).delete()

        ProjectInfo.objects.get(id=id).delete()

    except ObjectDoesNotExist:
        return '删除异常，请重试'
    logging.info('{project_name} 项目已删除'.format(project_name=project_name))
    return 'ok'


def del_test_data(id):
    """
    根据用例或配置索引删除数据
    :param id: str or int: test or config index
    :return: ok or tips
    """
    try:
        TestCaseInfo.objects.get(id=id).delete()
    except ObjectDoesNotExist:
        return '删除异常，请重试'
    logging.info('用例/配置已删除')
    return 'ok'


def del_suite_data(id):
    """
    根据Suite索引删除数据
    :param id: str or int: test or config index
    :return: ok or tips
    """
    try:
        TestSuite.objects.get(id=id).delete()
    except ObjectDoesNotExist:
        return '删除异常，请重试'
    logging.info('Suite已删除')
    return 'ok'


def del_report_data(id):
    """
    根据报告索引删除报告
    :param id:
    :return: ok or tips
    """
    try:
        TestReports.objects.get(id=id).delete()
    except ObjectDoesNotExist:
        return '删除异常，请重试'
    return 'ok'


def copy_test_data(id, name):
    """
    复制用例信息，默认插入到当前项目、莫夸
    :param id: str or int: 复制源
    :param name: str：新用例名称
    :return: ok or tips
    """
    try:
        test = TestCaseInfo.objects.get(id=id)
        belong_module = test.belong_module
    except ObjectDoesNotExist:
        return '复制异常，请重试'
    if TestCaseInfo.objects.filter(name=name, belong_module=belong_module).count() > 0:
        return '用例/配置名称重复了哦'
    test.id = None
    test.name = name
    request = eval(test.request)
    if 'test' in request.keys():
        request.get('test')['name'] = name
    else:
        request.get('config')['name'] = name
    test.request = request
    test.save()
    logging.info('{name}用例/配置添加成功'.format(name=name))
    return 'ok'


def copy_suite_data(id, name):
    """
    复制suite信息，默认插入到当前项目、莫夸
    :param id: str or int: 复制源
    :param name: str：新用例名称
    :return: ok or tips
    """
    try:
        suite = TestSuite.objects.get(id=id)
        belong_project = suite.belong_project
    except ObjectDoesNotExist:
        return '复制异常，请重试'
    if TestSuite.objects.filter(suite_name=name, belong_project=belong_project).count() > 0:
        return 'Suite名称重复了哦'
    suite.id = None
    suite.suite_name = name
    suite.save()
    logging.info('{name}suite添加成功'.format(name=name))
    return 'ok'


def add_test_reports(summary_data, report_name=None):
    """
    定时任务或者异步执行报告信息落地
    :param summary_data: dict: HttpRunner v4 summary data
    :param report_name: str: 报告名称，为空默认时间戳命名
    :return: str: report file path
    """
    import json
    import logging
    import datetime
    import time
    from jinja2 import Environment, FileSystemLoader

    logger = logging.getLogger('HttpRunnerManager')

    # 添加调用计数器
    if not hasattr(add_test_reports, 'call_count'):
        add_test_reports.call_count = 0
    add_test_reports.call_count += 1

    # 添加调用栈追踪
    import traceback
    call_stack = traceback.extract_stack()
    caller_info = call_stack[-2] if len(call_stack) > 1 else None
    caller_file = caller_info.filename if caller_info else 'unknown'
    caller_line = caller_info.lineno if caller_info else 0

    # 只记录关键信息，避免日志洪水
    logger.info(f"[{add_test_reports.call_count}] add_test_reports from {os.path.basename(caller_file)}:{caller_line}")
    logger.info(f"[{add_test_reports.call_count}] keys: {list(summary_data.keys())}, success: {summary_data.get('success', 'N/A')}")

    # Extract time information - handle both HttpRunner and pytest-json-report formats
    if "time" in summary_data and "start_at" in summary_data["time"]:
        # HttpRunner native format
        time_stamp = int(summary_data["time"]["start_at"])
    elif "created" in summary_data:
        # pytest-json-report format
        time_stamp = int(summary_data["created"])
    else:
        # Fallback to current time
        time_stamp = int(time.time())

    start_datetime = datetime.datetime.fromtimestamp(time_stamp).strftime('%Y-%m-%d %H:%M:%S')

    # Use provided report_name or generate a meaningful default name
    if not report_name:
        # Generate report name based on test details
        test_names = []
        for detail in summary_data.get('details', []):
            test_names.append(detail.get('name', 'Test'))
        if len(test_names) == 1:
            report_name = test_names[0]
        elif len(test_names) > 1:
            report_name = f"Batch_Test_{len(test_names)}_cases"
        else:
            report_name = start_datetime

    # Generate HTML report using template with unique filename
    import time
    import re
    unique_timestamp = int(time.time())

    # 确保报告名称不包含Windows文件名不支持的字符
    safe_report_name = re.sub(r'[<>:"/\\|?*]', '_', report_name.replace(' ', '_'))
    report_path = os.path.join(os.getcwd(), "reports{}{}_{}.html".format(separator, safe_report_name, unique_timestamp))

    # Extract detailed test information from pytest-json-report format
    # First, collect all test cases
    test_cases = []
    if 'tests' in summary_data:
        # Convert pytest tests to the format expected by the template
        for test in summary_data['tests']:
            # Extract test name from nodeid
            nodeid = test.get('nodeid', '')
            outcome = test.get('outcome', 'unknown')
            call_info = test.get('call', {})
            duration = call_info.get('duration', 0)

            # Extract test name and case info
            if 'TestCase' in nodeid:
                # Format: suite/.../TestCase登陆商品查询::test_start
                parts = nodeid.split('::')
                if len(parts) >= 2:
                    testcase_part = parts[0]
                    test_name = testcase_part.split('/')[-1]  # Get filename
                    if test_name.endswith('_test.py'):
                        test_name = test_name[:-8]  # Remove '_test.py'
                    # Extract case name from TestCase
                    case_name = parts[0].split('TestCase')[-1].split('::')[0] if 'TestCase' in parts[0] else test_name
            else:
                test_name = nodeid.split('::')[-1] if '::' in nodeid else nodeid
                case_name = test_name

            # Determine test status
            if outcome == 'passed':
                status = 'success'
            elif outcome == 'failed':
                status = 'failure'
            elif outcome == 'error':
                status = 'error'
            elif outcome == 'skipped':
                status = 'skipped'
            else:
                status = 'unknown'

            # Initialize step records
            step_records = []

            # Extract detailed information from stdout
            stdout = call_info.get('stdout', '')

            if stdout:
                # Parse stdout for step information and request/response data
                lines = stdout.split('\n')
                current_step = None

                for i, line in enumerate(lines):
                    clean_line = line.replace('\x1b[0m', '').replace('\x1b[1m', '').replace('\x1b[32m', '').replace('\x1b[31m', '')

                    # Detect step begin
                    if 'run step begin:' in clean_line:
                        # Save previous step if exists
                        if current_step:
                            step_records.append(current_step)

                        # Extract step name
                        step_name = clean_line.split('run step begin:')[1].strip().split(' >>>>>>')[0]
                        current_step = {
                            'name': step_name,
                            'status': status,
                            'request': {
                                'url': 'N/A',
                                'method': 'N/A',
                                'headers': {},
                                'json': {},
                                'body': {}
                            },
                            'response': {
                                'status_code': 'N/A',
                                'headers': {},
                                'body': '',
                                'response_time_ms': 0
                            }
                        }

                    # Parse request details
                    elif clean_line.strip().startswith('url:') and current_step:
                        url_value = clean_line.split('url:')[1].strip()
                        current_step['request']['url'] = url_value

                    elif clean_line.strip().startswith('method:') and current_step:
                        method_value = clean_line.split('method:')[1].strip()
                        current_step['request']['method'] = method_value

                    elif clean_line.strip().startswith('headers:') and current_step:
                        # Parse headers (next line contains the dict)
                        if i + 1 < len(lines):
                            headers_line = lines[i + 1].strip()
                            if headers_line.startswith('{'):
                                try:
                                    import json as json_module
                                    current_step['request']['headers'] = json_module.loads(headers_line)
                                except:
                                    pass

                    elif clean_line.strip().startswith('json:') and current_step:
                        # Parse JSON body (next lines contain the json)
                        json_lines = []
                        for j in range(i + 1, min(i + 20, len(lines))):
                            if lines[j].strip() and not lines[j].startswith('2025-'):
                                json_lines.append(lines[j].strip())
                            if '}' in lines[j]:
                                break
                        if json_lines:
                            try:
                                import json as json_module
                                json_str = '\n'.join(json_lines)
                                current_step['request']['json'] = json_module.loads(json_str)
                                current_step['request']['body'] = json_module.loads(json_str)
                            except:
                                current_step['request']['json'] = '\n'.join(json_lines)
                                current_step['request']['body'] = '\n'.join(json_lines)

                    # Parse response details
                    elif 'status_code:' in clean_line and current_step:
                        # Extract from: status_code: 200, response_time(ms): 153.31 ms
                        parts = clean_line.split(',')
                        for part in parts:
                            if 'status_code:' in part:
                                status_code = part.split('status_code:')[1].strip()
                                current_step['response']['status_code'] = int(status_code) if status_code.isdigit() else status_code
                            elif 'response_time(ms):' in part:
                                time_str = part.split('response_time(ms):')[1].strip().replace(' ms', '')
                                try:
                                    current_step['response']['response_time_ms'] = float(time_str)
                                except:
                                    pass

                    elif clean_line.strip().startswith('headers:') and 'response details' in lines[max(0, i-2):i]:
                        # Parse response headers
                        if i + 1 < len(lines):
                            headers_line = lines[i + 1].strip()
                            if headers_line.startswith('{'):
                                try:
                                    import json as json_module
                                    current_step['response']['headers'] = json_module.loads(headers_line)
                                except:
                                    pass

                    elif clean_line.strip().startswith('body:') and 'response details' in lines[max(0, i-2):i]:
                        # Parse response body
                        body_lines = []
                        for j in range(i + 1, len(lines)):
                            if lines[j].strip() and not lines[j].startswith('2025-'):
                                body_lines.append(lines[j])
                            else:
                                break
                        if body_lines:
                            try:
                                import json as json_module
                                body_str = '\n'.join(body_lines)
                                current_step['response']['body'] = json_module.loads(body_str)
                            except:
                                current_step['response']['body'] = '\n'.join(body_lines)

                # Don't forget the last step
                if current_step:
                    # Store full log content for this step
                    current_step['full_log_content'] = '\n'.join(lines)
                    step_records.append(current_step)

            # If no steps were extracted but we have test info, create a default record
            if not step_records:
                step_records = [{
                    'name': case_name,
                    'status': status,
                    'request': {
                        'url': 'N/A',
                        'method': 'N/A',
                        'headers': {},
                        'json': {},
                        'body': {}
                    },
                    'response': {
                        'status_code': 'N/A' if status == 'success' else '0',
                        'headers': {},
                        'body': '',
                        'response_time_ms': duration * 1000 if duration else 0
                    },
                    'full_log_content': stdout
                }]

            # Extract suite name and base_url
            suite_name = 'Test Suite'
            base_url = 'N/A'

            try:
                # Extract suite name from nodeid
                if '::' in nodeid:
                    test_path = nodeid.split('::')[0]
                    path_parts = test_path.split('/')

                    # Try to extract timestamp and project/module info
                    if len(path_parts) >= 4 and path_parts[0] == 'suite':
                        # Format: suite/timestamp/project/module/test.py
                        timestamp = path_parts[1]
                        project = path_parts[2] if len(path_parts) > 2 else 'Default'
                        module = path_parts[3] if len(path_parts) > 3 else 'Default'

                        # 从文件名中提取原始套件名称
                        filename = path_parts[-1]  # e.g., '登陆场景_case_3_登陆13_test.py'
                        if '_case_' in filename:
                            # 提取套件名称部分（去掉_case_及后面的内容）
                            original_suite = filename.split('_case_')[0]
                            suite_name = f"{project}_{module}_{original_suite}"
                        else:
                            suite_name = f"{project}_{module}_{test_name}"

                        # Try to find a YAML file to get base_url
                        yaml_pattern = os.path.join(os.getcwd(), 'suite', timestamp, '**', '*.yml')
                        import glob
                        yaml_files = glob.glob(yaml_pattern, recursive=True)
                        if yaml_files:
                            import yaml
                            with open(yaml_files[0], 'r', encoding='utf-8') as f:
                                yaml_data = yaml.safe_load(f)
                                base_url = yaml_data.get('config', {}).get('base_url', 'N/A')
                    else:
                        # Fallback: use filename as suite name
                        suite_name = test_name
            except Exception as e:
                logger.error(f"Error extracting suite info: {str(e)}")
                suite_name = test_name

            # Store test case info
            test_cases.append({
                'suite_name': suite_name,
                'base_url': base_url,
                'test_name': test_name,
                'case_name': case_name,
                'status': status,
                'outcome': outcome,
                'duration': duration,
                'step_records': step_records,
                'stdout': stdout
            })

    # Group test cases by suite
    suite_groups = {}
    for tc in test_cases:
        suite_key = tc['suite_name']
        if suite_key not in suite_groups:
            suite_groups[suite_key] = {
                'name': tc['suite_name'],
                'base_url': tc['base_url'],
                'success': True,
                'time': {
                    'start_at': start_datetime,
                    'duration': 0
                },
                'stat': {
                    'successes': 0,
                    'failures': 0,
                    'errors': 0,
                    'skipped': 0
                },
                'records': []
            }

        # Update suite statistics
        suite = suite_groups[suite_key]
        suite['time']['duration'] += tc['duration']

        if tc['outcome'] == 'passed':
            suite['stat']['successes'] += 1
        elif tc['outcome'] == 'failed':
            suite['stat']['failures'] += 1
            suite['success'] = False
        elif tc['outcome'] == 'error':
            suite['stat']['errors'] += 1
            suite['success'] = False
        elif tc['outcome'] == 'skipped':
            suite['stat']['skipped'] += 1

        # Add each step as a record
        for step in tc['step_records']:
            # Create comprehensive log data
            full_log_data = {
                'step_name': step['name'],
                'status': step['status'],
                'request': step['request'],
                'response': step['response'],
                'timestamp': start_datetime,
                'full_log': step.get('full_log_content', '')
            }

            record = {
                'name': step['name'],
                'status': step['status'],
                'start_timestamp': start_datetime,
                'meta_data': {
                    'request': step['request'],
                    'response': step['response']
                },
                'full_log': full_log_data  # Complete log data
            }
            suite['records'].append(record)

    # Convert suite groups to details list
    details = list(suite_groups.values())

    # Handle HttpRunner native format (details from summary.json)
    if 'details' in summary_data and not details:
        # Process HttpRunner summary.json format
        for detail in summary_data['details']:
            test_name = detail.get('name', 'Unknown Test')
            success = detail.get('success', False)
            status = 'success' if success else 'failure'

            # Read the run log file to extract step information
            log_file_path = detail.get('log', '')
            step_records = []

            # Normalize path (handle Windows backslashes)
            if log_file_path:
                original_path = log_file_path
                log_file_path = os.path.normpath(log_file_path)
                # Also try with forward slashes if normpath doesn't work
                if not os.path.exists(log_file_path):
                    log_file_path = log_file_path.replace('\\', '/')
                
            if os.path.exists(log_file_path):
                try:
                    with open(log_file_path, 'r', encoding='utf-8') as f:
                        log_content = f.read()

                    # Parse log for step information
                    lines = log_content.split('\n')
                    current_step = None

                    for line in lines:
                        # Clean ANSI escape codes
                        clean_line = line.replace('\x1b[0m', '').replace('\x1b[1m', '').replace('\x1b[31m', '').replace('\x1b[32m', '')

                        if 'run step begin:' in clean_line:
                            # Start of a new step
                            if current_step:
                                # Save previous step
                                step_records.append(current_step)

                            step_name = clean_line.split('run step begin:')[1].strip().split(' >>>>>>')[0]
                            current_step = {
                                'name': step_name,
                                'status': 'success' if success else 'failure',
                                'request': {
                                    'url': 'N/A',
                                    'method': 'N/A',
                                    'headers': {},
                                    'json': {}
                                },
                                'response': {
                                    'status_code': 'N/A',
                                    'response_time_ms': 0
                                }
                            }

                        elif line.strip().startswith('url:') and current_step:
                            # Extract URL from debug log
                            try:
                                url_part = line.split('url:')[1].strip()
                                # Remove any trailing error info
                                if 'Caused by' in url_part:
                                    url_part = url_part.split('Caused by')[0].strip()
                                # Clean up URL
                                url_part = url_part.rstrip('(').strip()
                                current_step['request']['url'] = url_part
                            except:
                                pass

                        elif line.strip().startswith('method:') and current_step:
                            # Extract HTTP method from debug log
                            try:
                                method_part = line.split('method:')[1].strip()
                                current_step['request']['method'] = method_part
                            except:
                                pass

                        elif '| DEBUG |' in line and 'json:' in line and current_step:
                            # Extract JSON data from debug log
                            try:
                                json_part = line.split('json:')[1].strip()
                                if json_part.startswith('{'):
                                    # Try to parse and re-dump for proper formatting
                                    try:
                                        import json as json_module
                                        parsed_json = json_module.loads(json_part)
                                        current_step['request']['json'] = parsed_json
                                    except:
                                        current_step['request']['json'] = json_part
                            except:
                                pass

                        elif 'status_code' in line and ':' in line and current_step:
                            # Extract response status (handle both formats)
                            try:
                                if 'status_code :' in line:
                                    status_part = line.split('status_code :')[1].strip()
                                elif 'status_code:' in line:
                                    status_part = line.split('status_code:')[1].strip()
                                else:
                                    continue
                                current_step['response']['status_code'] = status_part
                            except:
                                pass

                        elif 'response_time(ms):' in line and current_step:
                            # Extract response time from client log
                            try:
                                time_part = line.split('response_time(ms):')[1].strip()
                                # Remove "ms" suffix if present
                                if time_part.endswith(' ms'):
                                    time_part = time_part[:-3].strip()
                                current_step['response']['response_time_ms'] = float(time_part)
                            except:
                                pass

                    # Don't forget the last step
                    if current_step:
                        step_records.append(current_step)

                except Exception as e:
                    logger.error(f"Error parsing log file {log_file_path}: {e}")

                
            # Create test suite summary
            test_suite_summary = {
                'name': test_name,
                'base_url': summary_data.get('platform', {}).get('base_url', 'N/A'),
                'success': success,
                'time': {
                    'start_at': detail.get('time', {}).get('start_at', 0),
                    'duration': detail.get('time', {}).get('duration', 0)
                },
                'stat': {
                    'successes': 1 if success else 0,
                    'failures': 0 if success else 1,
                    'errors': 0,
                    'skipped': 0
                },
                'records': []
            }

            # Add each step as a separate record
            for step in step_records:
                # 创建完整的日志数据
                full_log_data = {
                    'step_name': step['name'],
                    'status': step['status'],
                    'request': step['request'],
                    'response': step['response'],
                    'timestamp': start_datetime,
                    'full_log_content': step.get('full_log_content', '')
                }

                record = {
                    'name': step['name'],
                    'status': step['status'],
                    'start_timestamp': start_datetime,
                    'meta_data': {
                        'request': step['request'],
                        'response': step['response']
                    },
                    'full_log': full_log_data  # 添加完整日志数据
                }
                test_suite_summary['records'].append(record)

            # If no steps were extracted, create a default record from the details
            if not step_records:
                for record_data in detail.get('records', []):
                    record = {
                        'name': record_data.get('name', test_name),
                        'status': 'success' if record_data.get('success', False) else 'failure',
                        'start_timestamp': start_datetime,
                        'meta_data': {
                            'request': {
                                'url': record_data.get('data', {}).get('req_resps', [{}])[0].get('request', {}).get('url', 'N/A'),
                                'method': record_data.get('data', {}).get('req_resps', [{}])[0].get('request', {}).get('method', 'N/A')
                            },
                            'response': {
                                'status_code': record_data.get('data', {}).get('req_resps', [{}])[0].get('response', {}).get('status_code', 'N/A'),
                                'response_time_ms': record_data.get('data', {}).get('stat', {}).get('response_time_ms', 0)
                            }
                        }
                    }
                    test_suite_summary['records'].append(record)

            details.append(test_suite_summary)

    # Prepare template data
    stat_data = summary_data.get('stat', {})
    time_data = summary_data.get('time', {})

    # Calculate actual test statistics from details
    total_tests = 0
    total_successes = 0
    total_failures = 0
    total_errors = 0
    total_skipped = 0

    for detail in details:
        total_tests += len(detail.get('records', []))
        for record in detail.get('records', []):
            status = record.get('status', 'unknown')
            if status == 'success':
                total_successes += 1
            elif status == 'failure':
                total_failures += 1
            elif status == 'error':
                total_errors += 1
            elif status == 'skipped':
                total_skipped += 1

    template_data = {
        'summary': summary_data,
        'html_report_name': report_name,
        'time': {
            'start_datetime': start_datetime,
            'duration': time_data.get('duration', 0)
        },
        'platform': summary_data.get('platform', {}),
        'stat': {
            'successes': total_successes,
            'failures': total_failures,
            'errors': total_errors,
            'skipped': total_skipped,
            'testsRun': total_tests  # Actual number of test steps
        },
        'details': details  # Add the detailed test information
    }

    logger.info(f"Template data stat: {template_data['stat']}")
    logger.info(f"Template data summary success: {summary_data.get('success', False)}")

    # Render HTML report using extent_report_template.html
    template_dir = os.path.join(os.getcwd(), "templates")
    env = Environment(loader=FileSystemLoader(template_dir))
    template = env.get_template("extent_report_template.html")
    html_content = template.render(**template_data)

    # Write HTML report to file
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    # Create test report record
    tests_run = summary_data.get('stat', {}).get('testsRun', 0)

    # 对于 pytest-json-report 格式，使用实际提取的步骤数量
    if 'tests' in summary_data:
        # 计算所有details中的records总数
        actual_tests_run = 0
        for detail in details:
            actual_tests_run += len(detail.get('records', []))

        # 如果有提取到的步骤，使用步骤数量
        if actual_tests_run > 0:
            tests_run = actual_tests_run
            logger.info(f"Using actual step count: {tests_run}")
        else:
            # 备用：使用pytest tests数组长度
            tests_run = len(summary_data.get('tests', []))
            logger.info(f"Updated tests_run from pytest tests array: {tests_run}")
    elif 'summary' in summary_data:
        # HttpRunner原生格式的summary
        tests_run = summary_data['summary'].get('total', 0)
        logger.info(f"Updated tests_run from summary total: {tests_run}")

    # 最终检查：如果确实没有测试，记录警告但不跳过（可能是配置问题）
    if tests_run == 0:
        logger.warning(f"No tests were executed (testsRun=0), but still creating report for debugging")
        # 不 return，继续创建报告，但设置默认值

    # 准备要存储在数据库中的JSON数据
    reports_json = json.dumps(template_data, ensure_ascii=False, indent=2)

    test_reports = {
        'report_name': report_name,
        'status': summary_data.get('success', False),
        'successes': summary_data.get('stat', {}).get('successes', 0),
        'testsRun': tests_run,
        'start_at': start_datetime,
        'reports': reports_json
    }

    # 确保 testsRun 和 successes 正确设置
    if 'tests' in summary_data:
        # 对于 pytest-json-report 格式，使用实际提取的步骤数量
        actual_step_count = 0
        actual_successes = 0
        for detail in details:
            actual_step_count += len(detail.get('records', []))
            actual_successes += sum(1 for r in detail.get('records', []) if r.get('status') == 'success')

        if actual_step_count > 0:
            test_reports['testsRun'] = actual_step_count
            test_reports['successes'] = actual_successes
        else:
            # 备用：使用pytest tests数组
            test_reports['testsRun'] = len(summary_data['tests'])
            test_reports['successes'] = sum(1 for t in summary_data['tests'] if t.get('outcome') == 'passed')

        # 注意：TestReports 模型中没有 failures 和 errors 字段，所以不设置
        failures = sum(1 for t in summary_data['tests'] if t.get('outcome') == 'failed')
        errors = sum(1 for t in summary_data['tests'] if t.get('outcome') == 'error')
    elif 'summary' in summary_data:
        # 从 summary 获取测试结果
        summary_info = summary_data['summary']
        test_reports['testsRun'] = summary_info.get('total', test_reports['testsRun'])
        test_reports['successes'] = summary_info.get('passed', test_reports['successes'])
        failures = summary_info.get('failed', 0)
        errors = summary_info.get('errors', 0)

    logger.info(f"Final test_reports data: testsRun={test_reports['testsRun']}, successes={test_reports['successes']}")

    logger.info(f"Creating TestReports record with status: {test_reports['status']}")

    # Check if a report with the same name already exists in the last 5 seconds
    # This prevents duplicate reports from being created due to multiple JSON files
    five_seconds_ago = datetime.datetime.now() - datetime.timedelta(seconds=5)
    existing_reports = TestReports.objects.filter(
        report_name=report_name,
        start_at__gte=five_seconds_ago.strftime('%Y-%m-%d %H:%M:%S')
    )

    if existing_reports.exists():
        logger.info(f"Report with name '{report_name}' already exists in the last 5 seconds, skipping creation")
        logger.info(f"Existing reports count: {existing_reports.count()}")
        return report_path

    try:
        # 创建数据库记录
        report_instance = TestReports.objects.create(**test_reports)
        logger.info(f"Successfully created TestReports record with ID: {report_instance.id}")
        logger.info(f"Report details - Name: {report_instance.report_name}, Tests: {report_instance.testsRun}, Successes: {report_instance.successes}")
    except Exception as e:
        logger.error(f"Failed to create TestReports record: {str(e)}", exc_info=True)
        # 即使数据库创建失败，也返回HTML报告路径
        pass

    return report_path
