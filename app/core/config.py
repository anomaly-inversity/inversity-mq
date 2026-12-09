import os


class ConfigDB:
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", "5432"))
    user: str = os.getenv("DB_USER", "postgres")
    password: str = os.getenv("DB_PASSWORD", "postgres")
    name: str = os.getenv("DB_name", "inversities")

    def url(self):
        return f"postgresql+psycopg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


class ConfigMQ:
    host: str = os.getenv("MQ_HOST", "localhost")
    port: int = int(os.getenv("MQ_PORT", "5672"))


class ConfigS3:
    endpoint: str = os.getenv("S3_ENDPOINT", "http://localhost:9000")
    region: str = os.getenv("S3_REGION", "us-east-1")
    key_id: str = os.getenv("S3_KEY_ID", "rustfsadmin")
    secret_key: str = os.getenv("S3_SECRET_KEY", "rustfsadmin")
    bucket_name: str = os.getenv("S3_BUCKET", "inversity")


class ConfigAIDetector:
    pretrained: str = os.getenv("AI_DETECTOR_PRETRAINED", "microsoft/mdeberta-v3-base")
    path: str = os.getenv("AI_DETECTOR_PATH", "")


class Config:
    db = ConfigDB()
    mq = ConfigMQ()
    s3 = ConfigS3()
    ai_detector = ConfigAIDetector()


config = Config()
