import os


class ConfigMQ:
    host: str = os.getenv("MQ_HOST", "localhost")
    port: int = int(os.getenv("MQ_PORT", "5672"))


class ConfigS3:
    endpoint: str = os.getenv("S3_ENDPOINT", "http://localhost:9000")
    region: str = os.getenv("S3_REGION", "us-east-1")
    key_id: str = os.getenv("S3_KEY_ID", "rustfsadmin")
    secret_key: str = os.getenv("S3_SECRET_KEY", "rustfsadmin")
    bucket_name: str = os.getenv("S3_BUCKET", "inversity")


class Config:
    mq = ConfigMQ()
    s3 = ConfigS3()


config = Config()
