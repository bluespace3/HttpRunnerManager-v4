import json

from django_celery_beat import models as celery_models


def create_task(name, task, task_args, crontab_time, desc):
    '''
    新增定时任务
    :param name: 定时任务名称
    :param task: 对应tasks里已有的task
    :param task_args: list 参数
    :param crontab_time: 时间配置
    :param desc: 定时任务描述
    :return: ok
    '''
    # 获取或创建 crontab
    crontab = celery_models.CrontabSchedule.objects.filter(**crontab_time).first()
    if crontab is None:
        # 如果没有就创建，有的话就继续复用之前的crontab
        crontab = celery_models.CrontabSchedule.objects.create(**crontab_time)

    # 创建或更新 PeriodicTask with crontab already set
    task_obj, created = celery_models.PeriodicTask.objects.get_or_create(
        name=name,
        task=task,
        defaults={
            'crontab': crontab,
            'enabled': True,
            'kwargs': json.dumps(task_args, ensure_ascii=False),
            'description': desc
        }
    )

    if not created:
        # If task already exists, update it
        task_obj.crontab = crontab
        task_obj.enabled = True
        task_obj.kwargs = json.dumps(task_args, ensure_ascii=False)
        task_obj.description = desc
        task_obj.save()

    return 'ok'


def change_task_status(name, mode):
    '''
    任务状态切换：open or close
    :param name: 任务名称
    :param mode: 模式
    :return: ok or error
    '''
    try:
        task = celery_models.PeriodicTask.objects.get(name=name)
        task.enabled = mode
        task.save()
        return 'ok'
    except celery_models.PeriodicTask.DoesNotExist:
        return 'error'


def delete_task(name):
    '''
    根据任务名称删除任务
    :param name: task name
    :return: ok or error
    '''
    try:
        task = celery_models.PeriodicTask.objects.get(name=name)
        task.enabled = False  # 设置关闭
        task.delete()
        return 'ok'
    except celery_models.PeriodicTask.DoesNotExist:
        return 'error'
