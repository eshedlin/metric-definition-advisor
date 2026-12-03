"""Rationale, recommendations and inventory for the churn example, written before the
results were computed. Every text is given in English and Hebrew."""


def t(en, he):
    return {"en": en, "he": he}


PURPOSES = {"retention": t("triggering retention action", "הפעלת פעולות שימור"),
            "reporting": t("monthly management reporting", "דיווח חודשי להנהלה")}
MATERIALITY_NOTE = t("an assumption for this example: one percentage point of monthly churn, about the "
                     "month-to-month change a retention team reacts to",
                     "הנחה לצורך הדוגמה: נקודת אחוז אחת של נטישה חודשית, בערך השינוי החודשי שצוות שימור מגיב אליו")

R = {
 "threshold_days": dict(
    rationale={
        60: {"measures": t("customers silent for two months", "לקוחות שלא פעלו חודשיים"),
             "use_when": t("most active customers return within weeks", "רוב הלקוחות הפעילים חוזרים תוך שבועות"),
             "cost": t("seasonal customers with long natural gaps are counted as churned", "לקוחות עונתיים עם הפסקות טבעיות ארוכות נספרים כנוטשים")},
        30: {"measures": t("customers silent for a month", "לקוחות שלא פעלו חודש"),
             "use_when": t("early warning, when acting early is cheap", "התרעה מוקדמת, כשפעולה מוקדמת זולה"),
             "cost": t("many false churners among seasonal and occasional customers", "הרבה נוטשים מדומים בקרב לקוחות עונתיים ומזדמנים")},
        90: {"measures": t("customers silent for a quarter", "לקוחות שלא פעלו רבעון"),
             "use_when": t("reporting real losses", "דיווח על אובדן אמיתי"),
             "cost": t("churn is known later; fewer false churners", "הנטישה ידועה מאוחר יותר; פחות נוטשים מדומים")}},
    recommend={"retention": {"option": 60, "why": t("Early enough to act, with fewer false alarms than 30 days.", "מוקדם מספיק כדי לפעול, עם פחות התרעות שווא מ-30 יום.")},
               "reporting": {"option": 90, "why": t("A loss should be real before it is reported; seasonal gaps reach about two months.", "אובדן צריך להיות אמיתי לפני שמדווחים עליו; הפסקות עונתיות מגיעות לכחודשיים.")}}),
 "churn_date": dict(
    rationale={
        "inactivity_reached": {"measures": t("the month churn becomes known", "החודש שבו הנטישה נודעת"),
                               "use_when": t("monthly reports that must not change later", "דוחות חודשיים שאסור שישתנו בדיעבד"),
                               "cost": t("churn appears T days after the customer stopped", "הנטישה מופיעה T ימים אחרי שהלקוח הפסיק")},
        "last_activity": {"measures": t("the month the customer actually stopped", "החודש שבו הלקוח באמת הפסיק"),
                          "use_when": t("analysing when and why customers leave", "ניתוח מתי ולמה לקוחות עוזבים"),
                          "cost": t("past months are revised as new inactivity is observed", "חודשים קודמים מתעדכנים כשמתגלה חוסר פעילות חדש")}},
    recommend={"retention": {"option": "last_activity", "why": t("Retention analysis needs the real time of leaving.", "ניתוח שימור צריך את זמן העזיבה האמיתי.")},
               "reporting": {"option": "inactivity_reached", "why": t("A published month should not change afterwards.", "חודש שפורסם לא צריך להשתנות אחר כך.")}}),
 "include_new": dict(
    rationale={
        False: {"measures": t("churn among customers active at the start of the month", "נטישה בקרב לקוחות פעילים בתחילת החודש"),
                "use_when": t("a clean risk set", "קבוצת סיכון נקייה"), "cost": t("very early churn of new customers is left to the next month", "נטישה מוקדמת מאוד של לקוחות חדשים נדחית לחודש הבא")},
        True: {"measures": t("churn among everyone active in the month", "נטישה בקרב כל מי שפעיל בחודש"),
               "use_when": t("new-customer churn is part of the question", "נטישת לקוחות חדשים היא חלק מהשאלה"),
               "cost": t("new customers have less time to churn, which lowers the rate", "ללקוחות חדשים יש פחות זמן לנטוש, וזה מוריד את השיעור")}},
    recommend={"retention": {"option": False, "why": t("A stable risk set makes months comparable.", "קבוצת סיכון יציבה הופכת חודשים לברי השוואה.")},
               "reporting": {"option": False, "why": t("A stable risk set makes months comparable.", "קבוצת סיכון יציבה הופכת חודשים לברי השוואה.")}}),
 "returners": dict(
    dimension=["event", "episodes"],
    rationale={
        "count": {"measures": t("every lapse of T days", "כל הפסקה של T ימים"),
                  "use_when": t("the churn rule must be final when it fires", "כלל הנטישה צריך להיות סופי כשהוא מופעל"),
                  "cost": t("quick returners count as churned", "מי שחוזר מהר נספר כנוטש")},
        "not_churn": {"measures": t("lapses not followed by a return within 90 days", "הפסקות שלא אחריהן חזרה תוך 90 יום"),
                      "use_when": t("measuring lasting loss", "מדידת אובדן מתמשך"),
                      "cost": t("needs 90 more days of data, so results come late", "דורש עוד 90 יום של נתונים, ולכן התוצאות מאוחרות")}},
    recommend={"retention": {"option": "count", "why": t("Retention acts on the lapse; waiting 90 days is too late.", "השימור פועל על ההפסקה; לחכות 90 יום זה מאוחר מדי.")},
               "reporting": {"option": "count", "why": t("Monthly reports cannot wait 90 days.", "דוח חודשי לא יכול לחכות 90 יום.")}}),
}

INVENTORY = [
 {"dimension": "grain", "question": t("Unit of analysis", "יחידת הניתוח"), "status": "not_relevant",
  "reason": t("customer by definition; accounts and customers are the same here", "לקוח מעצם ההגדרה; כאן חשבון ולקוח הם אותו דבר")},
 {"dimension": "lookback", "question": t("History needed to call a customer active", "היסטוריה הנדרשת כדי לקבוע שלקוח פעיל"), "status": "not_relevant",
  "reason": t("all activity since 2023 is in the data", "כל הפעילות מאז 2023 נמצאת בנתונים")},
 {"dimension": "follow_up", "question": t("Is inactivity observable before the data end?", "האם אפשר לראות חוסר פעילות לפני סוף הנתונים?"), "status": "tested",
  "reason": t("data run to March 2025; a threshold that cannot be observed is not evaluable", "הנתונים נמשכים עד מרץ 2025; סף שאי אפשר לראות אינו ניתן לחישוב")},
 {"dimension": "competing", "question": t("Accounts closed by the company (fraud, non-payment)?", "חשבונות שנסגרו ביוזמת החברה (הונאה, אי תשלום)?"), "status": "not_evaluable",
  "reason": t("no closure reason in the logs", "אין סיבת סגירה ביומנים"), "direction": t("up: forced closures count as churn", "כלפי מעלה: סגירות כפויות נספרות כנטישה")},
 {"dimension": "coverage", "question": t("Activity on other channels not logged?", "פעילות בערוצים אחרים שלא נרשמת?"), "status": "not_evaluable",
  "reason": t("one activity log only", "יומן פעילות אחד בלבד"), "direction": t("up", "כלפי מעלה")},
 {"dimension": "aggregation", "question": t("One month, all customers pooled", "חודש אחד, כל הלקוחות יחד"), "status": "not_relevant",
  "reason": t("a single monthly rate is the question", "השאלה היא שיעור חודשי יחיד")},
 {"dimension": "attribution", "question": t("Which team owns a churn?", "איזה צוות אחראי לנטישה?"), "status": "not_relevant", "reason": t("no segments in the example", "אין פילוחים בדוגמה")},
 {"dimension": "vintage", "question": t("Late-arriving activity", "פעילות שמגיעה באיחור"), "status": "not_relevant", "reason": t("synthetic closed extract", "קובץ סגור סינתטי")},
 {"dimension": "coding_change", "question": t("Changes in what counts as activity", "שינויים במה שנחשב פעילות"), "status": "not_relevant", "reason": t("one definition throughout", "הגדרה אחת לאורך כל התקופה")},
 {"dimension": "validity", "question": t("Is a logged event real use?", "האם אירוע רשום הוא שימוש אמיתי?"), "status": "not_evaluable",
  "reason": t("no event types (e.g. automatic logins)", "אין סוגי אירועים (למשל כניסות אוטומטיות)"), "direction": t("down if automatic events mask churn", "כלפי מטה אם אירועים אוטומטיים מסתירים נטישה")},
 {"dimension": "outliers", "question": t("Outliers", "ערכים חריגים"), "status": "not_relevant", "reason": t("a binary outcome", "תוצאה בינארית")},
 {"dimension": "small_numbers", "question": t("Small numbers", "מספרים קטנים"), "status": "not_relevant", "reason": t("thousands of customers", "אלפי לקוחות")},
]

# Basis and certainty of each recommendation, judged from the reason given for it, not from the
# results. They were added when the examples were updated to the current skill, after an earlier
# run, so unlike the reasons they were not written before any result was seen.
def _add_meta(recs, meta):
    for f, m in meta.items():
        for p, r in recs[f].items():
            b, c = m[p] if isinstance(m, dict) else m
            r.setdefault("basis", b)
            r.setdefault("certainty", c)

META = {
    "threshold_days": (t("assumption about how long seasonal customers stay silent", "הנחה על משך השקט של לקוחות עונתיים"), t("moderate", "בינונית")),
    "churn_date": (t("logic: fit to the purpose", "היגיון: התאמה למטרה"), t("high", "גבוהה")),
    "include_new": (t("logic: fit to the purpose", "היגיון: התאמה למטרה"), t("high", "גבוהה")),
    "returners": (t("logic: timeliness of the purpose", "היגיון: לוח הזמנים של המטרה"), t("high", "גבוהה")),
}
_add_meta({k: v["recommend"] for k, v in R.items()}, META)
