function readStored(area, key) {
  try {
    return window[area].getItem(key);
  } catch {
    return null;
  }
}
function writeStored(area, key, value) {
  try {
    if (value) window[area].setItem(key, value);
    else window[area].removeItem(key);
  } catch {
    /* In-memory login remains usable when storage is blocked. */
  }
}
export let token = readStored("sessionStorage", "twiggy-token") || "";
export function saveToken(value) {
  token = value;
  writeStored("sessionStorage", "twiggy-token", value);
}
function expireSession(usedToken) {
  if (usedToken && usedToken === token) {
    saveToken("");
    window.dispatchEvent(new Event("twiggy-session-expired"));
  }
}
export async function api(path, body, method) {
  const usedToken = token;
  const response = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      Authorization: "Bearer " + token,
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body: body
      ? body instanceof FormData
        ? body
        : JSON.stringify(body)
      : undefined,
  });
  if (!response.ok) {
    if (response.status === 401 && !["login", "signup"].includes(path))
      expireSession(usedToken);
    let data = await response.json().catch(() => ({}));
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail || "Request failed"),
    );
  }
  return response.json();
}
export const tool = (name, args = {}) => api("tools/" + name, args);
export const money = (paise) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format((paise || 0) / 100);
export async function stream(path, body, onEvent, signal) {
  const usedToken = token;
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!r.ok) {
    if (r.status === 401) expireSession(usedToken);
    const problem = await r.json().catch(() => ({}));
    throw Error(
      typeof problem.detail === "string"
        ? problem.detail
        : "Connection failed. Please retry.",
    );
  }
  const reader = r.body.getReader(),
    decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      for (const line of block.split("\n"))
        if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)));
    }
  }
}
export async function speak(text) {
  const r = await fetch("/api/voice/speak", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message: text, language: getLanguage() }),
  });
  if (!r.ok) {
    const d = await r.json();
    throw Error(d.detail || "Voice unavailable");
  }
  const url = URL.createObjectURL(await r.blob());
  const audio = new Audio(url);
  audio.onended = () => URL.revokeObjectURL(url);
  audio.onerror = () => URL.revokeObjectURL(url);
  try {
    await audio.play();
  } catch (error) {
    URL.revokeObjectURL(url);
    throw Error(
      "Unable to play local speech. Check the selected system voice and try again.",
    );
  }
}

let language =
  readStored("localStorage", "twiggy-language") === "hi" ? "hi" : "en";
export const getLanguage = () => language;
export function setLanguage(value) {
  language = value === "hi" ? "hi" : "en";
  writeStored("localStorage", "twiggy-language", language);
  document.documentElement.lang = value;
}
const hindi = {
  "YOUR CITY. YOUR KIND OF FOOD.": "आपका शहर। आपकी पसंद का खाना।",
  "Restaurants near you": "आपके पास के रेस्टोरेंट",
  "← All restaurants": "← सभी रेस्टोरेंट",
  "View menu": "मेन्यू देखें",
  "Search menu": "मेन्यू खोजें",
  "Search restaurants": "रेस्टोरेंट खोजें",
  "Find a dish in this menu…": "इस मेन्यू में व्यंजन खोजें…",
  "Restaurant, cuisine or dish…": "रेस्टोरेंट, खाना या व्यंजन…",
  "Menu filtered for your diet, allergies and budget. One restaurant per order.": "आपके आहार, एलर्जी और बजट के अनुसार मेन्यू। एक ऑर्डर में एक रेस्टोरेंट।",
  "matching dishes": "उपयुक्त व्यंजन",
  "Illustration": "चित्रण",
  "including delivery": "डिलीवरी सहित",
  "From": "से",
  "Delivery": "डिलीवरी",
  "Select a supported diet": "समर्थित आहार चुनें",
  "Online": "ऑनलाइन",
  "Groq AI": "Groq एआई",
  "Ordering workflow": "ऑर्डर प्रक्रिया",
  "Server status": "सर्वर की स्थिति",
  "Read response aloud": "जवाब सुनें",
  "Good food. Thoughtful technology.": "अच्छा खाना। समझदार तकनीक।",
  "Chat and recordings are sent to Groq. Review your transcript before sending.": "चैट और रिकॉर्डिंग Groq को भेजी जाती हैं। भेजने से पहले लिखा हुआ संदेश जाँचें।",
  Discover: "खोजें",
  "Ask Genie": "Genie से पूछें",
  "My orders": "मेरे ऑर्डर",
  "Order together": "साथ ऑर्डर करें",
  Back: "वापस",
  "Sign in": "साइन इन",
  "Meet Genie": "Genie से मिलें",
  "Your thoughtful food companion": "आपका खाने का साथी",
  Local: "स्थानीय",
  "Clear chat": "चैट साफ़ करें",
  "Message Genie": "Genie को संदेश भेजें",
  "Ask for something you’ll love…": "बताएँ, क्या खाना चाहेंगे…",
  "Send message": "संदेश भेजें",
  YOU: "आप",
  GENIE: "GENIE",
  "Thinking…": "सोच रहा हूँ…",
  "Your orders": "आपके ऑर्डर",
  "Live updates, all in one place.": "सभी लाइव अपडेट एक जगह।",
  "Explore food": "खाना खोजें",
  "Start a group order": "समूह ऑर्डर शुरू करें",
  "Copy invitation link": "निमंत्रण लिंक कॉपी करें",
  "Back to personal cart": "अपने कार्ट पर वापस",
  "Your bag": "आपका कार्ट",
  "Review order": "ऑर्डर जाँचें",
  "Yes, place this order": "हाँ, यह ऑर्डर करें",
  "Cancel order": "ऑर्डर रद्द करें",
  Vegetarian: "शाकाहारी",
  Jain: "जैन",
  Eggetarian: "अंडा खाने वाले",
  "Non-vegetarian": "मांसाहारी",
  Diet: "आहार",
  City: "शहर",
  Name: "नाम",
  Email: "ईमेल",
  Password: "पासवर्ड",
  "Delivery address": "डिलीवरी का पता",
  "Save preferences": "पसंद सहेजें",
  Close: "बंद करें",
  Add: "जोड़ें",
  Total: "कुल",
  Delivery: "डिलीवरी",
  Subtotal: "उपयोग राशि",
  "Your next good meal starts here.": "आपका अगला स्वादिष्ट भोजन यहीं से शुरू होता है।",
  "No orders yet. Browse a few favourites to get started.":
    "अभी कोई ऑर्डर नहीं। अपनी पसंद का खाना खोजें।",
  "Bring everyone to the table.": "सबको साथ लाएँ।",
  "Share one cart. Keep everyone’s preferences in mind.":
    "एक कार्ट साझा करें। सबकी पसंद का ध्यान रखें।",
  "Everyone adds their favourites. The host reviews and confirms.":
    "सब अपना खाना जोड़ते हैं। मेज़बान जाँचकर ऑर्डर करता है।",
  "Good food starts with a little conversation.":
    "अच्छे खाने की शुरुआत बातचीत से होती है।",
  "Voice stays local. Review the transcript before sending.":
    "आवाज़ स्थानीय रहती है। भेजने से पहले लिखा संदेश जाँचें।",
  "Something spicy under ₹300, no peanuts": "₹300 में कुछ तीखा, मूंगफली नहीं",
  "Vegetarian lunch within 30 minutes": "30 मिनट में शाकाहारी खाना",
  "My usual, please": "मेरा पिछला ऑर्डर दिखाएँ",
  "A few things you might love": "आपको ये पसंद आ सकते हैं",
  "A good meal is a conversation away.": "एक बातचीत, और अच्छा खाना।",
  "Record voice locally": "आवाज़ रिकॉर्ड करें",
  "Stop recording": "रिकॉर्डिंग रोकें",
  "Read response aloud locally": "जवाब सुनें",
  "Clear chat memory": "चैट यादें साफ़ करें",
  "Checking your preferences…": "आपकी पसंद जाँच रहा हूँ…",
  "Local AI": "स्थानीय AI",
  "Offline workflow": "ऑफ़लाइन सहायता",
  "Ollama unavailable": "Ollama उपलब्ध नहीं",
  PLACED: "ऑर्डर मिला",
  ACCEPTED: "स्वीकार किया",
  PREPARING: "तैयार हो रहा है",
  OUT_FOR_DELIVERY: "डिलीवरी के लिए निकला",
  DELIVERED: "पहुँचा दिया",
  CANCELLED: "रद्द",
  Cancelled: "रद्द",
  "Group order": "समूह ऑर्डर",
  "Create group": "समूह बनाएँ",
  "Your profile": "आपकी प्रोफ़ाइल",
  "Save changes": "बदलाव सहेजें",
  "Create account": "खाता बनाएँ",
  "Sign out": "साइन आउट",
  "Allergens (comma separated)": "एलर्जी (कॉमा से अलग करें)",
  "Default total budget ₹": "डिफ़ॉल्ट कुल बजट ₹",
  "Tell me your craving, budget or dietary needs. English or Hinglish works.":
    "अपनी पसंद, बजट या आहार बताएँ। हिंदी या अंग्रेज़ी में बात करें।",
};
export function tr(text) {
  const value = getLanguage() === "hi" ? hindi[text] || text : text;
  return [
    "min",
    "items",
    "of",
    "incl. delivery",
    "tool calls · View activity",
    "people ·",
    "Spice",
  ].includes(text)
    ? " " + value + " "
    : value;
}
Object.assign(hindi, {
  "Fresh finds, familiar favourites, and food that fits you.":
    "नए व्यंजन, पुराने पसंदीदा, और आपकी पसंद का खाना।",
  "Try a different cuisine or adjust your budget and ETA. Your dietary restrictions stay protected.":
    "दूसरा व्यंजन चुनें या बजट और समय बदलें। आपके आहार की शर्तें बनी रहेंगी।",
  "Allergen information comes from the catalogue. Kitchen cross-contact is not independently verified.":
    "एलर्जी की जानकारी मेनू से ली गई है। रसोई में अन्य सामग्री के संपर्क की स्वतंत्र जाँच नहीं हुई है।",
  "Saving preferences clears your personal cart and invalidates group previews.":
    "पसंद सहेजने पर अपना कार्ट साफ़ होगा और समूह के पुराने विवरण अमान्य होंगे।",
  "Illustrated meal bowl": "भोजन का चित्र",
  latitude: "अक्षांश",
  longitude: "देशांतर",
});
Object.assign(hindi, {
  All: "सभी",
  "South Indian": "दक्षिण भारतीय",
  "North Indian": "उत्तर भारतीय",
  Asian: "एशियाई",
  Healthy: "स्वास्थ्यकर",
  Italian: "इतालवी",
  "Non-veg": "मांसाहारी",
  "Contains egg": "अंडा शामिल है",
  "Friends sign in through your invitation link. Only you can confirm the order.":
    "दोस्त निमंत्रण लिंक से साइन इन करेंगे। केवल आप ऑर्डर की पुष्टि कर सकते हैं।",
});
Object.assign(hindi, {
  "A good place to start.": "शुरुआत करने की अच्छी जगह।",
  "A little about you helps us find a lot to love.":
    "आपकी पसंद जानकर हम बेहतर खाना सुझा सकते हैं।",
  "A little craving.": "थोड़ी भूख।",
  "A lovely meal.": "लज़ीज़ खाना।",
  "A little room for something good": "कुछ अच्छे खाने के लिए जगह है",
  "A menu that knows your preferences.": "आपकी पसंद के अनुसार मेनू।",
  "A thoughtful choice, every time.": "हर बार आपकी पसंद का खयाल।",
  "Add a favourite or let Genie find your next one.":
    "अपना पसंदीदा खाना जोड़ें या Genie से मदद लें।",
  "Apply filters": "फ़िल्टर लागू करें",
  "At least 10 characters": "कम से कम 10 अक्षर",
  "Built around your preferences.": "आपकी पसंद के अनुसार।",
  "Can’t decide?": "चुन नहीं पा रहे?",
  "Catalogue:": "मेनू:",
  "Close dialog": "विंडो बंद करें",
  "DELIVER TO": "डिलीवरी यहाँ",
  "Deliver to": "डिलीवरी का पता",
  "Demo kitchens · simulated orders": "डेमो रसोई · परीक्षण ऑर्डर",
  "Demonstration order. No payment is collected.":
    "यह डेमो ऑर्डर है। कोई भुगतान नहीं लिया जाता।",
  "Dismiss error": "संदेश हटाएँ",
  "Estimated arrival:": "आने का अनुमानित समय:",
  "FROM THE KITCHEN TO YOU": "रसोई से आपके पास",
  "Fastest arrival": "सबसे जल्दी",
  Filters: "फ़िल्टर",
  "Find a dish or kitchen…": "खाना या रसोई खोजें…",
  "Find my meal with Genie": "Genie से खाना खोजें",
  "Find your kind of meal": "अपनी पसंद का खाना खोजें",
  "GOOD FOOD IS BETTER TOGETHER": "साथ मिलकर खाने का मज़ा",
  "GOOD FOOD. GOOD MOOD.": "अच्छा खाना। अच्छा मूड।",
  "Get started": "शुरू करें",
  "Good food. Thoughtful technology. All local.":
    "अच्छा खाना। उपयोगी तकनीक। सब स्थानीय।",
  "Group name": "समूह का नाम",
  "House, street, locality": "घर, सड़क, इलाका",
  "I acknowledge the total of": "मैं इस कुल राशि की पुष्टि करता हूँ:",
  "Included in prices": "कीमत में शामिल",
  "LOCAL-FIRST. MADE AROUND YOU.": "स्थानीय सेवा। आपकी पसंद के अनुसार।",
  "Let’s find your meal": "आपका खाना खोजें",
  "Let’s make your next meal a good one.": "आपका अगला भोजन स्वादिष्ट बनाएँ।",
  "Listed allergens:": "सूचीबद्ध एलर्जी:",
  "Live order #": "ऑर्डर की स्थिति #",
  "Local system": "स्थानीय सिस्टम",
  "Lowest total": "सबसे कम कीमत",
  "Made for your kind of day": "आपके दिन के लिए",
  "Make it yours": "अपनी पसंद बताएँ",
  "Model:": "मॉडल:",
  Next: "अगला",
  "No exact matches this time.": "इस बार उपयुक्त विकल्प नहीं मिला।",
  "ORDER #": "ऑर्डर #",
  "PICKED WITH YOUR PREFERENCES IN MIND": "आपकी पसंद के अनुसार चुना गया",
  "Payable total · delivery included": "कुल राशि · डिलीवरी शामिल",
  "Precise location (optional)": "सटीक स्थान (वैकल्पिक)",
  Previous: "पिछला",
  Recommended: "सुझाए गए",
  "Reset search filters": "फ़िल्टर हटाएँ",
  "Search dishes": "खाना खोजें",
  "Set your city, diet and budget to see what fits.":
    "अपना शहर, आहार और बजट चुनें।",
  "Shared dish": "साझा खाना",
  "Sort dishes": "खाना क्रम में दिखाएँ",
  Spice: "तीखापन",
  "Start a shared table": "समूह शुरू करें",
  Tax: "कर",
  "That’s what Genie is for.": "Genie आपकी मदद करेगा।",
  "Top rated": "सबसे अच्छी रेटिंग",
  "Under 30 min": "30 मिनट के अंदर",
  "Under ₹300": "₹300 से कम",
  "What are you in the mood for?": "क्या खाने का मन है?",
  "Without coordinates, ETA uses the city centre.":
    "स्थान न देने पर समय शहर के केंद्र से गिना जाता है।",
  "YOUR LOCAL FOOD COMPANION": "आपका स्थानीय भोजन साथी",
  "You confirm before anything is ordered.": "आपकी पुष्टि के बाद ही ऑर्डर होता है।",
  "Your budget, considered": "आपके बजट का ध्यान",
  "Your diet, respected": "आपके आहार का ध्यान",
  "Your food bag": "आपका कार्ट",
  "Your name": "आपका नाम",
  "incl. delivery": "डिलीवरी सहित",
  items: "वस्तुएँ",
  min: "मिनट",
  "minutes · Preview expires in 5 minutes.": "मिनट · विवरण 5 मिनट तक मान्य है।",
  of: "में से",
  "people ·": "लोग ·",
  "tool calls · View activity": "टूल कॉल · गतिविधि देखें",
  "· Simulated delivery": "· परीक्षण डिलीवरी",
  "Tell Genie what matters. Your preferences are checked in code before checkout.":
    "Genie को अपनी पसंद बताएँ। ऑर्डर से पहले आपके आहार और एलर्जी की जाँच होती है।",
  "“Something spicy, vegetarian,": "“कुछ तीखा, शाकाहारी,",
  "and under ₹300.”": "और ₹300 से कम।”",
  ", above ₹2,000.": ", जो ₹2,000 से अधिक है।",
});
