import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class ConfigDB:
    host: str
    port: int
    user: str
    password: str
    name: str

    def url(self):
        return f"postgresql+psycopg://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


@dataclass
class ConfigMQ:
    host: str
    port: int


@dataclass
class ConfigRedis:
    host: str
    port: int


@dataclass
class ConfigS3:
    endpoint: str
    region: str
    key_id: str
    secret_key: str
    bucket_name: str


@dataclass
class ConfigAIDetector:
    pretrained: str
    path: str


@dataclass
class Config:
    db: ConfigDB
    mq: ConfigMQ
    redis: ConfigRedis
    s3: ConfigS3
    ai_detector: ConfigAIDetector


config: Config = Config(
    db=ConfigDB(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        name=os.getenv("DB_name", "inversities"),
    ),
    mq=ConfigMQ(
        host=os.getenv("MQ_HOST", "localhost"),
        port=int(os.getenv("MQ_PORT", "5672")),
    ),
    redis=ConfigRedis(
        host=os.getenv("REDIS_HOST", "localhost"),
        port=int(os.getenv("REDIS_PORT", "6379")),
    ),
    s3=ConfigS3(
        endpoint=os.getenv("S3_ENDPOINT", "http://localhost:9000"),
        region=os.getenv("S3_REGION", "us-east-1"),
        key_id=os.getenv("S3_KEY_ID", "rustfsadmin"),
        secret_key=os.getenv("S3_SECRET_KEY", "rustfsadmin"),
        bucket_name=os.getenv("S3_BUCKET", "inversity"),
    ),
    ai_detector=ConfigAIDetector(
        pretrained=os.getenv(
            "AI_DETECTOR_PRETRAINED",
            "distilbert/distilbert-base-multilingual-cased",
        ),
        path=os.getenv("AI_DETECTOR_PATH", ""),
    ),
)
