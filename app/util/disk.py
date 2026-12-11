from app.core import config
import boto3
from botocore.client import Config


class S3Disk:
    client = boto3.client(
        "s3",
        endpoint_url=config.s3.endpoint,
        aws_access_key_id=config.s3.key_id,
        aws_secret_access_key=config.s3.secret_key,
        region_name=config.s3.region,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    )
    bucket_name = config.s3.bucket_name

    def create_bucket(self):
        self.client.create_bucket(Bucket=self.bucket_name)

    def download_file(self, key: str, local_path: str):
        self.client.download_file(self.bucket_name, key, local_path)

    def upload_file(self, key: str, f):
        if isinstance(f, str):
            self.client.upload_file(f, self.bucket_name, key)
        else:
            self.client.upload_fileobj(f, self.bucket_name, key)


s3_disk = S3Disk()
