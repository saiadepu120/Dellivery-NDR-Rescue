"""Every word the customer can receive. Fixed templates mean no invented promises."""
from datetime import date

LANGS = ("en", "hinglish", "hi", "ta")

T = {
    "greet": {
        "en": "Hi {name}, this is the delivery assistant for your {brand} order ({awb}).",
        "hinglish": "Namaste {name}, main aapke {brand} order ({awb}) ka delivery assistant hoon.",
        "hi": "नमस्ते {name}, मैं आपके {brand} ऑर्डर ({awb}) का डिलीवरी सहायक हूँ।",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டருக்கான ({awb}) டெலிவரி உதவியாளர் நான்."},
    "greet_formal": {
        "en": "Dear {name}, we are writing about your {brand} order ({awb}).",
        "hinglish": "Aadarniya {name} ji, yeh aapke {brand} order ({awb}) ke baare mein hai.",
        "hi": "आदरणीय {name} जी, यह आपके {brand} ऑर्डर ({awb}) के बारे में है।",
        "ta": "மதிப்பிற்குரிய {name}, உங்கள் {brand} ஆர்டர் ({awb}) பற்றி தொடர்பு கொள்கிறோம்."},
    "open_CUSTOMER_NOT_REACHABLE": {
        "en": "Our courier could not reach you today. When should we try again? Tell me the day and morning, afternoon or evening. Reply STOP to opt out.",
        "hinglish": "Aaj courier aap tak nahi pahunch paya. Dobara kab aayein? Din aur subah, dopahar ya shaam batayein. Message band karne ke liye STOP likhein.",
        "hi": "आज कूरियर आप तक नहीं पहुँच पाया। दोबारा कब आएँ? दिन और सुबह, दोपहर या शाम बताइए। संदेश बंद करने के लिए STOP लिखें।",
        "ta": "இன்று கூரியர் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. மீண்டும் எப்போது வர வேண்டும்? நாளையும் காலை, மதியம் அல்லது மாலையையும் சொல்லுங்கள். செய்திகளை நிறுத்த STOP என அனுப்பவும்."},
    "open_ADDRESS_ISSUE": {
        "en": "Our courier could not find your address. Please send the house number and area, a landmark and the 6-digit pincode. Reply STOP to opt out.",
        "hinglish": "Courier ko aapka address nahi mila. Ghar number aur area, ek landmark aur 6 digit pincode bhejein. Message band karne ke liye STOP likhein.",
        "hi": "कूरियर को आपका पता नहीं मिला। कृपया मकान नंबर और इलाका, एक पहचान स्थल और 6 अंकों का पिनकोड भेजें। संदेश बंद करने के लिए STOP लिखें।",
        "ta": "கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை. வீட்டு எண் மற்றும் பகுதி, ஒரு அடையாள இடம், 6 இலக்க பின்கோடு அனுப்புங்கள். செய்திகளை நிறுத்த STOP என அனுப்பவும்."},
    "open_COD_NOT_READY": {
        "en": "Delivery failed because cash was not ready. You can pay online now, or tell me a day and time for another attempt. Reply STOP to opt out.",
        "hinglish": "Cash ready na hone se delivery nahi ho payi. Aap online pay kar sakte hain, ya dobara delivery ka din aur time batayein. Message band karne ke liye STOP likhein.",
        "hi": "नकद तैयार न होने से डिलीवरी नहीं हो पाई। आप ऑनलाइन भुगतान कर सकते हैं, या दोबारा डिलीवरी का दिन और समय बताइए। संदेश बंद करने के लिए STOP लिखें।",
        "ta": "பணம் தயாராக இல்லாததால் டெலிவரி நடக்கவில்லை. ஆன்லைனில் செலுத்தலாம், அல்லது மீண்டும் வர வேண்டிய நாளையும் நேரத்தையும் சொல்லுங்கள். செய்திகளை நிறுத்த STOP என அனுப்பவும்."},
    "open_CUSTOMER_REFUSED": {
        "en": "The delivery was marked as refused. Do you still want the parcel? If yes, tell me when to come. If not, say cancel. Reply STOP to opt out.",
        "hinglish": "Delivery refused mark hui hai. Kya aapko parcel chahiye? Haan to kab aayein batayein, nahi to cancel likhein. Message band karne ke liye STOP likhein.",
        "hi": "डिलीवरी अस्वीकार दर्ज हुई है। क्या आपको पार्सल चाहिए? हाँ तो कब आएँ बताइए, नहीं तो रद्द लिखें। संदेश बंद करने के लिए STOP लिखें।",
        "ta": "டெலிவரி நிராகரிக்கப்பட்டதாக பதிவாகியுள்ளது. பார்சல் இன்னும் வேண்டுமா? வேண்டுமெனில் எப்போது வர வேண்டும் என சொல்லுங்கள், இல்லையெனில் ரத்து என அனுப்புங்கள். செய்திகளை நிறுத்த STOP என அனுப்பவும்."},
    "open_FUTURE_DELIVERY_REQUESTED": {
        "en": "You asked for delivery later. Which day and time suits you: morning, afternoon or evening? Reply STOP to opt out.",
        "hinglish": "Aapne baad mein delivery maangi thi. Kaunsa din aur time theek rahega: subah, dopahar ya shaam? Message band karne ke liye STOP likhein.",
        "hi": "आपने बाद में डिलीवरी माँगी थी। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम? संदेश बंद करने के लिए STOP लिखें।",
        "ta": "பின்னர் டெலிவரி கேட்டிருந்தீர்கள். எந்த நாள், எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை? செய்திகளை நிறுத்த STOP என அனுப்பவும்."},
    "ask_day": {
        "en": "Which day? You can choose: {options}.", "hinglish": "Kaunsa din? Options: {options}.",
        "hi": "कौन सा दिन? विकल्प: {options}।", "ta": "எந்த நாள்? தேர்வுகள்: {options}."},
    "ask_slot": {
        "en": "What time on {date}: morning, afternoon or evening?",
        "hinglish": "{date} ko kis time: subah, dopahar ya shaam?",
        "hi": "{date} को किस समय: सुबह, दोपहर या शाम?", "ta": "{date} அன்று எந்த நேரம்: காலை, மதியம் அல்லது மாலை?"},
    "bad_date": {
        "en": "Sorry, that day or time is not available (no Sundays, up to 3 days ahead). Please choose: {options}.",
        "hinglish": "Maaf kijiye, woh din ya time available nahi hai (Sunday nahi, 3 din tak). Inmein se chunein: {options}.",
        "hi": "क्षमा करें, वह दिन या समय उपलब्ध नहीं है (रविवार नहीं, 3 दिन तक)। इनमें से चुनें: {options}।",
        "ta": "மன்னிக்கவும், அந்த நாள் அல்லது நேரம் கிடைக்காது (ஞாயிறு இல்லை, 3 நாட்களுக்குள்). தேர்ந்தெடுக்கவும்: {options}."},
    "confirm_reattempt": {
        "en": "Deliver on {date}, {slot}. Is that correct? (Yes / No)",
        "hinglish": "{date}, {slot} ko delivery. Sahi hai? (Haan / Nahi)",
        "hi": "{date}, {slot} को डिलीवरी। सही है? (हाँ / नहीं)", "ta": "{date}, {slot} டெலிவரி. சரியா? (ஆம் / இல்லை)"},
    "confirm_address": {
        "en": "New address: {address}. Is that correct? (Yes / No)",
        "hinglish": "Naya address: {address}. Sahi hai? (Haan / Nahi)",
        "hi": "नया पता: {address}। सही है? (हाँ / नहीं)", "ta": "புதிய முகவரி: {address}. சரியா? (ஆம் / இல்லை)"},
    "confirm_prepaid": {
        "en": "Switch this order to online payment? A payment link will be sent to you. (Yes / No)",
        "hinglish": "Is order ko online payment mein badal dein? Payment link aapko bheja jayega. (Haan / Nahi)",
        "hi": "क्या इस ऑर्डर को ऑनलाइन भुगतान में बदल दें? भुगतान लिंक आपको भेजा जाएगा। (हाँ / नहीं)",
        "ta": "இந்த ஆர்டரை ஆன்லைன் கட்டணமாக மாற்றலாமா? கட்டண இணைப்பு அனுப்பப்படும். (ஆம் / இல்லை)"},
    "confirm_rto": {
        "en": "I will cancel this delivery and return the parcel. Is that correct? (Yes / No) If someone at home ordered it, reply No.",
        "hinglish": "Main yeh delivery cancel karke parcel wapas bhej doon? (Haan / Nahi) Agar ghar mein kisi ne order kiya ho to Nahi likhein.",
        "hi": "क्या मैं यह डिलीवरी रद्द करके पार्सल वापस भेज दूँ? (हाँ / नहीं) अगर घर में किसी ने ऑर्डर किया हो तो नहीं लिखें।",
        "ta": "இந்த டெலிவரியை ரத்து செய்து பார்சலைத் திருப்பி அனுப்பலாமா? (ஆம் / இல்லை) வீட்டில் யாராவது ஆர்டர் செய்திருந்தால் இல்லை என அனுப்புங்கள்."},
    "done_reattempt": {
        "en": "Done. Your re-attempt is booked. Thank you!", "hinglish": "Ho gaya. Aapki delivery dobara book ho gayi hai. Dhanyavaad!",
        "hi": "हो गया। आपकी दोबारा डिलीवरी बुक हो गई है। धन्यवाद!", "ta": "முடிந்தது. மீண்டும் டெலிவரி பதிவு செய்யப்பட்டது. நன்றி!"},
    "done_address": {
        "en": "Done. Your address is updated. Thank you!", "hinglish": "Ho gaya. Aapka address update ho gaya hai. Dhanyavaad!",
        "hi": "हो गया। आपका पता अपडेट हो गया है। धन्यवाद!", "ta": "முடிந்தது. உங்கள் முகவரி புதுப்பிக்கப்பட்டது. நன்றி!"},
    "done_prepaid": {
        "en": "Done. Your order is now prepaid. Please use the payment link sent to you. Thank you!",
        "hinglish": "Ho gaya. Order ab prepaid hai. Bheje gaye payment link se pay karein. Dhanyavaad!",
        "hi": "हो गया। ऑर्डर अब प्रीपेड है। भेजे गए भुगतान लिंक से भुगतान करें। धन्यवाद!",
        "ta": "முடிந்தது. ஆர்டர் இப்போது ப்ரீபெய்ட். அனுப்பப்பட்ட இணைப்பில் கட்டணம் செலுத்துங்கள். நன்றி!"},
    "done_rto": {
        "en": "Done. The parcel will be returned. Thank you.", "hinglish": "Theek hai. Parcel wapas bhej diya jayega. Dhanyavaad.",
        "hi": "ठीक है। पार्सल वापस भेज दिया जाएगा। धन्यवाद।", "ta": "சரி. பார்சல் திருப்பி அனுப்பப்படும். நன்றி."},
    "pending": {
        "en": "I have noted this. Our system is slow right now; it will be updated and you do not need to send it again.",
        "hinglish": "Maine note kar liya hai. System abhi slow hai; update ho jayega, dobara bhejne ki zaroorat nahi.",
        "hi": "मैंने नोट कर लिया है। सिस्टम अभी धीमा है; अपडेट हो जाएगा, दोबारा भेजने की ज़रूरत नहीं।",
        "ta": "குறித்துக்கொண்டேன். கணினி இப்போது மெதுவாக உள்ளது; புதுப்பிக்கப்படும், மீண்டும் அனுப்ப வேண்டாம்."},
    "ask_address": {
        "en": "Please send the house number and area, a landmark and the 6-digit pincode.",
        "hinglish": "Ghar number aur area, landmark aur 6 digit pincode bhejein.",
        "hi": "कृपया मकान नंबर और इलाका, पहचान स्थल और 6 अंकों का पिनकोड भेजें।",
        "ta": "வீட்டு எண், பகுதி, அடையாள இடம் மற்றும் 6 இலக்க பின்கோடு அனுப்புங்கள்."},
    "ask_house": {
        "en": "Please send your house or flat number with the street or area.",
        "hinglish": "Apna ghar ya flat number aur gali/area bhejein.",
        "hi": "अपना मकान या फ्लैट नंबर और गली/इलाका भेजें।", "ta": "உங்கள் வீட்டு எண் மற்றும் தெரு/பகுதியை அனுப்புங்கள்."},
    "ask_landmark": {
        "en": "Please share a nearby landmark.", "hinglish": "Paas ka koi landmark batayein.",
        "hi": "पास की कोई पहचान वाली जगह बताइए।", "ta": "அருகிலுள்ள அடையாள இடத்தைச் சொல்லுங்கள்."},
    "ask_pincode": {
        "en": "Please send your 6-digit pincode.", "hinglish": "Apna 6 digit pincode bhejein.",
        "hi": "अपना 6 अंकों का पिनकोड भेजें।", "ta": "உங்கள் 6 இலக்க பின்கோடை அனுப்புங்கள்."},
    "bad_pincode": {
        "en": "That pincode is not valid or we do not deliver there. Please check and send the 6-digit pincode.",
        "hinglish": "Yeh pincode sahi nahi hai ya wahan delivery nahi hoti. 6 digit pincode dobara bhejein.",
        "hi": "यह पिनकोड सही नहीं है या वहाँ डिलीवरी नहीं होती। कृपया 6 अंकों का पिनकोड दोबारा भेजें।",
        "ta": "இந்த பின்கோடு தவறு அல்லது அங்கு டெலிவரி இல்லை. 6 இலக்க பின்கோடை மீண்டும் அனுப்புங்கள்."},
    "no_promise": {
        "en": "I am not able to offer any discount or refund. I can book another delivery attempt, or return the parcel. What would you like?",
        "hinglish": "Main koi discount ya refund nahi de sakta. Main dobara delivery book kar sakta hoon, ya parcel wapas bhej sakta hoon. Aap kya chahenge?",
        "hi": "मैं कोई छूट या रिफंड नहीं दे सकता। मैं दोबारा डिलीवरी बुक कर सकता हूँ, या पार्सल वापस भेज सकता हूँ। आप क्या चाहेंगे?",
        "ta": "தள்ளுபடி அல்லது பணத்திருப்பம் வழங்க முடியாது. மீண்டும் டெலிவரி பதிவு செய்யலாம், அல்லது பார்சலைத் திருப்பி அனுப்பலாம். என்ன வேண்டும்?"},
    "redirect": {
        "en": "I can only help with this delivery. When should we deliver your parcel?",
        "hinglish": "Main sirf is delivery mein madad kar sakta hoon. Parcel kab deliver karein?",
        "hi": "मैं केवल इस डिलीवरी में मदद कर सकता हूँ। पार्सल कब पहुँचाएँ?",
        "ta": "இந்த டெலிவரியில் மட்டுமே உதவ முடியும். பார்சலை எப்போது கொண்டு வர வேண்டும்?"},
    "close_abuse": {
        "en": "Sorry for the trouble. I will not push further. Our team can help you if you wish. Thank you.",
        "hinglish": "Pareshani ke liye maafi. Main aur message nahi karunga. Zaroorat ho to hamari team madad karegi. Dhanyavaad.",
        "hi": "असुविधा के लिए क्षमा करें। मैं आगे ज़ोर नहीं दूँगा। ज़रूरत हो तो हमारी टीम मदद करेगी। धन्यवाद।",
        "ta": "சிரமத்திற்கு மன்னிக்கவும். மேலும் வற்புறுத்த மாட்டேன். தேவையெனில் எங்கள் குழு உதவும். நன்றி."},
    "opted_out": {
        "en": "You have been opted out. We will not message you again.",
        "hinglish": "Aapko opt-out kar diya gaya hai. Ab hum message nahi karenge.",
        "hi": "आपको सूची से हटा दिया गया है। अब हम संदेश नहीं भेजेंगे।",
        "ta": "நீங்கள் விலக்கப்பட்டீர்கள். இனி செய்தி அனுப்ப மாட்டோம்."},
    "unclear": {
        "en": "Sorry, I did not understand. Tell me a day and time, send a corrected address, or say cancel.",
        "hinglish": "Maaf kijiye, samajh nahi aaya. Din aur time batayein, sahi address bhejein, ya cancel likhein.",
        "hi": "क्षमा करें, समझ नहीं आया। दिन और समय बताइए, सही पता भेजें, या रद्द लिखें।",
        "ta": "மன்னிக்கவும், புரியவில்லை. நாள் மற்றும் நேரம் சொல்லுங்கள், சரியான முகவரி அனுப்புங்கள், அல்லது ரத்து என அனுப்புங்கள்."},
    "handoff": {
        "en": "I am passing this to our team. They will help you here.",
        "hinglish": "Main yeh hamari team ko de raha hoon. Woh yahin madad karenge.",
        "hi": "मैं यह हमारी टीम को दे रहा हूँ। वे यहीं मदद करेंगे।", "ta": "இதை எங்கள் குழுவிடம் ஒப்படைக்கிறேன். அவர்கள் இங்கே உதவுவார்கள்."},
    "reminder": {
        "en": "Reminder: your {brand} parcel is still waiting. Tell me when to deliver, or reply STOP.",
        "hinglish": "Reminder: aapka {brand} parcel abhi ruka hai. Kab deliver karein batayein, ya STOP likhein.",
        "hi": "याद दिला दें: आपका {brand} पार्सल अभी रुका है। कब पहुँचाएँ बताइए, या STOP लिखें।",
        "ta": "நினைவூட்டல்: உங்கள் {brand} பார்சல் காத்திருக்கிறது. எப்போது கொண்டு வர வேண்டும் என சொல்லுங்கள், அல்லது STOP அனுப்புங்கள்."},
}

SLOT_NAMES = {"en": ("morning", "afternoon", "evening"), "hinglish": ("subah", "dopahar", "shaam"),
              "hi": ("सुबह", "दोपहर", "शाम"), "ta": ("காலை", "மதியம்", "மாலை")}
DAY_NAMES = {"en": "Mon Tue Wed Thu Fri Sat Sun".split(), "hinglish": "Mon Tue Wed Thu Fri Sat Sun".split(),
             "hi": "सोम मंगल बुध गुरु शुक्र शनि रवि".split(), "ta": "திங்கள் செவ்வாய் புதன் வியாழன் வெள்ளி சனி ஞாயிறு".split()}


def say(key: str, lang: str, **values) -> str:
    return T[key][lang if lang in LANGS else "en"].format(**values)


def fmt_date(d: date, lang: str) -> str:
    return f"{DAY_NAMES[lang][d.weekday()]} {d:%d/%m}"


def fmt_slot(slot: str, lang: str) -> str:
    return SLOT_NAMES[lang][("morning", "afternoon", "evening").index(slot)]
