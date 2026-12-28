import re


# Require both a subject and a reported development. Keep the read-through
# conditional, especially for talks, disputed events and proposed measures.
EVENTS = [
    (r"hormuz|oil tanker", r"mine\b|attack|explosion|disrupt|blockade",
     "Reports of risks to tanker traffic put the cost of shipping oil in focus. Higher freight or insurance costs could lift what Indian refiners pay even if Brent holds steady.",
     "எண்ணெய்க் கப்பல்களின் பாதுகாப்பு குறித்த செய்திகள் வெளியாகியுள்ளன. கச்சா எண்ணெய் விலை மாறாவிட்டாலும், கப்பல் கட்டணமோ காப்பீட்டுச் செலவோ உயர்ந்தால் இந்தியச் சுத்திகரிப்பு நிறுவனங்களின் இறக்குமதிச் செலவு அதிகரிக்கலாம்.", 'എണ്ണക്കപ്പലുകളുടെ സുരക്ഷയിൽ ആശങ്കയുണ്ട്. കപ്പൽക്കൂലിയും ഇൻഷുറൻസ് ചെലവും കൂടിയാൽ ബ്രെന്റ് വില മാറാതെ തന്നെ ഇന്ത്യയുടെ ഇറക്കുമതിച്ചെലവ് ഉയരാം.'),
    (r"iran", r"talks|negotiat|ceasefire|diploma",
     "The latest reporting concerns diplomacy with Iran. For Indian oil importers, the question is whether negotiations lead to safer shipping routes.",
     "ஈரானுடனான பேச்சுவார்த்தை தொடர்பாகச் செய்திகள் வெளியாகியுள்ளன. பேச்சுவார்த்தையில் முன்னேற்றம் ஏற்பட்டால் எண்ணெய்க் கப்பல்கள் செல்லும் வழியில் உள்ள அபாயங்கள் குறையுமா என்பதே இந்திய இறக்குமதியாளர்களுக்கு முக்கியம்.", 'ഇറാനുമായുള്ള ചർച്ചകൾ എണ്ണക്കപ്പലുകളുടെ യാത്ര കൂടുതൽ സുരക്ഷിതമാക്കുമോ എന്നതാണ് ഇന്ത്യൻ ഇറക്കുമതിക്കാർക്ക് പ്രധാനം.'),
    (r"ukrain", r"strike|attack|bomb|drone|missile",
     "Reports on the war in Ukraine describe military strikes. Any disruption to Black Sea ports could affect the cost of sunflower oil imports into India.",
     "உக்ரைன் போர் தொடர்பான தாக்குதல்கள் குறித்து செய்திகள் வெளியாகியுள்ளன. கருங்கடல் துறைமுகங்களில் சரக்குப் போக்குவரத்து பாதிக்கப்பட்டால் இந்தியாவுக்கு வரும் சூரியகாந்தி எண்ணெயின் விலை உயரக்கூடும்.", 'യുക്രെയ്ൻ യുദ്ധത്തിൽ ആക്രമണങ്ങൾ റിപ്പോർട്ട് ചെയ്തു. കരിങ്കടൽ വഴിയുള്ള ഗതാഗതം തടസ്സപ്പെട്ടാൽ ഇന്ത്യയുടെ സൂര്യകാന്തി എണ്ണ ഇറക്കുമതിച്ചെലവ് ഉയരാം.'),
    (r"ukrain", r"peace|talks|ceasefire",
     "Diplomacy over Ukraine is in focus. Grain traders will be watching for changes in access to Black Sea ports.",
     "உக்ரைன் போரை முடிவுக்குக் கொண்டுவரும் முயற்சிகள் குறித்த செய்திகள் வெளியாகியுள்ளன. கருங்கடல் துறைமுகங்கள் வழியாகத் தானிய ஏற்றுமதி சீராக நடைபெறுமா என்பது அடுத்த கேள்வி.", 'യുക്രെയ്ൻ സമാധാന ചർച്ചകളുടെ പശ്ചാത്തലത്തിൽ കരിങ്കടൽ തുറമുഖങ്ങളിലെ ചരക്കുനീക്കം ധാന്യ വ്യാപാരികൾ ശ്രദ്ധിക്കും.'),
    (r"federal reserve|\bfed\b", r"rates?|inflation|monetary",
     "US monetary policy is in focus. If traders push back expectations for rate cuts, rising US yields could weigh on foreign demand for Indian shares.",
     "அமெரிக்க மத்திய வங்கியின் வட்டிக் கொள்கை கவனத்தில் உள்ளது. வட்டி குறைப்பு தள்ளிப்போகும் என்ற எதிர்பார்ப்பில் அமெரிக்கப் பத்திர மகசூல் உயர்ந்தால், இந்தியப் பங்குகளில் வெளிநாட்டு முதலீடு குறையலாம்.", 'അമേരിക്കയിൽ പലിശ കുറയുന്നത് വൈകുമെന്ന പ്രതീക്ഷയിൽ കടപ്പത്ര ആദായം ഉയർന്നാൽ ഇന്ത്യൻ ഓഹരികളിലെ വിദേശ നിക്ഷേപം കുറയാം.'),
    (r"india|indian", r"tariff|trade deal|trade agreement",
     "Trade terms involving India are in the news. The effect on exporters depends on the products covered and when any new duties take effect.",
     "இந்தியாவின் வர்த்தக நிபந்தனைகள் குறித்த செய்திகள் வெளியாகியுள்ளன. எந்தப் பொருட்களுக்கு எப்போது புதிய சுங்க வரி அமலாகும் என்பதைப் பொறுத்தே ஏற்றுமதி நிறுவனங்களின் லாபத்தில் ஏற்படும் தாக்கத்தை மதிப்பிட முடியும்.", 'ഇന്ത്യയുമായി ബന്ധപ്പെട്ട വ്യാപാര വ്യവസ്ഥകളിൽ ഏതെല്ലാം ഉൽപ്പന്നങ്ങൾക്ക് എപ്പോൾ തീരുവ മാറുന്നു എന്നതനുസരിച്ചാകും കയറ്റുമതിക്കാരുടെ ലാഭത്തെ ബാധിക്കുക.'),
    (r"crude|brent|oil prices", r"supply|output|opec|production",
     "Oil supply is in focus. A sustained rise in Brent would raise fuel costs for airlines and could squeeze margins if fares lag.",
     "கச்சா எண்ணெய் விநியோகம் குறித்த செய்திகள் வெளியாகியுள்ளன. பிரெண்ட் விலை தொடர்ந்து உயர்ந்தால் விமான நிறுவனங்களின் எரிபொருள் செலவு கூடும். அதற்கேற்ப பயணக் கட்டணத்தை உயர்த்த முடியாவிட்டால் லாபம் குறையலாம்.", 'എണ്ണവിതരണത്തിൽ അനിശ്ചിതത്വം തുടരുന്നു. ബ്രെന്റ് വില ഉയർന്നാൽ ടിക്കറ്റ് നിരക്ക് കൂട്ടാനാകാത്ത വിമാനക്കമ്പനികളുടെ ലാഭം കുറയാം.'),
]


def news_notes(items):
    notes = {}
    used = set()
    for index, (_, item) in enumerate(items):
        if not item:
            continue
        text = item[1].lower()
        for subject, event, english, tamil, mal in EVENTS:
            if subject in used or not re.search(subject, text):
                continue
            if re.search(event, text):
                notes[index] = english, tamil, mal
                used.add(subject)
                break
    return notes
