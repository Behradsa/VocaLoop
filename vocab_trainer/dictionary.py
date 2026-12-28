"""Offline starter entries and optional word-only network lookups."""
import html
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

FIELDS = {"fa": "معنی فارسی", "example": "جمله", "definition": "تعریف انگلیسی",
          "ipa": "تلفظ IPA", "pos": "نقش دستوری", "cefr": "سطح تقریبی CEFR",
          "synonyms": "مترادف", "antonyms": "متضاد"}

# Approximate learning levels for the selected senses, not a placement test.
STARTER_DATA = {
    "apple": ("سیب", "I eat an apple every day.", "A round fruit that grows on a tree.", "/ˈæpəl/", "noun", "A1", "", ""),
    "friend": ("دوست", "She is my best friend.", "Someone you like and trust.", "/frend/", "noun", "A1", "pal", "enemy"),
    "happy": ("خوشحال", "I am happy to see you.", "Feeling pleasure or joy.", "/ˈhæpi/", "adjective", "A1", "glad", "sad"),
    "beautiful": ("زیبا", "What a beautiful day!", "Very pleasing to see or hear.", "/ˈbjuːtɪfəl/", "adjective", "A1", "lovely", "ugly"),
    "journey": ("سفر", "Life is a long journey.", "Travel from one place to another.", "/ˈdʒɜːni/", "noun", "A2", "trip", ""),
    "knowledge": ("دانش", "Knowledge is power.", "What you know or understand.", "/ˈnɒlɪdʒ/", "noun", "B1", "understanding", "ignorance"),
    "challenge": ("چالش", "This is a big challenge for me.", "A task that tests your skills.", "/ˈtʃælɪndʒ/", "noun", "B1", "test", ""),
    "improve": ("بهتر کردن", "I want to improve my English.", "To make something better.", "/ɪmˈpruːv/", "verb", "A2", "enhance", "worsen"),
    "remember": ("به خاطر سپردن", "I remember his name.", "To bring something back to mind.", "/rɪˈmembə/", "verb", "A1", "recall", "forget"),
    "opportunity": ("فرصت", "This is a great opportunity.", "A chance to do something.", "/ˌɒpəˈtjuːnəti/", "noun", "B1", "chance", ""),
    "curious": ("کنجکاو", "Children are naturally curious.", "Wanting to learn more.", "/ˈkjʊəriəs/", "adjective", "B1", "inquisitive", "indifferent"),
    "achieve": ("به دست آوردن", "You can achieve your goals.", "To reach a goal through effort.", "/əˈtʃiːv/", "verb", "B1", "accomplish", "fail"),
}


def local(term, store):
    key = term.strip().casefold()
    return {**dict(zip(FIELDS, STARTER_DATA.get(key, ()))), **store.lookup(key)}


def fetch(url):
    request = Request(url, headers={"User-Agent": "VocabTrainer/1.0"})
    with urlopen(request, timeout=5) as response:
        return json.loads(response.read(1024 * 1024))


def english(entry):
    meaning = entry["meanings"][0]
    definitions = meaning["definitions"]
    result = {"definition": definitions[0]["definition"], "pos": meaning.get("partOfSpeech"),
              "example": next((d["example"] for d in definitions if d.get("example")), ""),
              "ipa": entry.get("phonetic") or next((p["text"] for p in entry.get("phonetics", [])
                                                     if p.get("text")), "")}
    for key in ("synonyms", "antonyms"):
        terms = meaning.get(key, []) + definitions[0].get(key, [])
        result[key] = ", ".join(dict.fromkeys(terms[:5]))
    return {k: v for k, v in result.items() if isinstance(v, str) and v}


def online(term):
    """Use partial results if one provider is unavailable."""
    result = {}
    errors = (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError)
    try:
        result.update(english(fetch("https://api.dictionaryapi.dev/api/v2/entries/en/" +
                                    quote(term, safe=""))[0]))
    except errors:
        pass
    try:
        query = urlencode({"q": term, "langpair": "en|fa"})
        response = fetch("https://api.mymemory.translated.net/get?" + query)
        if str(response["responseStatus"]) == "200":
            result["fa"] = html.unescape(response["responseData"]["translatedText"])
    except errors:
        pass
    return result

