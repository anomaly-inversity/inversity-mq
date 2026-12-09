import re
import json
import tempfile
from pypdf import PdfReader
from pika import BasicProperties
from pika.adapters.blocking_connection import BlockingChannel
from sqlalchemy import select
from app.db.schema import Document
from app.util.db import get_db
from app.util.log import logger
from app.util.disk import s3_disk
from app.util.ai_detector import predicts

HEADING_PATTERN = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+[A-Z]|BAB\s+[IVX\d]+)")


def rebuild_paragraphs(raw_text: str) -> list[str]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw_text.splitlines()]
    lines = [line for line in lines if line]

    blocks = []
    buffer = ""

    for line in lines:
        is_heading = bool(HEADING_PATTERN.match(line))

        if is_heading:
            if buffer:
                blocks.append(buffer)
                buffer = ""
            blocks.append(line)
        else:
            if buffer:
                if buffer.endswith("-"):
                    buffer = buffer[:-1] + line
                else:
                    buffer += " " + line
            else:
                buffer = line

            if re.search(r"[.?!][\"”']?$", buffer):
                blocks.append(buffer)
                buffer = ""

    if buffer:
        blocks.append(buffer)

    return blocks


def store_callback(ch: BlockingChannel, method, prop: BasicProperties, body: bytes):
    log = logger.bind(service="document_store")
    log.info("receiving message")

    try:
        json_encoded = body.decode()
        data = json.loads(json_encoded)
        documentId = data.get("documentId")
        log.info("processing", documentId=documentId)

        data = []
        for db in get_db():
            stmt = select(Document).where(Document.id == documentId).limit(1)
            document = db.scalar(stmt)

            if document is None:
                raise Exception("document not found")

            with tempfile.NamedTemporaryFile() as f:
                s3_disk.download_file(document.filePath, f.name)
                reader = PdfReader(f.name)

                for i, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if not text:
                        continue

                    blocks = rebuild_paragraphs(text)
                    for block in blocks:
                        sentences = re.split(
                            r"(?<!\bRp)(?<!\bNo)(?<!\bDr)(?<!\bDrs)(?<!\bProf)(?<!\bS\.Pd)(?<!\bS\.Kom)(?<=[.?!])\s+",
                            block,
                        )

                        for sentence in sentences:
                            clean_sentence = sentence.strip()
                            if clean_sentence and len(clean_sentence.split(" ")) >= 8:
                                data.append(
                                    {
                                        "lang": (
                                            "en" if "the" in clean_sentence else "id"
                                        ),
                                        "sentence": clean_sentence.replace('"', '""'),
                                        "page": i + 1,
                                    }
                                )

        sentences_per_page: dict[int, list[str]] = {}
        for item in data:
            page = item["page"]

            if sentences_per_page.get(page) is None:
                sentences_per_page[page] = [item]
            else:
                sentences_per_page[page].append(item)

        total = len(data)
        ai_score = 0
        human_score = 0

        for key, value in sentences_per_page.items():
            outputs = predicts(value)
            for output in outputs:
                ai_score += output.ai_score
                human_score += output.human_score

        ai_percent = round(ai_score / total, 2)
        human_percent = round(human_score / total, 2)

        log.info(
            "success",
            result={"ai": f"{ai_percent}%", "human": f"{human_percent}%"},
        )

    except Exception as e:
        log.error(e)
        pass
