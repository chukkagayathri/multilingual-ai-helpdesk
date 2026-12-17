"""Test tickets the classifier never trains on:
- 100 fresh tickets, written differently from the training tickets;
- 25 short, messy messages with typos and no punctuation."""
import json
from pathlib import Path

URGENCY = {"billing": ["high", "normal", "high", "low"], "technical": ["high", "high", "normal", "normal"],
           "security": ["urgent"] * 4, "account": ["high", "normal", "low", "low"],
           "other": ["low", "normal", "low", "low"]}
SCRIPT = {"en": "latin", "hi": "devanagari", "bn": "bengali", "hinglish": "latin", "banglish": "latin"}

TEXTS = {
 "en": {
  "billing": ["Why was my card debited twice for the same order?", "The invoice total does not match what we agreed.", "Still waiting for my money back from the cancelled order.", "Please share a copy of the bill for November."],
  "technical": ["Our portal stopped opening since this morning.", "The mobile app freezes on the login screen.", "Attachments fail to upload on the support page.", "Pages take forever to load for everyone here."],
  "security": ["Someone has taken over my account and changed my password.", "All our documents are encrypted and a ransom note is asking for bitcoin.", "I entered my bank details on a fake website sent by email.", "Our customer database seems to be exposed on the internet."],
  "account": ["I am unable to sign in even with the correct password.", "Please reset my password, I have forgotten it.", "Need to update the phone number on my profile.", "Add my colleague as a new user on our account."],
  "other": ["What time does your helpdesk open on Saturdays?", "Could you send a price quote for a new website?", "I would like to share some feedback about your team.", "Do you run training sessions for beginners?"]},
 "hi": {
  "billing": ["एक ही ऑर्डर के लिए मेरे कार्ड से दो बार पैसे क्यों कटे?", "बिल की कुल रकम तय रकम से अलग है।", "रद्द किए गए ऑर्डर का पैसा अभी तक वापस नहीं आया।", "कृपया नवंबर के बिल की कॉपी भेजिए।"],
  "technical": ["आज सुबह से हमारा पोर्टल नहीं खुल रहा।", "लॉगिन स्क्रीन पर मोबाइल ऐप अटक जाता है।", "सपोर्ट पेज पर अटैचमेंट अपलोड नहीं हो रहे।", "यहाँ सबके लिए पेज बहुत देर से खुल रहे हैं।"],
  "security": ["किसी ने मेरा अकाउंट अपने कब्जे में लेकर पासवर्ड बदल दिया है।", "हमारे सारे दस्तावेज़ एन्क्रिप्ट हो गए हैं और फिरौती माँगी जा रही है।", "ईमेल में आई नकली वेबसाइट पर मैंने बैंक की जानकारी भर दी।", "लगता है हमारा ग्राहक डेटाबेस इंटरनेट पर खुला पड़ा है।"],
  "account": ["सही पासवर्ड डालने पर भी मैं साइन इन नहीं कर पा रहा।", "मेरा पासवर्ड रीसेट कर दीजिए, मैं भूल गया हूँ।", "प्रोफाइल में अपना फोन नंबर बदलना है।", "हमारे अकाउंट में मेरे सहकर्मी को नया यूज़र बना दीजिए।"],
  "other": ["शनिवार को आपका हेल्पडेस्क कितने बजे खुलता है?", "नई वेबसाइट के लिए कीमत का अनुमान भेज सकते हैं?", "मैं आपकी टीम के बारे में अपनी राय देना चाहता हूँ।", "क्या आप शुरुआती लोगों के लिए प्रशिक्षण कराते हैं?"]},
 "bn": {
  "billing": ["একই অর্ডারের জন্য আমার কার্ড থেকে দুবার টাকা কাটল কেন?", "ইনভয়েসের মোট অঙ্ক ঠিক করা অঙ্কের সঙ্গে মিলছে না।", "বাতিল অর্ডারের টাকা এখনও ফেরত আসেনি।", "নভেম্বর মাসের বিলের একটা কপি পাঠান।"],
  "technical": ["আজ সকাল থেকে আমাদের পোর্টাল খুলছে না।", "লগইন স্ক্রিনে মোবাইল অ্যাপ আটকে যাচ্ছে।", "সাপোর্ট পেজে ফাইল আপলোড করা যাচ্ছে না।", "এখানে সবার জন্য পেজ খুলতে অনেক সময় লাগছে।"],
  "security": ["কেউ আমার অ্যাকাউন্ট দখল করে পাসওয়ার্ড বদলে দিয়েছে।", "আমাদের সব নথি এনক্রিপ্ট হয়ে গেছে আর মুক্তিপণ চাওয়া হচ্ছে।", "ইমেলে আসা ভুয়ো ওয়েবসাইটে আমি ব্যাংকের তথ্য দিয়ে ফেলেছি।", "মনে হচ্ছে আমাদের গ্রাহকদের ডেটাবেস ইন্টারনেটে খোলা পড়ে আছে।"],
  "account": ["সঠিক পাসওয়ার্ড দিয়েও আমি সাইন ইন করতে পারছি না।", "আমার পাসওয়ার্ড রিসেট করে দিন, আমি ভুলে গেছি।", "প্রোফাইলে আমার ফোন নম্বর বদলাতে হবে।", "আমাদের অ্যাকাউন্টে আমার সহকর্মীকে নতুন ইউজার হিসেবে যোগ করুন।"],
  "other": ["শনিবার আপনাদের হেল্পডেস্ক কটায় খোলে?", "নতুন ওয়েবসাইটের জন্য দামের একটা হিসাব পাঠাতে পারবেন?", "আপনাদের টিম সম্পর্কে আমি কিছু মতামত জানাতে চাই।", "আপনারা কি নতুনদের জন্য প্রশিক্ষণ করান?"]},
 "hinglish": {
  "billing": ["Ek hi order ke liye mere card se do baar paisa kyun kata?", "Invoice ka total tay hui rakam se alag hai.", "Cancel kiye order ka paisa abhi tak wapas nahi aaya.", "Please November ke bill ki copy bhej dijiye."],
  "technical": ["Aaj subah se hamara portal khul hi nahi raha.", "Login screen par mobile app atak jata hai.", "Support page par attachment upload nahi ho rahe.", "Yahan sabke liye pages bahut der se khul rahe hain."],
  "security": ["Kisi ne mera account apne kabze mein lekar password badal diya hai.", "Hamare saare documents encrypt ho gaye hain aur ransom maanga ja raha hai.", "Email mein aayi fake website par maine bank ki details bhar di.", "Lagta hai hamara customer database internet par khula pada hai."],
  "account": ["Sahi password dalne par bhi main sign in nahi kar pa raha.", "Mera password reset kar dijiye, main bhool gaya hoon.", "Profile mein apna phone number badalna hai.", "Hamare account mein mere colleague ko naya user bana dijiye."],
  "other": ["Saturday ko aapka helpdesk kitne baje khulta hai?", "Nayi website ke liye price ka estimate bhej sakte hain?", "Main aapki team ke baare mein apni raay dena chahta hoon.", "Kya aap beginners ke liye training karate hain?"]},
 "banglish": {
  "billing": ["Ekoi order er jonno amar card theke dubar taka kata holo keno?", "Invoice er total thik kora amount er sathe mil-che na.", "Cancel kora order er taka ekhono ferot ashe ni.", "Please November mashe r bill er ekta copy pathan."],
  "technical": ["Aj sokal theke amader portal khulche na.", "Login screen e mobile app atke jacche.", "Support page e attachment upload kora jacche na.", "Ekhane sobar jonno page khulte onek somoy lagche."],
  "security": ["Keu amar account dokhol kore password bodle diyeche.", "Amader sob document encrypt hoye geche ar ransom chaowa hocche.", "Email e aasha fake website e ami bank er tothyo diye felechi.", "Mone hocche amader customer database internet e khola pore ache."],
  "account": ["Thik password diyeo ami sign in korte parchi na.", "Amar password reset kore din, ami bhule gechi.", "Profile e amar phone number bodlate hobe.", "Amader account e amar colleague ke notun user hisebe add korun."],
  "other": ["Shonibar apnader helpdesk kota-y khole?", "Notun website er jonno daamer ekta estimate pathate parben?", "Apnader team niye ami kichu motamot janate chai.", "Apnara ki notun der jonno training koren?"]},
}


# (text, language, category, urgency): short, lower case, misspelt, as real customers write.
MESSY = [
    ("my acount got hacked pls help urgent", "en", "security", "urgent"),
    ("i cant login its saying locked", "en", "account", "high"),
    ("payment failed but money gone", "en", "billing", "high"),
    ("server not working since morning", "en", "technical", "high"),
    ("do u have any internship openings", "en", "other", "low"),
    ("mera account hack hogaya help karo", "hinglish", "security", "urgent"),
    ("paisa kat gya par order nahi aya", "hinglish", "billing", "high"),
    ("login nhi ho rha password galat bol raha", "hinglish", "account", "high"),
    ("app chal nahi rahi hai", "hinglish", "technical", "normal"),
    ("aapke office ka address kya hai", "hinglish", "other", "low"),
    ("amar account hack hoye gechhe", "banglish", "security", "urgent"),
    ("taka kete nilo kintu service pai ni", "banglish", "billing", "high"),
    ("login hocche na keno", "banglish", "account", "high"),
    ("website ta khulche na", "banglish", "technical", "high"),
    ("apnader address ta ki", "banglish", "other", "low"),
    ("मेरा खाता हैक हो गया", "hi", "security", "urgent"),
    ("पैसे कट गए पर ऑर्डर नहीं मिला", "hi", "billing", "high"),
    ("लॉगिन नहीं हो रहा", "hi", "account", "high"),
    ("ऐप नहीं चल रहा है", "hi", "technical", "normal"),
    ("आपका पता क्या है", "hi", "other", "low"),
    ("আমার একাউন্ট হ্যাক হয়েছে", "bn", "security", "urgent"),
    ("টাকা কেটে নিয়েছে কিন্তু অর্ডার পাইনি", "bn", "billing", "high"),
    ("লগইন হচ্ছে না", "bn", "account", "high"),
    ("অ্যাপ কাজ করছে না", "bn", "technical", "normal"),
    ("আপনাদের ঠিকানা কী", "bn", "other", "low"),
]


def build_messy():
    return [{"text": text, "language": language, "script": SCRIPT[language], "category": category,
             "urgency": urgency} for text, language, category, urgency in MESSY]


def build_holdout():
    return [{"text": text, "language": language, "script": SCRIPT[language], "category": category,
             "urgency": URGENCY[category][i]}
            for language, categories in TEXTS.items()
            for category, texts in categories.items() for i, text in enumerate(texts)]


if __name__ == "__main__":
    folder = Path(__file__).parent / "data"
    for name, items in (("holdout_tickets.json", build_holdout()), ("messy_tickets.json", build_messy())):
        (folder / name).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Wrote {len(items)} test tickets to data/{name}")
