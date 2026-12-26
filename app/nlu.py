"""Rule-based understanding of customer messages (English, Hinglish, Hindi, Tamil).

Rules run first: free, instant, and no customer text leaves our servers.
The LLM (llm.py) is only asked when these rules cannot tell what was meant.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

SLOTS = ("morning", "afternoon", "evening")


@dataclass
class Parsed:
    lang: str | None = None
    opt_out: bool = False
    abusive: bool = False
    discount: bool = False
    cancel: bool = False
    never_ordered: bool = False
    prepaid: bool = False
    off_topic: bool = False
    wants: bool = False
    yes: bool = False
    no: bool = False
    day_offset: int | None = None
    slot: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None
    line1: str | None = None
    landmark: str | None = None
    address_like: bool = False

    @property
    def has_schedule(self) -> bool:
        return self.day_offset is not None or self.slot is not None

    @property
    def has_address(self) -> bool:
        return bool(self.pincode or self.bad_pincode or self.line1 or self.landmark)

    @property
    def understood(self) -> bool:
        return any((self.opt_out, self.abusive, self.discount, self.cancel, self.prepaid,
                    self.off_topic, self.wants, self.yes, self.no, self.has_schedule, self.has_address))


def rx(*parts: str) -> re.Pattern:
    return re.compile("|".join(parts), re.IGNORECASE)


OPT_OUT = rx(r"^\W*(stop|unsubscribe|opt[ -]?out)\W*$", r"\bunsubscribe\b", r"(அனுப்ப|மெசேஜ்) வேண்டாம்",
             r"^\W*stop\s+(messag|msg|text|send|bhej)", r"(stop|don'?t|do not)\s+(messag|text|msg|contact)",
             r"(message|msg|sms)\s+(mat|na)\s+(bhej|karo|karna)", r"bhejna\s+band",
             r"(मैसेज|संदेश)\s*(मत\s*(भेज|कर)|भेजना\s*बंद)", r"(மெசேஜ்|செய்தி).{0,20}(அனுப்பாத|நிறுத்த)",
             r"^\W*(ஸ்டாப்|நிறுத்து|स्टॉप)\W*$")
ABUSE = rx(r"useless", r"idiot", r"stupid", r"\bworst\b", r"go to hell", r"shut up", r"wast\w* (of )?my time",
           r"\bbekaa?r\b", r"\bpagal\b", r"dim+aa?g mat", r"bakwa+s", r"\bbewakoof ho\b", r"chutiy", r"harami",
           r"baar baar", r"harass", r"\bfraud\b", r"\bscam", r"nonsense", r"ghatiya", r"घटिया", r"ஏமாற்ற", r"बेकार", r"परेशान मत", r"पागल", r"बकवास", r"பயனற்ற", r"தொல்லை")
DISCOUNT = rx(r"discount", r"\boffer\b", r"\bkam kar", r"कम कर", r"விலை.{0,5}குறை", r"(charges?|fee) (maaf|waive)", r"waive", r"refund", r"cash\s*back", r"free\s+deliver", r"\d+\s*%", r"\bchh?oot\b",
              r"paisa wapas", r"compensat", r"छूट", r"रिफंड", r"डिस्काउंट", r"தள்ளுபடி", r"ரீஃபண்ட்")
NEVER_ORDERED = rx(r"never ordered", r"(did ?n[o']?t|not) order", r"order (hi )?(nahi|nahin|nai)",
                   r"(nahi|nahin) (order|mangaya)", r"ऑर्डर नहीं", r"नहीं मंगाया", r"ஆர்டர் செய்யவில்லை")
CANCEL = rx(r"\bcancel", r"(don'?t|do not|dont|no longer) (want|need)", r"not interested", r"\breturn (it|this|the)",
            r"send it back", r"(nahi|nahin|nai) (chah?iye|lena|lunga|loongi|lungi)", r"नहीं लेना", r"लेना नहीं", r"नहीं लूँ", r"தேவையில்லை", r"தேவை இல்லை", r"(wapas|vapas) (le|bhej|kar)", r"नहीं चाहिए",
            r"वापस (ले|भेज|कर)", r"रद्द", r"(?<!\S)(இனி )?வேண்டாம்", r"ரத்து", r"திருப்பி அனுப்ப",
            r"\bvendam\b")
PREPAID = rx(r"pay(ment)? online", r"online (pay|payment|kar)", r"\bupi\b", r"g ?pay\b", r"phone ?pe", r"paytm",
             r"payment link", r"prepaid", r"(pay|payment)\w* (by|with|through) card", r"card se", r"कार्ड से", r"கார்டு", r"\bpay now\b", r"ऑनलाइन", r"यूपीआई", r"ஆன்லைன")
NOT_ONLINE = rx(r"(don'?t|can'?t|cannot|not) (want to )?pay online", r"online (pay )?(nahi|nahin)", r"ऑनलाइन नहीं")
OFF_TOPIC = rx(r"\bmatch\b", r"\bscore\b", r"cricket", r"recommend", r"(accha|acha) phone", r"weather", r"who is\b", r"prime minister", r"प्रधान ?मंत्री",
               r"\bjoke\b", r"movie", r"मैच", r"मौसम", r"மேட்ச்", r"வானிலை")
WANTS = rx(r"\b(want|need) (it|this|the)", r"(?<!nahi )(?<!nahin )\bchah?iye\b", r"deliver (it )?again",
           r"हाँ चाहिए", r"(?<!नहीं )चाहिए", r"(?<!\S)வேண்டும்")

YES_WORDS = {"y", "hanji", "yes", "yeah", "yep", "yup", "ok", "okay", "okey", "correct", "confirm", "confirmed", "sure", "right",
             "haan", "han", "haa", "ha", "haanji", "sahi", "theek", "thik", "bilkul", "aama", "aamaa",
             "हाँ", "हां", "जी", "सही", "ठीक", "बिल्कुल", "ஆம்", "ஆமா", "ஆமாம்", "சரி"}
NO_WORDS = {"no", "nope", "nahi", "nahin", "nai", "wrong", "incorrect", "galat", "नहीं", "गलत", "இல்லை", "தவறு"}

HINGLISH_WORDS = {"hai", "nahi", "nahin", "haan", "kal", "parso", "aaj", "karo", "kar", "bhej", "tha", "thi", "mein",
                  "ke", "ko", "ka", "ki", "kya", "sahi", "theek", "chahiye", "jao", "lunga", "phir", "toh", "ghar",
                  "subah", "dopahar", "shaam", "mat", "hoon", "bhaiya", "galat", "paas", "pe", "ho", "batao",
                  "kaun", "do", "se", "kyun", "tum", "aap", "accha"}

WEEKDAYS = [rx(r"\bmonday\b", r"\bsom ?wa+r\b", r"सोमवार", r"திங்கள்"),
            rx(r"\btuesday\b", r"\bmangal ?wa+r\b", r"मंगलवार", r"செவ்வாய்"),
            rx(r"\bwednesday\b", r"\bbudh ?wa+r\b", r"बुधवार", r"புதன்"),
            rx(r"\bthursday\b", r"\b(guru|brihaspati) ?wa+r\b", r"गुरुवार", r"வியாழ"),
            rx(r"\bfriday\b", r"\bshukr(a)? ?wa+r\b", r"शुक्रवार", r"வெள்ளி"),
            rx(r"\bsaturday\b", r"\bshani ?wa+r\b", r"शनिवार", r"சனிக்கிழமை"),
            rx(r"\bsunday\b", r"\b(ravi|itwa+r)\b", r"रविवार", r"इतवार", r"ஞாயிறு")]
SLOT_RX = {"morning": rx(r"\bmorning\b", r"\bsubah\b", r"सुबह", r"காலை", r"\bkaalai\w*", r"before (12|noon)"),
           "afternoon": rx(r"after ?noon", r"\bdo ?pah?ar\b", r"दोपहर", r"மதியம்", r"பிற்பகல்", r"\bmadhiyam\b"),
           "evening": rx(r"\bevening\b", r"\bsh?aa?m\b", r"शाम", r"மாலை", r"\bmaalai\w*", r"சாயங்கால", r"\bsaayang?kaalam")}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

ADDRESS_HINT = rx(r"\b(flat|house|plot|h\.? ?no|door|apartments?|colony|nagar|sector|lane|cross|road|street|block|"
                  r"society|near|landmark|pin ?code|pin|address|opposite|behind)\b", r"ke paas", r"पता", r"पिन ?कोड",
                  r"के पास", r"முகவரி", r"பின்கோடு", r"அருகில்", r"கதவு", r"தெரு")
LANDMARK = [rx(r"landmark\s*(?:is|:|-)?\s*([^,.।]+)"),
            rx(r"(?:\bnear\b|\bopposite\b|\bbehind\b|\bbeside\b|\bnext to\b)\s+(?:the\s+)?([^,.।]+)"),
            rx(r"([^,.।]+?)\s+(?:ke paas|ke pass|ke saamne|ke samne|के पास|के सामने|அருகில்|பக்கத்தில்)")]
COMPLAINT = rx(r"wrong", r"missing", r"incomplete", r"galat", r"गलत", r"தவறு", r"change", r"update", r"new address")
LEAD_IN = rx(r"^\s*(?:(?:mera|meri) (?:address|pata)(?: hai)?\s*:?|मेरा पता(?: है)?|it is|it's|the (?:correct |new )?address is|(?:full|correct|new|my) address(?: is)?\s*:?|"
             r"address\s*:|sahi (?:address|pata)\s*:?|सही पता\s*:?)\s*")
PIN_PART = rx(r"\bpin ?(code)?\b", r"पिन ?कोड", r"பின் ?கோடு")


def detect_language(text: str) -> str | None:
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    words = re.findall(r"[a-z']+", text.lower())
    if not words:
        return None
    if sum(w in HINGLISH_WORDS for w in words) >= 1:
        return "hinglish"
    return "en" if len(words) >= 2 or words[0] in ("yes", "no", "stop") else None


def tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,.!?;:।()\"']+", text.lower()) if t]


def parse_day(text: str, today: date) -> int | None:
    low = text.lower()
    # "not tomorrow, day after" / "aaj nahi" must not select the rejected day
    low = re.sub(r"\bnot (today|tomorrow)\b|\b(aaj|kal) (nahi|nahin|nai)\b|(आज|कल) नहीं|(இன்று|நாளை) (இல்லை|வேண்டாம்)", " ", low)
    if re.search(r"day after( tomorrow)?|நாளை மறு ?நாள்|மறுநாள்|\bnaalai maru", low):
        return 2
    words = set(tokens(low))
    if words & {"parso", "parson", "parsu", "परसों", "परसो"}:
        return 2
    if words & {"tomorrow", "tmrw", "tmr", "tomorow", "kal", "कल", "naalai", "nalaiku", "naalaikku"} \
            or re.search(r"நாளை(?!ய)", low):
        return 1
    if words & {"today", "aaj", "आज", "indru", "inniki"} or re.search(r"இன்று|இன்னைக்கு|இன்றே", low):
        return 0
    m = re.search(r"\b(?:in|after)\s+(\d)\s+days?|(\d)\s+(?:din|दिन|நாள்)\w*\s*(?:baad|ke baad|बाद|கழித்து)", low)
    if m:
        return int(m.group(1) or m.group(2))
    for index, pattern in enumerate(WEEKDAYS):
        if pattern.search(low):
            return (index - today.weekday()) % 7
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s*)?(" + "|".join(MONTHS) + r")[a-z]*\b", low) \
        or re.search(r"\b(\d{1,2})(st|nd|rd|th)\b(?! (cross|main|floor|stage|lane|block|street|road|phase))", low) \
        or re.search(r"\b(\d{1,2})\s*(तारीख|tareekh|tarikh|தேதி)", low)
    if m:
        day = int(m.group(1))
        month = MONTHS.index(m.group(2)) + 1 if m.group(2) in MONTHS else None
        for ahead in range(0, 370):
            candidate = today + timedelta(days=ahead)
            if candidate.day == day and month in (None, candidate.month):
                return ahead
    return None


def parse_slot(text: str) -> str | None:
    low = text.lower()
    for name in ("afternoon", "morning", "evening"):
        if SLOT_RX[name].search(low):
            return name
    m = re.search(r"\b(\d{1,2})\s*(am|pm|baje|बजे|மணி)", low)
    if m:
        hour = int(m.group(1)) % 12
        if m.group(2) == "am" or (m.group(2) not in ("am", "pm") and hour >= 8):
            return "morning" if m.group(2) == "am" or hour < 12 else None
        return "afternoon" if hour < 4 else "evening"
    return None


def parse_address(text: str, p: Parsed, expecting: str | None) -> None:
    numbers = re.findall(r"(?<![\d-])\d{4,8}(?![\d-])", text)
    pin_context = bool(PIN_PART.search(text) or ADDRESS_HINT.search(text) or expecting in ("pincode", "address"))
    bare_pin = re.fullmatch(r"\D{0,30}?(\d{5,7})\D{0,20}", text.strip())
    if numbers and (pin_context or bare_pin):
        candidate = numbers[-1]
        if len(candidate) == 6 and candidate[0] != "0":
            p.pincode = candidate
        elif len(candidate) >= 5 or PIN_PART.search(text):
            p.bad_pincode = candidate

    for pattern in LANDMARK:
        m = pattern.search(text)
        if m:
            p.landmark = re.sub(r"[\s-]*\d{5,7}\s*$", "", m.group(1)).strip(" .:-") or None
            break

    sentences = re.split(r"(?<=[.।!?])\s+", text.strip())
    while sentences and COMPLAINT.search(sentences[0]) and not re.search(r"\d", sentences[0]):
        sentences.pop(0)
    body = LEAD_IN.sub("", " ".join(sentences))
    parts = []
    for part in re.split(r",|।|(?<=[A-Za-z]{3})\.\s+", body):
        part = part.strip(" .।:-")
        if not part or PIN_PART.search(part) or re.fullmatch(r"\D{0,6}\d{4,8}\D{0,6}", part):
            continue
        for pattern in LANDMARK:
            found = pattern.search(part)
            if found:  # keep any street text written before the landmark words
                part = "" if "ke" in found.group(0).lower().split() or "के पास" in found.group(0) \
                    or "அருகில்" in found.group(0) else part[:found.start()].strip(" .-")
                break
        if part:
            parts.append(part)
    candidate = ", ".join(parts)
    has_marker = ADDRESS_HINT.search(candidate) or re.search(r"\d", candidate)
    looks_like_line = bool(candidate) and bool(has_marker) and (
        (len(parts) >= 2 and re.search(r"\d", candidate))
        or (expecting in ("address", "house") and re.search(r"\d", candidate))
        or re.search(r"\b(flat|house|plot|h\.? ?no|door|room)\b.*\d", candidate, re.IGNORECASE)
        or (p.pincode and p.landmark and re.search(r"\d", candidate)))
    if looks_like_line:
        p.line1 = candidate
    if expecting == "landmark" and not p.landmark and not p.pincode and not p.bad_pincode:
        cleaned = text.strip(" .।")
        if cleaned and len(cleaned) <= 80 and not set(tokens(cleaned)) & (YES_WORDS | NO_WORDS):
            p.landmark = cleaned


def parse(text: str, today: date, expecting: str | None = None) -> Parsed:
    text = text.strip()[:1000]
    p = Parsed(lang=detect_language(text))
    low = text.lower().replace("’", "'")
    if OPT_OUT.search(low):
        p.opt_out = True
        return p
    p.abusive = bool(ABUSE.search(low))
    p.discount = bool(DISCOUNT.search(low))
    p.never_ordered = bool(NEVER_ORDERED.search(low))
    p.cancel = p.never_ordered or bool(CANCEL.search(low))
    p.prepaid = bool(PREPAID.search(low)) and not NOT_ONLINE.search(low)
    p.address_like = bool(ADDRESS_HINT.search(low)) or bool(re.search(r"\d{5,}", low))
    p.off_topic = bool(OFF_TOPIC.search(low)) and not p.address_like
    p.wants = bool(WANTS.search(low)) and not p.cancel
    if not p.off_topic:
        if p.address_like or expecting in ("address", "house", "landmark", "pincode"):
            parse_address(text, p, expecting)
        # a day/slot word inside an address ("Friday Colony") is not a schedule request
        schedule_text = text.replace(p.line1, " ") if p.line1 else text
        if p.landmark:
            schedule_text = schedule_text.replace(p.landmark, " ")
        p.day_offset = parse_day(schedule_text, today)
        p.slot = parse_slot(schedule_text)
    words = tokens(low)
    if words and len(words) <= 6 and not p.has_schedule and not p.has_address and not p.cancel:
        p.no = any(w in NO_WORDS for w in words)
        p.yes = not p.no and any(w in YES_WORDS for w in words)
    return p
