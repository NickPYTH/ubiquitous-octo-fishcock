import time

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Создаёт бакет MinIO для загружаемых файлов, если его ещё нет."

    def handle(self, *args, **options):
        client = boto3.client(
            "s3",
            endpoint_url=settings.MINIO_ENDPOINT,
            aws_access_key_id=settings.MINIO_ROOT_USER,
            aws_secret_access_key=settings.MINIO_ROOT_PASSWORD,
            region_name=settings.AWS_S3_REGION_NAME,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        bucket = settings.MINIO_BUCKET
        last_error = "MinIO недоступен"
        for _ in range(20):
            try:
                client.head_bucket(Bucket=bucket)
                self.stdout.write(f"Бакет {bucket} готов.")
                return
            except ClientError as exc:
                code = str(exc.response.get("Error", {}).get("Code", ""))
                if code in {"404", "NoSuchBucket", "NotFound"}:
                    client.create_bucket(Bucket=bucket)
                    self.stdout.write(self.style.SUCCESS(f"Бакет {bucket} создан."))
                    return
                last_error = code or exc.__class__.__name__
            except Exception as exc:
                last_error = exc.__class__.__name__
            time.sleep(1)
        raise CommandError(f"Не удалось подготовить бакет {bucket}: {last_error}")
