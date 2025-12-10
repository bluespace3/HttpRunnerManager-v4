import os
import json

from django.core.exceptions import ObjectDoesNotExist

from ApiManager.models import TestCaseInfo, ModuleInfo, ProjectInfo, DebugTalk, TestSuite
from ApiManager.utils.testcase import dump_python_file, dump_yaml_file


def run_by_single(index, base_url, path):
    """
    加载单个case用例信息
    :param index: int or str：用例索引
    :param base_url: str：环境地址
    :return: dict
    """
    import logging
    logging.info(f"=== DEBUG: run_by_single START ===")
    logging.info(f"run_by_single called with index: {index}, base_url: {base_url}, path: {path}")

    try:
        obj = TestCaseInfo.objects.get(id=index)
        logging.info(f"Found test case: {obj.name} (ID: {index})")
        logging.info(f"Test case belong_project: {obj.belong_project}, belong_module: {obj.belong_module.module_name}")
        logging.info(f"Test case include: {obj.include}")
        logging.info(f"Test case request: {obj.request}")
    except ObjectDoesNotExist:
        logging.error(f"Test case with ID {index} not found")
        logging.info(f"=== DEBUG: run_by_single END (NOT FOUND) ===")
        return {}
    except Exception as e:
        logging.error(f"Error getting test case {index}: {str(e)}")
        logging.info(f"=== DEBUG: run_by_single END (ERROR) ===")
        return {}

    try:
        include = eval(obj.include)
        request = eval(obj.request)
        name = obj.name
        project = obj.belong_project
        module = obj.belong_module.module_name

        logging.info(f"Parsed include: {include}")
        logging.info(f"Parsed request: {request}")

        # Create HttpRunner v4 compatible test suite structure
        test_suite = {
            'config': {
                'name': name,
                'base_url': base_url
            },
            'teststeps': []
        }

        testcase_dir_path = os.path.join(path, project)
        logging.info(f"Project directory path: {testcase_dir_path}")

        if not os.path.exists(testcase_dir_path):
            os.makedirs(testcase_dir_path)
            logging.info(f"Created project directory: {testcase_dir_path}")

            try:
                debugtalk = DebugTalk.objects.get(belong_project__project_name=project).debugtalk
            except ObjectDoesNotExist:
                debugtalk = ''
                logging.info(f"DebugTalk not found for project: {project}")

            dump_python_file(os.path.join(testcase_dir_path, 'debugtalk.py'), debugtalk)
            logging.info(f"Created debugtalk.py in: {testcase_dir_path}")

        testcase_dir_path = os.path.join(testcase_dir_path, module)
        logging.info(f"Module directory path: {testcase_dir_path}")

        if not os.path.exists(testcase_dir_path):
            os.makedirs(testcase_dir_path, exist_ok=True)
            logging.info(f"Created module directory: {testcase_dir_path}")

        # Process included test cases (setup steps)
        logging.info(f"Processing {len(include)} include items")
        for i, test_info in enumerate(include):
            logging.info(f"Processing include item {i}: {test_info}")
            try:
                if isinstance(test_info, dict):
                    # This is a config reference, update the main config
                    config_id = test_info.pop('config')[0]
                    config_request = eval(TestCaseInfo.objects.get(id=config_id).request)
                    if 'config' in config_request:
                        test_suite['config'].update(config_request['config'])
                        # Ensure base_url is set
                        test_suite['config'].setdefault('base_url', base_url)
                    logging.info(f"Processed config include: {config_id}")
                else:
                    # This is a setup/precondition test step
                    id = test_info[0]
                    pre_request = eval(TestCaseInfo.objects.get(id=id).request)
                    if 'test' in pre_request:
                        test_step = pre_request['test']
                        logging.info(f"Processing setup test step: {test_step.get('name', 'unnamed')}")
                        # Fix variables format: convert list to dict if needed
                        if 'variables' in test_step and isinstance(test_step['variables'], list):
                            variables_dict = {}
                            for var_item in test_step['variables']:
                                if isinstance(var_item, dict):
                                    variables_dict.update(var_item)
                            test_step['variables'] = variables_dict
                            logging.info(f"Fixed variables format: {test_step['variables']}")
                        # Fix extract format: convert list to dict if needed
                        if 'extract' in test_step and isinstance(test_step['extract'], list):
                            extract_dict = {}
                            for extract_item in test_step['extract']:
                                if isinstance(extract_item, dict):
                                    extract_dict.update(extract_item)
                            test_step['extract'] = extract_dict
                            logging.info(f"Fixed extract format: {test_step['extract']}")
                        # Fix validate format: ensure proper format
                        if 'validate' in test_step:
                            fixed_validators = []
                            for validator in test_step['validate']:
                                if isinstance(validator, dict):
                                    # Convert old format to new format
                                    if 'check' in validator and 'comparator' in validator and 'expected' in validator:
                                        # Map comparator to function name for HttpRunner v4
                                        # HttpRunner automatically adds 'assert_' prefix, so use base names
                                        comparator_map = {
                                            'equals': 'equal',
                                            'equal': 'equal',
                                            'not_equals': 'not_equal',
                                            'not_equal': 'not_equal',
                                            'assert_equal': 'equal',
                                            'assert_equals': 'equal',
                                            'assert_not_equal': 'not_equal',
                                            'assert_not_equals': 'not_equal'
                                        }
                                        func_name = comparator_map.get(validator['comparator'], validator['comparator'])

                                        # Handle expected value to prevent syntax errors in generated Python code
                                        expected_value = validator['expected']
                                        # If expected_value is a string that looks like quoted empty string, convert to actual empty string
                                        if isinstance(expected_value, str):
                                            if expected_value == '""' or expected_value == "''":
                                                expected_value = ""
                                            # Escape special characters that could cause issues in Python string literals
                                            elif '"' in expected_value and "'" in expected_value:
                                                # Use triple quotes and escape internal triple quotes
                                                expected_value = expected_value.replace('"""', '\\"\\"\\"')
                                            elif '"' in expected_value:
                                                # Use single quotes for strings containing double quotes
                                                pass  # Keep as is, YAML will handle it properly
                                            elif "'" in expected_value:
                                                # Use double quotes for strings containing single quotes
                                                pass  # Keep as is, YAML will handle it properly

                                        # For HttpRunner v4 YAML format, create a list with check and expected values
                                        fixed_validators.append({
                                            func_name: [validator['check'], expected_value]
                                        })
                                    else:
                                        fixed_validators.append(validator)
                                else:
                                    fixed_validators.append(validator)
                            test_step['validate'] = fixed_validators
                            logging.info(f"Fixed validate format: {fixed_validators}")

                        test_suite['teststeps'].append(test_step)
                        logging.info(f"Added setup test step to teststeps")
            except ObjectDoesNotExist:
                logging.warning(f"Include test case not found: {test_info}")
                continue
            except Exception as e:
                logging.error(f"Error processing include item {i}: {str(e)}")
                continue

        # Add the main test step
        if request.get('test', {}).get('request', {}).get('url', '') != '':
            main_test_step = request['test']
            logging.info(f"Processing main test step: {main_test_step.get('name', 'unnamed')}")
            # Fix variables format for main test step
            if 'variables' in main_test_step and isinstance(main_test_step['variables'], list):
                variables_dict = {}
                for var_item in main_test_step['variables']:
                    if isinstance(var_item, dict):
                        variables_dict.update(var_item)
                main_test_step['variables'] = variables_dict
                logging.info(f"Fixed main test variables format: {main_test_step['variables']}")
            # Fix extract format for main test step
            if 'extract' in main_test_step and isinstance(main_test_step['extract'], list):
                extract_dict = {}
                for extract_item in main_test_step['extract']:
                    if isinstance(extract_item, dict):
                        extract_dict.update(extract_item)
                main_test_step['extract'] = extract_dict
                logging.info(f"Fixed main test extract format: {main_test_step['extract']}")
            # Fix validate format for main test step
            if 'validate' in main_test_step:
                fixed_validators = []
                for validator in main_test_step['validate']:
                    if isinstance(validator, dict):
                        if 'check' in validator and 'comparator' in validator and 'expected' in validator:
                            comparator_map = {
                                'equals': 'equal',
                                'equal': 'equal',
                                'not_equals': 'not_equal',
                                'not_equal': 'not_equal',
                                'assert_equal': 'equal',
                                'assert_equals': 'equal',
                                'assert_not_equal': 'not_equal',
                                'assert_not_equals': 'not_equal'
                            }
                            func_name = comparator_map.get(validator['comparator'], validator['comparator'])

                            # Handle expected value to prevent syntax errors in generated Python code
                            expected_value = validator['expected']
                            # If expected_value is a string that looks like quoted empty string, convert to actual empty string
                            if isinstance(expected_value, str):
                                if expected_value == '""' or expected_value == "''":
                                    expected_value = ""
                                # Escape special characters that could cause issues in Python string literals
                                elif '"' in expected_value and "'" in expected_value:
                                    # Use triple quotes and escape internal triple quotes
                                    expected_value = expected_value.replace('"""', '\\"\\"\\"')
                                elif '"' in expected_value:
                                    # Use single quotes for strings containing double quotes
                                    pass  # Keep as is, YAML will handle it properly
                                elif "'" in expected_value:
                                    # Use double quotes for strings containing single quotes
                                    pass  # Keep as is, YAML will handle it properly

                            fixed_validators.append({
                                func_name: [validator['check'], expected_value]
                            })
                        else:
                            fixed_validators.append(validator)
                    else:
                        fixed_validators.append(validator)
                main_test_step['validate'] = fixed_validators
                logging.info(f"Fixed main test validate format: {fixed_validators}")

            test_suite['teststeps'].append(main_test_step)
            logging.info(f"Added main test step to teststeps")

        yaml_path = os.path.join(testcase_dir_path, name + '.yml')
        logging.info(f"YAML file path: {yaml_path}")

        # Log the test_suite content before writing
        import json
        logging.info(f"Test suite content: {json.dumps(test_suite, indent=2, ensure_ascii=False)}")

        dump_yaml_file(yaml_path, test_suite)
        logging.info(f"YAML file generated: {yaml_path}")

        # Verify that the YAML file was actually created
        if os.path.exists(yaml_path):
            file_size = os.path.getsize(yaml_path)
            logging.info(f"YAML file size: {file_size} bytes")
            if file_size == 0:
                logging.warning(f"YAML file is empty: {yaml_path}")
            else:
                # Read and log first few lines of generated YAML
                try:
                    with open(yaml_path, 'r', encoding='utf-8') as f:
                        lines = f.readlines()
                        logging.info(f"Generated YAML content (first 5 lines): {lines[:5]}")
                except Exception as e:
                    logging.error(f"Error reading generated YAML: {str(e)}")
        else:
            logging.error(f"YAML file was not created: {yaml_path}")

        logging.info(f"=== DEBUG: run_by_single END (SUCCESS) ===")
        return test_suite

    except Exception as e:
        logging.error(f"Error in run_by_single processing: {str(e)}", exc_info=True)
        logging.info(f"=== DEBUG: run_by_single END (PROCESSING ERROR) ===")
        return {}


def run_by_suite(index, base_url, path):
    import logging
    import json
    from ApiManager.utils.testcase import dump_yaml_file

    logging.info(f"=== DEBUG: run_by_suite START ===")
    logging.info(f"run_by_suite called with index: {index}, base_url: {base_url}, path: {path}")

    try:
        obj = TestSuite.objects.get(id=index)
        logging.info(f"Found test suite: {obj.suite_name} (ID: {index})")
        logging.info(f"Test suite include: {obj.include}")
        include = eval(obj.include)
        logging.info(f"Parsed include: {include}")
        logging.info(f"Processing {len(include)} test cases in suite")

        # 记录已添加的测试步骤，避免重复添加
        added_steps = set()

        # 首先收集套件中所有用例的ID
        suite_case_ids = []
        for val in include:
            if isinstance(val, list):
                test_case_id = int(val[0]) if isinstance(val[0], str) else val[0]
            else:
                test_case_id = int(val) if isinstance(val, str) else val
            suite_case_ids.append(test_case_id)

        # 为每个测试用例生成独立的 YAML 文件
        for i, val in enumerate(include):
            logging.info(f"Processing suite item {i}: {val}")
            # Handle both string IDs and list format
            if isinstance(val, list):
                # Format: [['1'], ['2'], ['3']] - take first element
                test_case_id = int(val[0]) if isinstance(val[0], str) else val[0]
            else:
                # Format: ['1', '2', '3'] - use directly
                test_case_id = int(val) if isinstance(val, str) else val

            # 获取测试用例信息
            try:
                test_case = TestCaseInfo.objects.get(id=test_case_id)
                project = test_case.belong_project
                module = test_case.belong_module.module_name

                logging.info(f"Processing test case: {test_case.name} (ID: {test_case_id})")

                # 创建独立的测试套件，包含该用例的所有步骤
                single_test_suite = {
                    'config': {
                        'name': f"{obj.suite_name}_{test_case.name}",
                        'base_url': base_url,
                        'variables': {}  # 添加全局变量定义
                    },
                    'teststeps': []
                }

                # 收集所有extract的变量，用于在config中定义
                global_variables = {}
                case_include = eval(test_case.include) if test_case.include else []
                for include_item in case_include:
                    if isinstance(include_item, list) and len(include_item) > 0:
                        pre_case_id = int(include_item[0]) if isinstance(include_item[0], str) else include_item[0]
                        # 对于独立YAML文件，总是添加依赖的用例作为前置步骤
                        if pre_case_id not in added_steps:
                            logging.info(f"Adding dependency test case: {pre_case_id}")
                            pre_case = TestCaseInfo.objects.get(id=pre_case_id)
                            pre_request = eval(pre_case.request)
                            if 'test' in pre_request:
                                test_step = pre_request['test']
                                # 修复格式
                                if 'variables' in test_step and isinstance(test_step['variables'], list):
                                    variables_dict = {}
                                    for var_item in test_step['variables']:
                                        if isinstance(var_item, dict):
                                            variables_dict.update(var_item)
                                    test_step['variables'] = variables_dict
                                if 'extract' in test_step and isinstance(test_step['extract'], list):
                                    extract_dict = {}
                                    for extract_item in test_step['extract']:
                                        if isinstance(extract_item, dict):
                                            extract_dict.update(extract_item)
                                            # 收集extract的变量到全局变量中
                                            global_variables.update(extract_item)
                                    test_step['extract'] = extract_dict
                                if 'validate' in test_step:
                                    fixed_validators = []
                                    for validator in test_step['validate']:
                                        if isinstance(validator, dict) and 'check' in validator and 'comparator' in validator and 'expected' in validator:
                                            comparator_map = {
                                                'equals': 'equal', 'equal': 'equal',
                                                'not_equals': 'not_equal', 'not_equal': 'not_equal',
                                                'assert_equal': 'equal', 'assert_equals': 'equal',
                                                'assert_not_equal': 'not_equal', 'assert_not_equals': 'not_equal'
                                            }
                                            func_name = comparator_map.get(validator['comparator'], validator['comparator'])
                                            expected_value = validator['expected']
                                            if isinstance(expected_value, str):
                                                if expected_value == '""' or expected_value == "''":
                                                    expected_value = ""
                                            fixed_validators.append({func_name: [validator['check'], expected_value]})
                                        else:
                                            fixed_validators.append(validator)
                                    test_step['validate'] = fixed_validators

                                single_test_suite['teststeps'].append(test_step)

                # 添加主测试步骤
                try:
                    request = json.loads(test_case.request)
                except:
                    # 如果json.loads失败，尝试eval（兼容旧格式）
                    request = eval(test_case.request)
                if 'test' in request:
                    test_step = request['test']
                    # 修复格式
                    if 'variables' in test_step and isinstance(test_step['variables'], list):
                        variables_dict = {}
                        for var_item in test_step['variables']:
                            if isinstance(var_item, dict):
                                variables_dict.update(var_item)
                        test_step['variables'] = variables_dict
                    if 'extract' in test_step and isinstance(test_step['extract'], list):
                        extract_dict = {}
                        for extract_item in test_step['extract']:
                            if isinstance(extract_item, dict):
                                extract_dict.update(extract_item)
                                # 收集extract的变量到全局变量中
                                global_variables.update(extract_item)
                        test_step['extract'] = extract_dict
                    if 'validate' in test_step:
                        fixed_validators = []
                        for validator in test_step['validate']:
                            if isinstance(validator, dict) and 'check' in validator and 'comparator' in validator and 'expected' in validator:
                                comparator_map = {
                                    'equals': 'equal', 'equal': 'equal',
                                    'not_equals': 'not_equal', 'not_equal': 'not_equal',
                                    'assert_equal': 'equal', 'assert_equals': 'equal',
                                    'assert_not_equal': 'not_equal', 'assert_not_equals': 'not_equal'
                                }
                                func_name = comparator_map.get(validator['comparator'], validator['comparator'])
                                expected_value = validator['expected']
                                if isinstance(expected_value, str):
                                    if expected_value == '""' or expected_value == "''":
                                        expected_value = ""
                                fixed_validators.append({func_name: [validator['check'], expected_value]})
                            else:
                                fixed_validators.append(validator)
                        test_step['validate'] = fixed_validators

                    single_test_suite['teststeps'].append(test_step)

                # 将收集到的全局变量添加到config中
                if global_variables:
                    # 为extract的变量设置默认值，避免KeyError
                    for var_name in global_variables:
                        if var_name not in single_test_suite['config']['variables']:
                            # 设置一个默认值，实际值会在extract时被替换
                            single_test_suite['config']['variables'][var_name] = ''
                    logging.info(f"Added global variables to config: {single_test_suite['config']['variables']}")

                # 创建目录结构
                testcase_dir_path = os.path.join(path, project)
                if not os.path.exists(testcase_dir_path):
                    os.makedirs(testcase_dir_path)
                    logging.info(f"Created project directory: {testcase_dir_path}")

                    # 创建debugtalk.py
                    try:
                        from ApiManager.models import DebugTalk
                        debugtalk = DebugTalk.objects.get(belong_project__project_name=project).debugtalk
                    except ObjectDoesNotExist:
                        debugtalk = ''
                        logging.info(f"DebugTalk not found for project: {project}")

                    dump_python_file(os.path.join(testcase_dir_path, 'debugtalk.py'), debugtalk)
                    logging.info(f"Created debugtalk.py in: {testcase_dir_path}")

                testcase_dir_path = os.path.join(testcase_dir_path, module)
                if not os.path.exists(testcase_dir_path):
                    os.makedirs(testcase_dir_path, exist_ok=True)
                    logging.info(f"Created module directory: {testcase_dir_path}")

                # 生成独立的YAML文件
                # 使用安全的文件名
                safe_test_name = f"{obj.suite_name}_case_{i+1}_{test_case.name}".replace(' ', '_').replace('/', '_')
                yaml_path = os.path.join(testcase_dir_path, f"{safe_test_name}.yml")

                logging.info(f"Generating independent YAML file: {yaml_path}")
                logging.info(f"Total test steps: {len(single_test_suite['teststeps'])}")

                # 记录生成的测试套件内容
                logging.info(f"Single test suite content: {json.dumps(single_test_suite, indent=2, ensure_ascii=False)}")

                dump_yaml_file(yaml_path, single_test_suite)

                # 验证文件生成
                if os.path.exists(yaml_path):
                    file_size = os.path.getsize(yaml_path)
                    logging.info(f"Independent YAML file generated successfully: {yaml_path} ({file_size} bytes)")
                else:
                    logging.error(f"Failed to generate independent YAML file: {yaml_path}")

                added_steps.add(test_case_id)

            except ObjectDoesNotExist:
                logging.warning(f"Test case not found: {test_case_id}")
                continue
            except Exception as e:
                logging.error(f"Error processing test case {test_case_id}: {str(e)}")
                continue

        logging.info(f"=== DEBUG: run_by_suite END (SUCCESS) ===")
    except Exception as e:
        logging.error(f"Error in run_by_suite: {str(e)}", exc_info=True)
        logging.info(f"=== DEBUG: run_by_suite END (ERROR) ===")



def run_by_batch(test_list, base_url, path, type=None, mode=False):
    """
    批量组装用例数据
    :param test_list:
    :param base_url: str: 环境地址
    :param type: str：用例级别
    :param mode: boolean：True 同步 False: 异步
    :return: list
    """
    import logging
    logging.info(f"run_by_batch called with test_list: {test_list}, base_url: {base_url}, path: {path}, type: {type}, mode: {mode}")

    if mode:
        # 处理AJAX请求的数据格式: 可能包含各种参数
        # AJAX模式下test_list可能包含: 纯数字ID、id=格式、suite_=格式等
        processed_items = []
        for item in test_list:
            if isinstance(item, str):
                if item.isdigit():  # 如果是纯数字，直接作为ID
                    value = item
                    if type == 'project':
                        run_by_project(value, base_url, path)
                    elif type == 'module':
                        run_by_module(value, base_url, path)
                    elif type == 'suite':
                        run_by_suite(value, base_url, path)
                    else:
                        run_by_single(value, base_url, path)
                    processed_items.append((type or 'test', value))
                elif '=' in item:
                    # 处理各种 = 格式的参数
                    key, value = item.split('=', 1)
                    if value:
                        if key.startswith('id=') or key == 'id' or key.startswith('testcase_'):
                            # 单个测试用例
                            run_by_single(value, base_url, path)
                            processed_items.append(('test', value))
                        elif key.startswith('suite_'):
                            # 套件
                            suite_id = int(value) if isinstance(value, str) else value
                            run_by_suite(suite_id, base_url, path)
                            processed_items.append(('suite', value))
                        elif key.startswith('module_'):
                            # 模块
                            module_id = int(value) if isinstance(value, str) else value
                            run_by_module(module_id, base_url, path)
                            processed_items.append(('module', value))
                        elif key.startswith('project_'):
                            # 项目
                            project_id = int(value) if isinstance(value, str) else value
                            run_by_project(project_id, base_url, path)
                            processed_items.append(('project', value))
                        else:
                            # 根据type参数决定如何处理
                            if type == 'project':
                                project_id = int(value) if isinstance(value, str) else value
                                run_by_project(project_id, base_url, path)
                            elif type == 'module':
                                module_id = int(value) if isinstance(value, str) else value
                                run_by_module(module_id, base_url, path)
                            elif type == 'suite':
                                suite_id = int(value) if isinstance(value, str) else value
                                run_by_suite(suite_id, base_url, path)
                            else:
                                test_id = int(value) if isinstance(value, str) else value
                                run_by_single(test_id, base_url, path)
                            processed_items.append((type or 'test', value))
                else:
                    # 其他字符串格式，尝试作为ID处理
                    try:
                        int(item)  # 验证是否为数字
                        if type == 'project':
                            run_by_project(item, base_url, path)
                        elif type == 'module':
                            run_by_module(item, base_url, path)
                        elif type == 'suite':
                            run_by_suite(item, base_url, path)
                        else:
                            run_by_single(item, base_url, path)
                        processed_items.append((type or 'test', item))
                    except ValueError:
                        logging.warning(f"Unknown AJAX item format skipped: {item}")
            else:
                # 非字符串类型，可能是数字或其他
                if type == 'project':
                    project_id = int(item) if isinstance(item, str) else item
                    run_by_project(project_id, base_url, path)
                elif type == 'module':
                    module_id = int(item) if isinstance(item, str) else item
                    run_by_module(module_id, base_url, path)
                elif type == 'suite':
                    suite_id = int(item) if isinstance(item, str) else item
                    run_by_suite(suite_id, base_url, path)
                else:
                    test_id = int(item) if isinstance(item, str) else item
                    run_by_single(test_id, base_url, path)
                value = str(item)
                processed_items.append((type or 'test', value))

        logging.info(f"AJAX mode processed {len(processed_items)} items: {processed_items}")
        if len(processed_items) == 0:
            logging.warning(f"No items were processed in AJAX mode. test_list: {test_list}, type: {type}")

    else:
        # This should not be reached in AJAX mode since mode=False
        # But if it is, handle test_list as a list
        if type == 'project':
            for value in test_list:
                run_by_project(value, base_url, path)

        elif type == 'module':
            for value in test_list:
                run_by_module(value, base_url, path)
        elif type == 'suite':
            for value in test_list:
                run_by_suite(value, base_url, path)

        else:
            # 处理表单POST的数据格式:
            # - 单个测试用例: ['id=123', ...] 或 ['test_123=123', ...]
            # - 套件: ['suite_2=2', ...]
            # - 模块: ['module_3=3', ...]
            # - 项目: ['project_1=1', ...]
            # - 环境和类型: ['env_name=...', 'type=...']
            processed_items = []
            for item in test_list:
                item = item.strip()
                if '=' in item and not item.startswith('env_name=') and not item.startswith('type='):
                    key, value = item.split('=', 1)
                    if value:  # 确保有值
                        # 处理各种前缀格式
                        if key == 'id' or key.startswith('id='):
                            # 直接的id参数: id=123
                            run_by_single(value, base_url, path)
                            processed_items.append(('test', value))
                        elif key.startswith('test_'):
                            # 测试用例复选框: test_123=123
                            run_by_single(value, base_url, path)
                            processed_items.append(('test', value))
                        elif key.startswith('suite_'):
                            # 套件: suite_2=2
                            suite_id = int(value) if isinstance(value, str) else value
                            run_by_suite(suite_id, base_url, path)
                            processed_items.append(('suite', value))
                        elif key.startswith('module_'):
                            # 模块: module_3=3
                            module_id = int(value) if isinstance(value, str) else value
                            run_by_module(module_id, base_url, path)
                            processed_items.append(('module', value))
                        elif key.startswith('project_'):
                            # 项目: project_1=1
                            project_id = int(value) if isinstance(value, str) else value
                            run_by_project(project_id, base_url, path)
                            processed_items.append(('project', value))
                        else:
                            # 其他未知格式，尝试作为测试用例ID处理
                            try:
                                test_id = int(value)  # 验证是否为数字ID
                                run_by_single(test_id, base_url, path)
                                processed_items.append(('test', value))
                            except ValueError:
                                logging.warning(f"Unknown parameter format skipped: {item}")

            logging.info(f"Form POST mode processed {len(processed_items)} items: {processed_items}")
            if len(processed_items) == 0:
                logging.warning(f"No items were processed in Form POST mode. test_list: {test_list}, type: {type}")


def run_by_module(id, base_url, path):
    """
    组装模块用例
    :param id: int or str：模块索引
    :param base_url: str：环境地址
    :return: list
    """
    obj = ModuleInfo.objects.get(id=id)
    test_index_list = TestCaseInfo.objects.filter(belong_module=obj, type=1).values_list('id')
    for index in test_index_list:
        run_by_single(index[0], base_url, path)


def run_by_project(id, base_url, path):
    """
    组装项目用例
    :param id: int or str：项目索引
    :param base_url: 环境地址
    :return: list
    """
    obj = ProjectInfo.objects.get(id=id)
    module_index_list = ModuleInfo.objects.filter(belong_project=obj).values_list('id')
    for index in module_index_list:
        module_id = index[0]
        run_by_module(module_id, base_url, path)


def run_test_by_type(id, base_url, path, type):
    if type == 'project':
        run_by_project(id, base_url, path)
    elif type == 'module':
        run_by_module(id, base_url, path)
    elif type == 'suite':
        run_by_suite(id, base_url, path)
    else:
        run_by_single(id, base_url, path)
