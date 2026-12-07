from celery import shared_task


@shared_task
def celery_smoke_test():
    return "Celery worker processed the task successfully."
