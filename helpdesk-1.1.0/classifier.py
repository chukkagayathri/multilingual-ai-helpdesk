"""Language, category and urgency detection."""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, make_pipeline

from generate_data import build_tickets

# Wording that always means a security incident, whatever the model says. Deliberately cautious:
# a false alarm costs less than a missed attack. Plain "leak" is not listed, because a water leak
# or a memory leak is not an incident; leaks of data, passwords and so on are.
_LATIN_SECURITY = (
    r"\b(hack\w*|ransom\w*|phish\w*|malware|spyware|trojan|botnet|ddos|virus(es)?|breach\w*|stolen|steal\w*|"
    r"compromis\w*|unauthori[sz]ed|encrypted|exposed|brute[- ]force|identity theft|cyber ?attack\w*|leaked)\b"
    r"|\btaken over\b|\bunder attack\b|\bfake (website|site|link|email|page|call)\b"
    r"|\bwithout (my |our )?(permission|authori[sz]ation|consent|knowledge)\b"
    r"|\bsuspicious (login|activity|transaction|sign.?in|email|link)\w*"
    r"|\b(data|password|credential|customer|database|personal information)s? "
    r"(was |were |got |has been |have been |is |are )?(leak\w*|exposed)\b"
    r"|\bleak\w* (of )?(data|password|credential|customer|database|personal)"
    r"|\bunknown (person|device|country|user)\b|\banother country\b"
    # romanised Hindi and Bangla
    r"|\b(chori|nakli|kabz\w*|dokhol|bina (permission|ijazat)|onumoti (chhara|charai))\b"
)
_INDIC_SECURITY = (
    # Hindi
    r"हैक|रैनसम|फिरौती|फिशिंग|वायरस|मैलवेयर|ट्रोजन|चोरी|नकली|कब्ज|एन्क्रिप्ट|अनधिकृत|बिना (अनुमति|इजाज़त)|संदिग्ध"
    r"|(डेटा|पासवर्ड|जानकारी|ग्राहक).{0,15}लीक|लीक हो"
    # Bangla
    r"|হ্যাক|র\u200d?্যানসম|মুক্তিপণ|ফিশিং|ভাইরাস|ম্যালওয়্যার|ট্রোজন|চুরি|ভুয়ো|নকল|দখল|এনক্রিপ্ট|অননুমোদিত"
    r"|অনুমতি (ছাড়া|ব্যতীত)|সন্দেহজনক|ফাঁস"
)
SECURITY_WORDS = re.compile(_LATIN_SECURITY + "|" + _INDIC_SECURITY, re.IGNORECASE)
# Common romanised function words. They decide Hinglish vs Banglish vs English
# when the model alone is unsure. Words that occur in both are left out.
HINDI_WORDS = set("""mera meri mere hai hain ho gaya gaye gayi nahi kya aap aapka aapki aapko hamare hamara
hamari mujhe mujhse kaise karo kijiye dijiye bhi mein liye abhi tak raha rahi rahe kab kyun badal badalna bhool
sakte sakta paisa wapas bahut der khul khulta atak bhej madad jaldi lagta saare maine kisi aaya aayi baar kata
chahta hoon kar karna karein bana dalne dena chahiye wala tay hui sabke yahan aaj subah baje khali mila mili
bheja bheje jama jodne rakh rahe samjha bataiye hamesha dikh dikha dikhta bigda manga anjaan ajeeb baare kahan
koi hua hue dusre naya naye kuch""".split())
BANGLA_WORDS = set("""amar ami amader apnar apnader apnara apni korte korun kore koreche hoyeche hoye geche nei ache
kibhabe jonno kintu ekhono ekhon keu kono parchi parben pathan pathate dekhacche dekhben bodle bodlate taka theke
niye chai sahajjo onek khub lagche hocche holo keno kokhon notun sob goto ferot ebong ashe somoy ekta bhule gechi
diye felechi hobe hisebe koren janate motamot sokal sobar ekhane khola pore tothyo dubar faka ajana ochena ojut
pai ni dhore shesh meyad chirotore kothay nichchen bochhor dekhte pacchi bhenge peyechi chaiyeche pathano banai
bujhiye dite shosta jete korbo korle ashche dekhche dekha jacche esheche bondho onno amra neoa kaj janan
bhul banan namer""".split())

# The danda (U+0964, U+0965) is shared by Hindi and Bangla, so it is not counted.
DEVANAGARI = re.compile(r"[\u0900-\u0963\u0966-\u097F]")
BENGALI = re.compile(r"[\u0980-\u09FF]")
LATIN = re.compile(r"[A-Za-z]")
WORD = re.compile(r"[a-z]+")


def detect_script(text):
    counts = {"devanagari": len(DEVANAGARI.findall(text)),
              "bengali": len(BENGALI.findall(text)),
              "latin": len(LATIN.findall(text))}
    # Mixed messages often contain English words, so Indian scripts get priority.
    indian = max(("devanagari", "bengali"), key=counts.get)
    if counts[indian] and counts[indian] >= 0.3 * counts["latin"]:
        return indian
    return "latin"


def _features():
    return FeatureUnion([
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=True)),
        ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, lowercase=True,
                                  token_pattern=r"(?u)\b\w+\b")),
    ])


def _model(texts, labels):
    return make_pipeline(_features(), LogisticRegression(C=20, max_iter=3000)).fit(texts, labels)


def _best(model, text):
    probabilities = model.predict_proba([text])[0]
    index = probabilities.argmax()
    return str(model.classes_[index]), float(probabilities[index])


def _best_except(model, text, excluded):
    """Best class other than `excluded`, with its probability among the remaining classes."""
    probabilities = model.predict_proba([text])[0]
    allowed = [(p, str(label)) for p, label in zip(probabilities, model.classes_) if label != excluded]
    total = sum(p for p, _ in allowed)
    best, label = max(allowed)
    return label, float(best / total)


class Classifier:
    def __init__(self, tickets=None):
        tickets = tickets or build_tickets()
        texts = [t["text"] for t in tickets]
        latin = [t for t in tickets if t["script"] == "latin"]
        self.language = _model([t["text"] for t in latin], [t["language"] for t in latin])
        self.category = _model(texts, [t["category"] for t in tickets])
        self.urgency = _model(texts, [t["urgency"] for t in tickets])

    def _latin_language(self, text):
        words = WORD.findall(text.lower())
        hindi = sum(w in HINDI_WORDS for w in words)
        bangla = sum(w in BANGLA_WORDS for w in words)
        if hindi != bangla:
            # Word lists are clear evidence; the model only breaks ties.
            return ("hinglish" if hindi > bangla else "banglish"), 0.9
        language, confidence = _best(self.language, text)
        return language, confidence

    def classify(self, text):
        script = detect_script(text)
        if script == "latin":
            language, language_confidence = self._latin_language(text)
        else:
            language = {"devanagari": "hi", "bengali": "bn"}[script]
            language_confidence = 1.0
        if SECURITY_WORDS.search(text):
            category, category_confidence = "security", 1.0
            urgency, urgency_confidence = "urgent", 1.0
        else:
            category, category_confidence = _best(self.category, text)
            if category == "security":
                # Urgent means security incident in this helpdesk, and the reverse.
                urgency, urgency_confidence = "urgent", category_confidence
            else:
                urgency, urgency_confidence = _best_except(self.urgency, text, "urgent")
        return {"script": script, "language": language,
                "language_confidence": language_confidence,
                "category": category, "category_confidence": category_confidence,
                "urgency": urgency, "urgency_confidence": urgency_confidence}
