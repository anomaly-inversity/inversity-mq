import re
import os
import json
import tempfile
import asyncio
import aio_pika
from pypdf import PdfReader
from sqlalchemy import delete, select, update
from dataclasses import dataclass
from pdf2image import convert_from_path
from sqlalchemy.orm import Session
from app.db.schema import Document, DocumentReview, DocumentStatusEnum
from app.util.db import get_db
from app.util.log import logger
from app.util.disk import s3_disk
from app.util.ai_detector import predicts
from app.util.redis import redis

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


def rebuild_sentence(x: str) -> str:
    if (
        re.findall(r"[a-z][0-9]{6,8}", x, flags=re.IGNORECASE)
        or re.findall(r"(kata kunci|keywords?|key words?)\s*?:", x, flags=re.IGNORECASE)
        or re.findall(r"\.{3,}", x)
        or re.findall(
            r"(dosen|pembimbing|penguji|advisor|supervisor|anggota\spenguji)\s((pembimbing|penguji)\s)?(utama|i|ii|iii)?",
            x,
            flags=re.IGNORECASE,
        )
        or re.findall(
            r"(\((dosen|penguji|pembimbing|advisor|supervisor|anggota\spenguji)\)|(dosen|penguji|pembimbing|advisor|supervisor|anggota\spenguji)(,|:))",
            x,
            flags=re.IGNORECASE,
        )
        or re.findall(r"(supervised\sby|di\s?bimbing\soleh)", x, flags=re.IGNORECASE)
        or re.findall(r"\bnim", x, flags=re.IGNORECASE)
        or re.findall(r"(program stud(i|y)|study program)", x, flags=re.IGNORECASE)
        or re.findall(r",\s(politeknik\snegeri\sjember),", x, flags=re.IGNORECASE)
    ):
        return ""

    x = re.sub(r"\s+", " ", x)
    x = re.sub(
        r"^(?=[ivxlcdmIVXLCDM])(m{0,3})(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})[\.\)\-\s]+",
        "",
        x,
        flags=re.IGNORECASE,
    )
    x = re.sub(r"^[0-9]{1,3}\s", "", x)
    x = re.sub(r"^.{,8}(\.|\)) ", "", x)
    x = re.sub(r"\s\(\s?.+?\,?\s?[0-9]{4}([a-z]*)?\s?\)", "", x)
    x = re.sub(r"\s?\(\s?[0-9]{4}\s?\)", "", x)
    x = re.sub(
        r"((bab|chapter)\s)?((1|2|3|4|5|i|ii|iii|iv|v)\.?\s?(pendahuluan|landasan\steori|(tinjauan|kajian)\spustaka|(metode|metodologi)\s(kegiatan|penelitian)|(hasil\s)?(dan\s)?pembahasan|kesimpulan(\sdan)?(\ssaran)?))",
        "",
        x,
        flags=re.IGNORECASE,
    )
    x = re.sub(
        r"^(pendahuluan|landasan\steori|(tinjauan|kajian)\spustaka|(metode|metodologi)\s(kegiatan|penelitian)|(hasil\s)?(dan\s)?pembahasan|kesimpulan(\sdan)?(\ssaran)?)\s",
        "",
        x,
        flags=re.IGNORECASE,
    )

    return x


@dataclass
class CheckAIInDocumentOutput:
    ai_score: float
    human_score: float
    data: list[dict]


async def check_ai_in_document(
    db: Session, document: Document, data: list[dict], log
) -> CheckAIInDocumentOutput:
    sentences_per_page: dict[int, list] = {}
    for item in data:
        page = item["page"]

        if sentences_per_page.get(page) is None:
            sentences_per_page[page] = [item]
        else:
            sentences_per_page[page].append(item)

    total = len(data)
    ai_score = 0
    human_score = 0

    idx = 0
    for key, value in sentences_per_page.items():
        outputs = predicts(value)
        for output in outputs:
            data[idx]["ai_score"] = output.ai_score
            data[idx]["human_score"] = output.human_score
            data[idx]["label"] = output.label

            ai_score += output.ai_score
            human_score += output.human_score
            idx += 1

    ai_percent = round(ai_score / total, 2)
    human_percent = round(human_score / total, 2)

    log.info(
        "success",
        result={"ai": f"{ai_percent}%", "human": f"{human_percent}%"},
    )

    result = CheckAIInDocumentOutput(
        ai_score=ai_percent,
        human_score=human_percent,
        data=data,
    )

    data_after_checked = result.data

    db.execute(delete(DocumentReview).where(DocumentReview.documentId == document.id))

    db.add_all(
        [
            DocumentReview(
                documentId=document.id,
                sentence=d["sentence"],
                aiScore=d["ai_score"],
                page=d["page"],
                paragraph=i + 1,
            )
            for i, d in enumerate(data_after_checked)
        ]
    )

    document.aiScore = result.ai_score

    db.commit()

    return result


async def generate_thumbnail(db: Session, document: Document, file: str, log) -> str:
    images = convert_from_path(file, first_page=1, last_page=1)
    image = images[0]

    with tempfile.NamedTemporaryFile() as f:
        image.save(f.name, "PNG")
        thumbnail_path = f"cover/{document.id}.png"
        s3_disk.upload_file(thumbnail_path, f.name)

        log.info("thumbnail generated", path=thumbnail_path)

        document.thumbnailPath = thumbnail_path
        db.commit()

        return thumbnail_path


def publish_job(data: dict):
    payload = json.dumps(data)
    redis.publish(f"document:{data['relatedId']}", payload)


async def store_callback(
    message: aio_pika.abc.AbstractIncomingMessage,
):

    async with message.process():
        log = logger.bind(service="document_store")
        documentId: str = ""

        try:
            json_encoded = message.body.decode()
            data = json.loads(json_encoded)
            documentId = data.get("documentId")
            log = log.bind(documentId=documentId)

            job = {
                "progress": 0,
                "event": "document.store",
                "status": "pending",
                "relatedEntity": "document",
                "relatedId": documentId,
                "events": [],
            }
            job["events"].append({"message": "Starting document process"})
            publish_job(job)

            log.info("processing")

            data = []
            for db in get_db():
                document = db.scalar(
                    select(Document).where(Document.id == documentId).limit(1)
                )

                if document is None:
                    raise Exception("document not found")

                document.status = DocumentStatusEnum.inProgress
                db.commit()

                job["progress"] += 5
                job["status"] = "inProgress"
                job["events"].append({"message": "Checking validity"})
                publish_job(job)

                with tempfile.NamedTemporaryFile() as f:
                    s3_disk.download_file(document.filePath, f.name)
                    reader = PdfReader(f.name)

                    size = os.path.getsize(f.name)
                    document.fileSize = size

                    job["progress"] += 10
                    job["events"].append({"message": "Extracting some of contents"})
                    publish_job(job)

                    in_content = True

                    for page in reader.pages:
                        text = page.extract_text()
                        if "....." in text or "………" in text:
                            in_content = False
                            break

                    for i, page in enumerate(reader.pages):
                        text = page.extract_text()

                        if "....." in text or "………" in text:
                            in_content = True
                            continue

                        if not in_content:
                            continue

                        if (
                            "daftar pustaka" in text.lower()
                            or "bibliography" in text.lower()
                        ):
                            break

                        if not text:
                            continue

                        blocks = rebuild_paragraphs(text)

                        for block in blocks:
                            sentences = re.split(
                                r"(?<!\bRp)(?<!\bNo)(?<!\bDr)(?<!\bDrs)(?<!\bProf)(?<!\bS\.Pd)(?<!\bS\.Kom)(?<=[.?!])\s+",
                                block,
                            )

                            for sentence in sentences:
                                sentence = rebuild_sentence(sentence)
                                clean_sentence = sentence.strip()

                                if (
                                    clean_sentence
                                    and len(clean_sentence.split(" ")) >= 8
                                ):
                                    data.append(
                                        {
                                            "lang": (
                                                "en"
                                                if "the" in clean_sentence
                                                else "id"
                                            ),
                                            "sentence": clean_sentence.replace(
                                                '"', '""'
                                            ),
                                            "page": i + 1,
                                        }
                                    )

                    job["events"].append({"message": "Generating thumbnail"})
                    job["events"].append(
                        {"message": "Predicting AI content each sentences"}
                    )
                    job["progress"] += 20
                    publish_job(job)

                    await asyncio.gather(
                        generate_thumbnail(db, document, f.name, log),
                        check_ai_in_document(db, document, data, log),
                    )

                job["progress"] = 100
                job["events"].append({"message": "Document process finished"})
                job["status"] = "success"
                publish_job(job)

                document.status = DocumentStatusEnum.success
                db.commit()

            log.info("finish")

        except Exception as e:
            if documentId:
                for db in get_db():
                    db.execute(
                        update(Document)
                        .where(Document.id == documentId)
                        .values(status=DocumentStatusEnum.failed)
                    )
            log.error(e)
            pass
