"""PII masking for anything that leaves our system (LLM prompts) or is logged."""
import logging
import re

_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*"), "[ID]"),            # email / UPI id
    (re.compile(r"(?<!\w)(\+?\d[\d\s-]{8,}\d)(?!\w)"), "[PHONE]"),
    (re.compile(r"\d{3,}"), "[NUM]"),                                # pincodes, house numbers
]


def mask(text: str, names: tuple[str, ...] = ()) -> str:
    for pattern, token in _PATTERNS:
        text = pattern.sub(token, text)
    for full in names:
        for part in (full or "").split():
            if len(part) > 2:
                text = re.sub(re.escape(part), "[NAME]", text, flags=re.IGNORECASE)
    return text


def mask_phone(phone: str) -> str:
    return "******" + phone[-4:] if phone else ""


class PIIFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        # Keep three-digit HTTP status codes useful for operations while the
        # general numeric rule masks phone numbers, pincodes, and house numbers.
        statuses: list[str] = []

        def protect_status(match: re.Match) -> str:
            statuses.append(match.group(1))
            return "[HTTP_STATUS]"

        message = re.sub(r"\bHTTP (\d{3})\b", protect_status, message)
        message = mask(message)
        for status in statuses:
            message = message.replace("[HTTP_STATUS]", f"HTTP {status}", 1)
        record.msg, record.args = message, ()
        return True


def setup_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(PIIFilter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    # httpx logs full URLs (which contain AWBs and pincodes); keep it quiet.
    logging.getLogger("httpx").setLevel(logging.WARNING)
