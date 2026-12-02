"""Cautious, local complaint-intelligence helpers."""
import re
from time import perf_counter
from backend.app.nlp.preprocessing import analyse, normalize_for_matching, tokenize
from backend.app.nlp.sentiment import (
    predict_hindi_sentiment,
    predict_hinglish_sentiment,
    predict_mixed_sentiment,
)
from backend.app.nlp.multilingual import identify
from backend.app.services.summaries import factual_summary

CATEGORY_KEYWORDS = {
    "Water Supply": {"water", "pani", "paani", "पानी", "supply", "tap", "जल", "pipeline"},
    "Electricity": {"electricity", "power", "bill", "light", "lights", "streetlight", "streetlights", "bijli", "बिजली", "विद्युत", "current"},
    "Healthcare": {"hospital", "aspatal", "doctor", "health", "medicine", "dawa", "dawai", "अस्पताल", "दवा", "चिकित्सा", "clinic"},
    "Sanitation": {"garbage", "kachra", "kooda", "waste", "drain", "drainage", "sewer", "sewerage", "nali", "naali", "nala", "naala", "toilet", "कचरा", "कूड़ा", "सफाई", "नाली", "नाला", "नाली", "गंदा", "sewage"},
    "Roads/Transport": {"road", "roads", "sadak", "sarak", "rasta", "gaddha", "gaddhe", "pothole", "bus", "traffic", "सड़क", "सड़क", "रास्ता", "गड्ढा", "गड्ढे", "transport"},
    "Ration/Aadhaar": {"ration", "aadhaar", "aadhar", "card", "rashan", "राशन", "आधार", "बायोमेट्रिक", "biometric"},
}
DRAINAGE_KEYWORDS = {
    "drain", "drainage", "sewer", "sewerage", "nali", "naali", "nala", "naala",
    "नाली", "नाला", "नाले", "sewage",
}
RECOMMENDATIONS = {
    "Water Supply": "Verify the affected locality, check existing water-supply complaints, and assign the report to the relevant department.",
    "Electricity": "Check the affected connection or locality, review related outage reports, and route the report to the electricity team.",
    "Healthcare": "Verify the service concern and route the report to the relevant health-service administrator for review.",
    "Sanitation": "Check whether a sanitation request already exists for the area and assign it to the appropriate sanitation team.",
    "Roads/Transport": "Verify the reported road or transport issue, review related reports, and route it to the responsible civic team.",
    "Ration/Aadhaar": "Verify the reported service issue and route it to the responsible ration or identity-service team.",
}
NEGATIVE = {"not", "no", "nahi", "नहीं", "unavailable", "broken", "bad", "terrible", "problem", "issue", "action", "hua"}
POSITIVE = {"thanks", "thank", "resolved", "fixed", "good", "helpful", "धन्यवाद"}

_DURATION_AMOUNT = (
    r"\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"ek|do|teen|char|chaar|paanch|panch|chhe|che|saat|aath|nau|das|"
    r"एक|दो|तीन|चार|पांच|पाँच|छह|छः|सात|आठ|नौ|दस|"
    r"few|several|कई|कईयों"
)
_DURATION_PREFIX = (
    r"(?:(?:over\s+the\s+past|in\s+the\s+last|for|since|from|past|last|"
    r"pichle|pichhle|pichla|pichhli|beete|पिछले|पिछली|पिछला|बीते|करीब|लगभग)\s+)?"
)
_DURATION_UNITS = (
    ("days", r"days?|din(?:o?n)?|दिन(?:ों|ो)?"),
    ("weeks", r"weeks?|hafta|hafte|hafton|हफ्ता|हफ्ते|हफ्तों|सप्ताह(?:ों)?|saptah"),
    ("months", r"months?|mahina|mahine|mahino|महीना|महीने|महीनों"),
    ("hours", r"hours?|ghanta|ghante|ghanton|घंटा|घंटे|घंटों"),
    ("years", r"years?|saal|varsh|साल|वर्ष"),
)
_DURATION_NUMBERS = {
    "a": "1", "an": "1", "one": "1", "ek": "1", "एक": "1",
    "two": "2", "do": "2", "दो": "2",
    "three": "3", "teen": "3", "तीन": "3",
    "four": "4", "char": "4", "chaar": "4", "चार": "4",
    "five": "5", "paanch": "5", "panch": "5", "पांच": "5", "पाँच": "5",
    "six": "6", "chhe": "6", "che": "6", "छह": "6", "छः": "6",
    "seven": "7", "saat": "7", "सात": "7",
    "eight": "8", "aath": "8", "आठ": "8",
    "nine": "9", "nau": "9", "नौ": "9",
    "ten": "10", "das": "10", "दस": "10",
    "few": "several", "several": "several", "कई": "several", "कईयों": "several",
}


def _duration_details(text: str) -> tuple[str | None, str | None]:
    matches = []
    relative_patterns = (
        (r"\b(?:since|from)\s+yesterday\b", "since yesterday"),
        (
            r"\b(?:since|from)\s+last\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
            None,
        ),
    )
    for pattern, normalized_value in relative_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            value = normalized_value or re.sub(
                r"^from\s+", "since ", match.group(0), flags=re.IGNORECASE,
            )
            matches.append((match.start(), value, match.group(0)))
    for normalized_unit, unit_pattern in _DURATION_UNITS:
        pattern = (
            rf"(?<!\w){_DURATION_PREFIX}(?P<amount>{_DURATION_AMOUNT})\s+"
            rf"(?P<unit>{unit_pattern})(?:\s*(?:से|se))?(?!\w)"
        )
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            amount = match.group("amount")
            normalized_amount = _DURATION_NUMBERS.get(amount.casefold())
            if normalized_amount is None:
                normalized_amount = str(int(amount))
            unit = normalized_unit
            if normalized_amount == "1":
                unit = unit[:-1]
            matches.append((match.start(), f"{normalized_amount} {unit}", match.group(0).strip()))
    if not matches:
        return None, None
    _, value, evidence = min(matches, key=lambda match: match[0])
    return value, evidence

_FREQUENCY_PATTERNS = (
    (r"\b(?:twice a week|two times a week)\b", "twice a week"),
    (r"\b(?:every morning)\b", "every morning"),
    (r"\b(?:every day|daily|each day)\b", "daily"),
    (r"\bweekly\b", "weekly"),
    (r"(?:हर\s+सुबह)", "every morning"),
    (r"(?:रोज़|रोज|प्रतिदिन)", "daily"),
    (r"सप्ताह\s+में\s+(?:दो|2)\s+बार", "twice a week"),
)

def _frequency_details(text: str) -> tuple[str | None, str | None]:
    matches = []
    for pattern, normalized_value in _FREQUENCY_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            matches.append((match.start(), normalized_value, match.group(0)))
    if not matches:
        return None, None
    _, value, evidence = min(matches, key=lambda match: match[0])
    return value, evidence


def _previous_action(text: str) -> str | None:
    if re.search(r"\b(kai|several|multiple|many|repeat(?:ed|edly)?)\b.{0,30}\b(complain|complaint|report)", text, re.I) or re.search(r"complain\s+kiya", text, re.I): return "Complaints reportedly submitted several times."
    if re.search(r"\bcomplain(?:t)?\b|\breport(?:ed)?\b|शिकायत", text, re.I): return "A previous complaint or report is mentioned."
    return None

_UNAVAILABLE_PATTERNS = (
    ("Water Supply", (
        r"(?<![\u0900-\u097f])(?:पानी|जल)(?![\u0900-\u097f])[^.!?।\n]{0,40}(?:नहीं\s+(?:आ|मिल|पहुंच|बह)\s+रहा(?:\s+है)?|उपलब्ध\s+नहीं|बंद\s+है|आपूर्ति\s+बाधित)",
        r"\b(?:pani|water)\b[^.!?।\n]{0,40}(?:nahi\s+(?:aa|mil|pahunch)\s+raha(?:\s+hai)?|not\s+available|unavailable|supply\s+band\s+hai|band\s+hai)\b",
    )),
    ("Electricity", (
        r"(?:बिजली|विद्युत|बत्ती)[^.!?।\n]{0,40}(?:नहीं\s+(?:आ|मिल)\s+रही(?:\s+है)?|नहीं\s+आती|बंद\s+है|कटौती\s+हो\s+रही|आपूर्ति\s+बाधित)",
        r"\b(?:bijli|electricity|light|lights|streetlights?)\b[^.!?।\n]{0,40}(?:nahi\s+(?:aa|mil)\s+rahi(?:\s+hai)?|nahi\s+aati|band\s+hai|no\s+supply|not\s+available|unavailable|not\s+working|do\s+not\s+work)\b",
        r"\b(?:streetlights?)\b[^.!?।\n]{0,30}\b(?:broken|not\s+working|do\s+not\s+work)\b",
    )),
    ("Healthcare", (
        r"(?:दवा|चिकित्सा|अस्पताल|डॉक्टर)[^.!?।\n]{0,40}(?:उपलब्ध\s+नहीं|नहीं\s+मिल|नहीं\s+आते)",
        r"\b(?:dawa|medicine|healthcare|hospital|doctor)\b[^.!?।\n]{0,40}(?:not\s+available|nahi\s+mil|nahi\s+aate)\b",
    )),
    ("Sanitation", (
        r"(?:कचरा|सफाई|नाली|नाला|गंदगी)[^.!?।\n]{0,40}(?:नहीं\s+हुई|नहीं\s+हो\s+रही|नहीं\s+उठा|जमा\s+है|बंद\s+है|जाम\s+है|block(?:ed)?)",
        r"\b(?:kachra|kooda|garbage|cleaning|drain|drainage|sewer|sewage|nali|naali|nala|naala)\b[^.!?।\n]{0,40}(?:not\s+done|not\s+collected|uncollected|nahi\s+hui|nahi\s+utha|piled\s+up|band\s+hai|blocked|block|jam\s+hai)\b",
    )),
    ("Roads/Transport", (
        r"(?:सड़क|सड़क|रास्ता)[^.!?।\n]{0,40}(?:ठीक\s+नहीं|मरम्मत\s+नहीं|बंद\s+है|खराब\s+है|गड्ढा|टूटी)",
        r"\b(?:sadak|road|transport)\b[^.!?।\n]{0,40}(?:not\s+repaired|not\s+fixed|blocked|kharab|pothole|damaged)\b",
    )),
    ("Ration/Aadhaar", (
        r"(?:राशन|आधार|बायोमेट्रिक)[^.!?।\n]{0,40}(?:नहीं\s+मिल|नहीं\s+बन|काम\s+नहीं\s+कर)",
        r"\b(?:ration|aadhaar|aadhar|biometric)\b[^.!?।\n]{0,40}\b(?:nahi\s+(?:mil|ban|ho)|not\s+working|not\s+available)\b",
    )),
)
_ACTIVE_CONCERN_PATTERNS = (
    r"(?:समस्या|दिक्कत|परेशानी|मसला|मुद्दा)(?![^.!?।\n]{0,35}(?:नहीं|नही)\b)[^.!?।\n]{0,35}(?:बनी\s+हुई(?:\s+है)?|जारी(?:\s+है)?|अभी\s+भी\s+है|हो\s+रही\s+है|बढ़\s+रही\s+है|है)",
    r"(?:समस्या|दिक्कत|परेशानी|मुद्दा)[^.!?।\n]{0,35}(?:हल|ठीक|सुलझ|समाधान)[^.!?।\n]{0,15}(?:नहीं|नही)\s+(?:हुआ|हुई|है|मिला|मिली)",
    r"\b(?:problem|issue|dikkat|pareshani|masla)\b(?![^.!?।\n]{0,35}\b(?:nahi|nahin|not)\b)[^.!?।\n]{0,35}\b(?:bani hui(?: hai)?|jari(?: hai)?|abhi bhi hai|ho rahi hai|hai|remains|persists|unresolved)\b",
    r"\b(?:problem|issue|dikkat)\b[^.!?।\n]{0,35}\b(?:nahi\s+(?:hua|hui|suljha|solve)|not\s+(?:solved|fixed|resolved))\b",
)
_RESOLVED_PATTERNS = (
    r"(?:पहले|पूर्व में)[^.!?।\n]{0,50}(?:अब|अभी)[^.!?।\n]{0,35}(?:ठीक|सामान्य|नियमित|सुलझ|हल|आने लगा|आ रही है)",
    r"(?:समस्या|दिक्कत|परेशानी)[^.!?।\n]{0,35}(?:हल|ठीक|सुलझ)[^.!?।\n]{0,15}(?:हो गई|गई|हुई|है)",
    r"\b(?:pehle|earlier|previously)\b[^.!?।\n]{0,50}\b(?:ab|now|currently)\b[^.!?।\n]{0,35}\b(?:theek|normal|regular|fixed|solved|resolved|working)\b",
    r"\b(?:problem|issue)\b[^.!?।\n]{0,35}\b(?:solve|fixed|resolved|cleared)\s+(?:ho\s+)?(?:gaya|gayi|hui|hai)?\b",
    r"\b(?:problem|issue|concern)\b[^.!?।\n]{0,40}\b(?:(?:was|has\s+been|is\s+now|got)\s+)?(?:resolved|fixed|solved|cleared)\b",
)
_HISTORICAL_PATTERNS = (
    r"\b(?:last year|years? ago|back in \d{4}|in \d{4})\b",
    r"(?:पिछले साल|कई साल पहले|सालों पहले)",
    r"\b(?:pichle saal|kai saal pehle|saalon pehle)\b",
)
_FUTURE_PATTERNS = (
    r"\b(?:may|might|could|will|shall)\b[^.!?।\n]{0,45}\b(?:tomorrow|next\s+(?:day|week|month|year)|soon|in\s+\d+\s+(?:days|weeks|months))\b",
    r"(?:कल|अगले\s+(?:दिन|हफ्ते|महीने|साल))[^.!?।\n]{0,45}(?:सकता|सकती|सकते)",
    r"\b(?:kal|agle\s+(?:din|hafte|mahine|saal))\b[^.!?।\n]{0,45}\b(?:sakta|sakti|sakte)\b",
)
_RECURRED_PATTERNS = (
    r"(?:फिर\s+से|दोबारा)[^.!?।\n]{0,30}(?:शुरू|हो|आ)",
    r"\b(?:phir\s+se|dobara)\b[^.!?।\n]{0,30}\b(?:shuru|start|ho|aa)\b",
    r"\b(?:again|recurred|started\s+again)\b",
)
_NO_CURRENT_CONCERN_PATTERNS = (
    r"(?:समस्या|दिक्कत)\s+नहीं\s+(?:हुई|है|रही|थी)",
    r"\b(?:problem|issue|dikkat)\s+nahi\s+(?:hui|hai|rahi)\b",
    r"\bno\s+(?:current\s+)?(?:problem|issue)\b",
)
_NO_ACTION_PATTERNS = (
    r"\b(?:no|not|nahi)\b[^.!?।\n]{0,40}\b(?:action|response|solution|resolve)\b",
    r"\b(?:action|response|solution)\b[^.!?।\n]{0,40}\b(?:nahi|not|no)\b",
    r"(?:कोई|अब\s+तक|अभी\s+तक)[^.!?।\n]{0,40}(?:कार्रवाई|जवाब|समाधान)[^.!?।\n]{0,20}(?:नहीं|नही)(?:\s+(?:हुई|हुआ|मिला|मिली|किया|की|गई|गया))?",
    r"(?:कार्रवाई|जवाब|समाधान)[^.!?।\n]{0,40}(?:नहीं|नही)\s+(?:हुई|हुआ|मिला|मिली|किया|की|गई|गया)",
    r"(?:नहीं|नही)[^.!?।\n]{0,40}(?:कार्रवाई|जवाब|समाधान)",
)
_SERVICE_NAMES = {
    "Water Supply": "water supply",
    "Electricity": "electricity",
    "Healthcare": "healthcare",
    "Sanitation": "sanitation",
    "Roads/Transport": "road or transport service",
    "Ration/Aadhaar": "ration or identity service",
}

def classify_category(text: str) -> tuple[str, int, dict[str, int], int]:
    tokens = set(tokenize(normalize_for_matching(text)))
    scores = {label: len(tokens & keys) for label, keys in CATEGORY_KEYWORDS.items()}
    if tokens & DRAINAGE_KEYWORDS:
        category, hits = "Sanitation", max(1, scores["Sanitation"])
    else:
        hits = max(scores.values())
        winners = [label for label, score in scores.items() if score == hits and score > 0]
        category = winners[0] if len(winners) == 1 else "Needs human review"
    if category == "Needs human review":
        hits = 0
    return category, hits, scores, len(tokens)


def _concern_details(text: str, category: str) -> tuple[str | None, str | None]:
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?।])\s+", text) if sentence.strip()]
    for sentence in reversed(sentences):
        if any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in _FUTURE_PATTERNS):
            continue
        if any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in _HISTORICAL_PATTERNS):
            continue
        for pattern in _RECURRED_PATTERNS:
            match = re.search(pattern, sentence, flags=re.IGNORECASE)
            if match:
                service = _SERVICE_NAMES.get(category, "civic service")
                return f"The {service} concern has recurred.", match.group(0)

        if any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in _RESOLVED_PATTERNS):
            return None, None

        for service, patterns in _UNAVAILABLE_PATTERNS:
            for pattern in patterns:
                match = re.search(pattern, sentence, flags=re.IGNORECASE)
                if match:
                    description = _SERVICE_NAMES.get(service, service.lower())
                    return f"{description.capitalize()} is unavailable.", match.group(0)

        if any(re.search(pattern, sentence, flags=re.IGNORECASE) for pattern in _NO_CURRENT_CONCERN_PATTERNS):
            return None, None

        for pattern in _ACTIVE_CONCERN_PATTERNS:
            match = re.search(pattern, sentence, flags=re.IGNORECASE)
            if match:
                service = _SERVICE_NAMES.get(category, "civic service")
                return f"The {service} concern remains unresolved.", match.group(0)

        for pattern in _NO_ACTION_PATTERNS:
            match = re.search(pattern, sentence, flags=re.IGNORECASE)
            if match:
                return "No action or response is reported.", match.group(0)
    return None, None


_POSITIVE_CIVIC_PATTERNS = (
    r"(?:काफी|बहुत|अच्छा|बेहतर).{0,20}सुधार\s+(?:हुआ|हुई|है|हो\s+रहा\s+है)",
    r"सुधार\s+(?:हुआ|हुई|है)",
    r"समस्या\s+नहीं\s+(?:हुई|है|रही|थी)",
    r"\b(?:problem|issue)\s+nahi\s+(?:hui|hai|rahi)\b",
    r"\b(?:kaafi|bahut)\s+(?:sudhar|improvement)\s+(?:hua|hui|hai)\b",
    r"\bservice\s+(?:has\s+)?improved\b",
    r"\b(?:resolved|fixed|working again)\b",
)
_NEGATIVE_CIVIC_PATTERNS = (
    r"(?<![\u0900-\u097f])(?:पानी|जल)(?![\u0900-\u097f])[^.!?।\n]{0,30}नहीं\s+(?:आ|मिल|पहुंच|बह)\s+रहा",
    r"(?:बिजली|विद्युत).{0,30}नहीं\s+(?:आ|मिल)\s+रही",
    r"(?:दवा|चिकित्सा|अस्पताल).{0,30}(?:उपलब्ध\s+नहीं|नहीं\s+मिल)",
    r"(?:राशन|आधार|बायोमेट्रिक).{0,30}(?:नहीं\s+मिल|नहीं\s+बन|काम\s+नहीं\s+कर)",
    r"\b(?:pani|paani|water)\b[^.!?।\n]{0,30}\bnahi\s+(?:aa|mil|pahunch)\s+raha",
    r"\b(?:bijli|electricity|light)\b.{0,30}\bnahi\s+(?:aa|mil)\s+rahi",
    r"\b(?:kachra|kooda|garbage)\b[^.!?।\n]{0,40}\b(?:jama|piled\s+up|not\s+collected|uncollected)\b",
    r"\b(?:nali|naali|nala|naala|drain|sewer)\b[^.!?।\n]{0,40}\b(?:band|blocked|jam)\b",
    r"\b(?:sadak|road)\b[^.!?।\n]{0,40}\b(?:kharab|damaged|pothole|gaddha|gaddhe)\b",
    r"\b(?:ration|aadhaar|aadhar|biometric)\b.{0,30}\b(?:nahi\s+(?:mil|ban|ho)|not\s+working|not\s+available)\b",
    r"\b(?:not\s+available|unavailable|not\s+working|no\s+action|not\s+fixed)\b",
    r"\b(?:nahi|not)\b.{0,25}\b(?:solve|resolve|action|response)\b",
    r"\b(?:solve|resolve|action|response)\b.{0,25}\b(?:nahi|not)\b",
    r"(?:कोई|अब\s+तक|अभी\s+तक).{0,35}(?:कार्रवाई|जवाब|समाधान).{0,18}नहीं\s+(?:हुई|हुआ|मिला|मिली)",
)


def _civic_sentiment_override(text: str) -> tuple[str, str] | None:
    positive = next((match for pattern in _POSITIVE_CIVIC_PATTERNS
                     if (match := re.search(pattern, text, flags=re.IGNORECASE))), None)
    negative = next((match for pattern in _NEGATIVE_CIVIC_PATTERNS
                     if (match := re.search(pattern, text, flags=re.IGNORECASE))), None)
    if positive and not negative:
        return "Positive", positive.group(0)
    if negative and not positive:
        return "Negative", negative.group(0)
    return None

def _locations(text: str) -> list[str]:
    found = re.findall(r"\b(?:in|at|near)\s+([A-Z][A-Za-z .'-]{2,40})(?=[,.!?]|\s+(?:for|since|and|but)|$)", text)
    return list(dict.fromkeys(item.strip() for item in found))

def predict(text: str) -> dict:
    started = perf_counter(); technical = analyse(text); language_identity = identify(text)
    # The legacy heuristic remains a transparent fallback only.  When IndicLID
    # is installed its result is surfaced and drives language-specific routing.
    if language_identity["available"]:
        technical["language"] = language_identity["language"]
        technical["script"] = language_identity["script"]
    technical["language_identification"] = language_identity
    observed = set(technical["tokens"])
    category, hits, scored, category_token_count = classify_category(text)
    confidence = round(hits / max(1, category_token_count), 2) if hits else None
    duration, duration_evidence = _duration_details(text)
    frequency, frequency_evidence = _frequency_details(text)
    previous_action = _previous_action(text)
    unresolved, concern_evidence = _concern_details(text, category)
    negative_hits, positive_hits = sum(token in NEGATIVE for token in observed), sum(token in POSITIVE for token in observed)
    sentiment_evidence = None
    if technical["language"].startswith("Hindi"):
        sentiment_result = predict_hindi_sentiment(text)
        sentiment = sentiment_result["label"]
        sentiment_explanation = f"{sentiment_result['method']}; confidence {sentiment_result['confidence']:.0%}. {sentiment_result['limitations']}"
        sentiment_method = sentiment_result["method"]
    elif technical["language"].startswith("Hinglish"):
        sentiment_result = predict_hinglish_sentiment(text)
        sentiment = sentiment_result["label"]
        sentiment_explanation = f"{sentiment_result['method']}; confidence {sentiment_result['confidence']:.0%}. {sentiment_result['limitations']}"
        sentiment_method = sentiment_result["method"]
    elif technical["language"].startswith("Mixed Hindi/English"):
        sentiment_result = predict_mixed_sentiment(text)
        sentiment = sentiment_result["label"]
        sentiment_explanation = f"{sentiment_result['method']}; confidence {sentiment_result['confidence']:.0%}. {sentiment_result['limitations']}"
        sentiment_method = sentiment_result["method"]
    else:
        sentiment = "Negative" if negative_hits > positive_hits else "Positive" if positive_hits > negative_hits else "Neutral"
        sentiment_explanation = "A local lexical estimate based on words in the submitted text; it requires human review."
        sentiment_method = "Transparent lexical baseline (not trained for this language/task)"
    if technical["language"].startswith(("Hindi", "Hinglish", "Mixed Hindi/English")):
        override = _civic_sentiment_override(text)
        if override:
            sentiment, sentiment_evidence = override
            sentiment_method = "Explicit Hindi/Hinglish civic phrase rule"
            sentiment_explanation = (
                f"Matched the explicit phrase “{sentiment_evidence}”. "
                "This local rule overrides the general-domain sentiment estimate."
            )
    issue = f"{category} concern" if category != "Needs human review" else "Civic service concern"
    if unresolved:
        finding = f"{issue} reported" + (f" for {duration}" if duration else "") + "."
        if previous_action:
            finding += " A previous report is mentioned; the concern remains unresolved."
        else:
            finding += " The resident reports that the concern remains unresolved."
    elif sentiment == "Positive" and sentiment_evidence:
        service = _SERVICE_NAMES.get(category, "Civic service").capitalize()
        if re.search(r"सुधार|बेहतर|improv|sudhar", sentiment_evidence, flags=re.IGNORECASE):
            finding = f"{service} appears improved; no unresolved concern was identified."
        else:
            finding = f"No current unresolved {service} concern was identified."
    else:
        finding = f"{issue} mentioned; no unresolved concern was identified."
    summary_result = factual_summary(text)
    technical.update({"model": "Transparent keyword baseline (not a trained civic classifier)", "model_version": "rules-1.1", "category_scores": scored, "processing_time_ms": round((perf_counter() - started) * 1000, 2)})
    warnings = ["Model-generated suggestions are not verified facts.", "This local baseline has not been validated for operational decisions."]
    if summary_result.get("warning"): warnings.append(summary_result["warning"])
    return {"original_text": text, "detected_language": technical["language"], "category": category, "category_confidence": confidence, "sentiment": sentiment, "sentiment_evidence": sentiment_evidence, "sentiment_explanation": sentiment_explanation, "sentiment_method": sentiment_method, "main_finding": finding, "summary": summary_result["summary"], "summary_method": summary_result["method"], "summary_evidence": summary_result["evidence"], "extracted_information": {"issue": issue, "affected_service": category if category != "Needs human review" else "Not mentioned", "reported_duration": duration or "Not mentioned", "reported_frequency": frequency or "Not mentioned", "previous_action": previous_action or "Not mentioned", "unresolved_concern": unresolved or "Not mentioned", "named_locations_or_organisations": _locations(text) or ["Not mentioned"]}, "reported_duration": duration, "reported_duration_evidence": duration_evidence, "reported_frequency": frequency, "reported_frequency_evidence": frequency_evidence, "previous_action": previous_action, "current_unresolved_concern": unresolved, "current_concern_evidence": concern_evidence, "recommended_next_step": RECOMMENDATIONS.get(category, "Review the report, verify the details with the resident, and route it to the appropriate service team."), "urgency": "Needs human review", "similar_complaints": [], "model_metadata": {"name": "Local civic rules + Hindi/Hinglish sentiment models", "version": "local-nlp-2", "confidence_supported": False}, "warnings": warnings, "technical_details": technical}
