"""Every sentence shown to the user. The model writes none of them: a message is always one of
these, filled with a catalogue name or the user's own words.

The Hindi and Hinglish questions only translate the catalogue. The English wording counts, and the
app shows both.
"""

from enum import StrEnum

from app.schemas.extraction import Language


class Text(StrEnum):
    SAID_BOTH = "said_both"
    SAID_BOTH_FACT = "said_both_fact"
    CONFIRMED_HAVE = "confirmed_have"
    CONFIRMED_FACT = "confirmed_fact"
    GOAL_HELD = "goal_held"
    DOES_NOT_FIT = "does_not_fit"
    UNCLEAR = "unclear"
    UNCLEAR_OPEN = "unclear_open"
    UNSURE = "unsure"
    NO_EXCERPT = "no_excerpt"
    NUMBER_DIFFERS = "number_differs"


_MESSAGES: dict[Text, tuple[str, str, str]] = {  # English, Hindi, Hinglish
    Text.SAID_BOTH: (
        "Your description says that you have this and that you do not: {name}. Which is right?",
        "आपके विवरण में दोनों बातें हैं: यह आपके पास है और नहीं भी है: {name}। सही क्या है?",
        "Aapne dono baatein likhi hain: yeh aapke paas hai aur nahi bhi hai: {name}. Sahi kya hai?",
    ),
    Text.SAID_BOTH_FACT: (
        "Your description gives two different answers to: {name}",
        "आपके विवरण में इस सवाल के दो अलग जवाब हैं: {name}",
        "Aapke description mein is sawaal ke do alag jawab hain: {name}",
    ),
    Text.CONFIRMED_HAVE: (
        "You ticked that you have this, but your description says otherwise: {name}",
        "आपने चुना था कि यह आपके पास है, लेकिन विवरण कुछ और कहता है: {name}",
        "Aapne chuna tha ki yeh aapke paas hai, lekin description kuch aur kehta hai: {name}",
    ),
    Text.CONFIRMED_FACT: (
        "Your description differs from the answer you gave before: {name}",
        "आपका विवरण आपके पहले दिए जवाब से अलग है: {name}",
        "Aapka description aapke pehle diye jawab se alag hai: {name}",
    ),
    Text.GOAL_HELD: (
        "You want to recover this, but it also counts as something you have: {name}. Do you still "
        "have it?",
        "आप इसे वापस पाना चाहते हैं, लेकिन यह आपके पास मौजूद चीज़ों में भी है: {name}। क्या यह अब भी आपके पास है?",
        "Aap ise wapas paana chahte hain, lekin yeh aapke paas wali cheezon mein bhi hai: {name}. "
        "Kya yeh ab bhi aapke paas hai?",
    ),
    Text.DOES_NOT_FIT: (
        "You mentioned this: {item}. That does not fit the answer “no” to: {name}",
        "आपने इसका ज़िक्र किया: {item}। यह इस सवाल के जवाब “नहीं” से मेल नहीं खाता: {name}",
        "Aapne iska zikr kiya: {item}. Yeh is sawaal ke jawab “nahi” se match nahi karta: {name}",
    ),
    Text.UNCLEAR: (
        "This can mean more than one thing. Which of these do you have?",
        "इसका मतलब एक से ज़्यादा हो सकता है। इनमें से आपके पास क्या है?",
        "Iska matlab ek se zyada ho sakta hai. Inmein se aapke paas kya hai?",
    ),
    Text.UNCLEAR_OPEN: (
        "This does not say which documents you mean. Please add them below.",
        "इससे पता नहीं चलता कि कौन से दस्तावेज़। कृपया उन्हें नीचे जोड़ें।",
        "Isse pata nahi chalta ki kaun se documents. Please unhe neeche add karein.",
    ),
    Text.UNSURE: (
        "You were not sure about this: {name}",
        "आपको इसके बारे में पक्का पता नहीं था: {name}",
        "Aap iske baare mein sure nahi the: {name}",
    ),
    Text.NO_EXCERPT: (
        "The AI suggested this, but we could not find it in your description: {name}",
        "एआई ने यह सुझाया, लेकिन आपके विवरण में यह नहीं मिला: {name}",
        "AI ne yeh suggest kiya, lekin aapke description mein yeh nahi mila: {name}",
    ),
    Text.NUMBER_DIFFERS: (
        "The number was not clear. Please answer it yourself: {name}",
        "संख्या साफ़ नहीं थी। कृपया खुद जवाब दें: {name}",
        "Number clear nahi tha. Please khud jawab dein: {name}",
    ),
}
_COLUMN = {Language.ENGLISH: 0, Language.HINDI: 1, Language.HINGLISH: 2, Language.OTHER: 0}

_QUESTIONS: dict[str, tuple[str, str]] = {  # Hindi, Hinglish
    "AGE_YEARS": ("पूरे हुए सालों में उम्र कितनी है?", "Age kitni hai (poore saal)?"),
    "ENROLLED_FOR_AADHAAR": (
        "क्या इस व्यक्ति ने कभी आधार के लिए नामांकन कराया है?",
        "Kya is vyakti ne kabhi Aadhaar ke liye enrol kiya hai?",
    ),
    "AADHAAR_ADDRESS_GETS_POST": (
        "क्या आपको आधार में लिखे पते पर डाक मिल सकती है?",
        "Kya aapko Aadhaar mein likhe address par post mil sakti hai?",
    ),
    "BIRTH_REGISTERED": (
        "क्या जन्म का पंजीकरण हुआ था?",
        "Kya janm ka registration hua tha?",
    ),
    "BORN_IN_NDMC_AREA": (
        "क्या जन्म नई दिल्ली नगरपालिका परिषद (NDMC) के इलाके में हुआ था?",
        "Kya janm New Delhi Municipal Council (NDMC) ke area mein hua tha?",
    ),
    "PAN_FROM_PROTEAN": (
        "क्या पैन का सबसे नया आवेदन Protean (NSDL) या आयकर ई-फाइलिंग पोर्टल से किया गया था?",
        "Kya PAN ki latest application Protean (NSDL) ya income tax e-Filing portal se hui thi?",
    ),
    "PAN_FROM_UTIITSL": (
        "क्या पैन UTIITSL से या इंस्टेंट ई-पैन के रूप में जारी हुआ था?",
        "Kya PAN UTIITSL se ya Instant e-PAN ke roop mein jaari hua tha?",
    ),
    "HAS_PAN": (
        "क्या इस व्यक्ति को कभी पैन मिला है?",
        "Kya is vyakti ko kabhi PAN mila hai?",
    ),
    "REGISTERED_VOTER": (
        "क्या इस व्यक्ति का नाम मतदाता सूची में है?",
        "Kya is vyakti ka naam voter list mein hai?",
    ),
    "HAS_DELHI_RATION_CARD": (
        "क्या परिवार का नाम पहले से दिल्ली के राशन कार्ड में है?",
        "Kya parivaar ka naam pehle se Delhi ke ration card mein hai?",
    ),
    "HAS_DELHI_LICENCE": (
        "क्या ड्राइविंग लाइसेंस दिल्ली में जारी हुआ था?",
        "Kya driving licence Delhi mein jaari hua tha?",
    ),
    "HAS_TRANSPORT_LICENCE": (
        "क्या लाइसेंस परिवहन (कमर्शियल) वाहनों के लिए भी है?",
        "Kya licence transport (commercial) vehicles ke liye bhi hai?",
    ),
    "DOCUMENTS_STOLEN": (
        "क्या दस्तावेज़ चोरी हुए थे?",
        "Kya documents chori hue the?",
    ),
    "LOST_IN_DELHI": (
        "क्या दस्तावेज़ दिल्ली में खोए या चोरी हुए थे?",
        "Kya documents Delhi mein khoye ya chori hue the?",
    ),
    "HAS_SBI_ACCOUNT": (
        "क्या खाता भारतीय स्टेट बैंक (SBI) में है?",
        "Kya account State Bank of India (SBI) mein hai?",
    ),
    "CBSE_CERTIFICATE": (
        "क्या प्रमाणपत्र CBSE ने जारी किया था?",
        "Kya certificate CBSE ne jaari kiya tha?",
    ),
    "HOME_DAMAGED_BY_DISASTER": (
        "क्या आपके घर को आग या प्राकृतिक आपदा से नुकसान हुआ?",
        "Kya aapke ghar ko aag ya natural disaster se nuksaan hua?",
    ),
    "EX_BIRTH_REGISTERED": (
        "क्या आपका जन्म Examplia में पंजीकृत हुआ था?",
        "Kya aapka janm Examplia mein register hua tha?",
    ),
    "EX_AGE_YEARS": ("पूरे हुए सालों में उम्र कितनी है?", "Age kitni hai (poore saal)?"),
}


def message(text: Text, language: Language, **values: str) -> str:
    return _MESSAGES[text][_COLUMN[language]].format(**values)


def translated_question(fact: str, language: Language) -> str | None:
    if language not in (Language.HINDI, Language.HINGLISH) or fact not in _QUESTIONS:
        return None
    return _QUESTIONS[fact][_COLUMN[language] - 1]


def translated_facts() -> set[str]:
    return set(_QUESTIONS)
