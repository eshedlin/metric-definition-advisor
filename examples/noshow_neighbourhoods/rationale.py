"""Forks, rationale, recommendations and inventory for the no-show example, written before any
result was computed. Every text is given in English and Hebrew."""


def t(en, he):
    return {"en": en, "he": he}


PURPOSES = {"compare": t("comparing neighbourhoods", "השוואה בין שכונות")}
MATERIALITY_NOTE = t("set by the user: one percentage point, about 5% of the crude rate",
                     "נקבע על ידי המשתמש: נקודת אחוז אחת, כ-5% מהשיעור הגולמי")


def rec(opt, en, he, basis_en, basis_he, cert_en, cert_he):
    return {"compare": {"option": opt, "why": t(en, he), "basis": t(basis_en, basis_he),
                        "certainty": t(cert_en, cert_he)}}


FORKS = {
 "same_day": {
    "options": ["keep", "drop"], "dimension": "eligibility",
    "question": t("Include appointments booked for the same day?", "האם לכלול תורים שנקבעו לאותו יום?"),
    "labels": {"keep": t("yes", "כן"), "drop": t("no, only appointments booked in advance", "לא, רק תורים שנקבעו מראש")},
    "rationale": {
        "keep": {"measures": t("every appointment in the system", "כל התורים שנרשמו במערכת"),
                 "use_when": t("a same-day appointment is a real slot that can be missed",
                               "כשתור לאותו יום הוא תור אמיתי שאפשר להחמיץ"),
                 "cost": t("most same-day appointments are probably the record of a visit already under way, so they are almost "
                           "never missed; a neighbourhood with more of them looks better without its patients attending more "
                           "(assumption)",
                           "רוב התורים לאותו יום הם כנראה רישום של ביקור שכבר מתקיים, ולכן כמעט אין בהם אי-הגעה; שכונה עם "
                           "יותר ביקורים כאלה תיראה טובה יותר בלי שהמטופלים שלה מגיעים יותר (הנחה)")},
        "drop": {"measures": t("no-show among appointments booked in advance, which can really be missed",
                               "אי-הגעה לתורים שנקבעו מראש, שבהם באמת אפשר להחמיץ"),
                 "use_when": t("comparing attendance between neighbourhoods", "השוואת התנהגות הגעה בין שכונות"),
                 "cost": t("removes about a third of appointments; real same-day appointments go too",
                           "מוציא כשליש מהתורים; אם חלק מהתורים לאותו יום הם תורים אמיתיים, הם יוצאים גם הם")}},
    "recommend": rec("drop", "The comparison should reflect missed appointments that could be missed, not each neighbourhood's share of walk-in visits.",
                     "ההשוואה צריכה לשקף אי-הגעה לתורים שאפשר היה להחמיץ, לא את שיעור הביקורים בלי תור בכל שכונה.",
                     "assumption about what same-day records are, supported by their low no-show rate",
                     "הנחה על אופי התורים לאותו יום, נתמכת בשיעור אי-הגעה נמוך בהם", "moderate", "בינונית")},
 "grain": {
    "options": ["appointment", "patient"], "dimension": "grain",
    "question": t("What is counted?", "מה סופרים?"),
    "labels": {"appointment": t("appointments", "תורים"),
               "patient": t("patients who missed at least one appointment", "מטופלים שהחמיצו לפחות תור אחד")},
    "rationale": {
        "appointment": {"measures": t("the share of slots lost", "חלק המשבצות שהלכו לאיבוד"),
                        "use_when": t("planning and operations, comparing units by workload", "תכנון ותפעול, והשוואת יחידות לפי עומס"),
                        "cost": t("patients with many appointments weigh more", "מטופלים עם הרבה תורים משפיעים יותר")},
        "patient": {"measures": t("the share of patients who missed at least once", "חלק המטופלים שהחמיצו לפחות פעם אחת"),
                    "use_when": t("interventions aimed at patients", "התערבות ברמת המטופל"),
                    "cost": t("a different quantity: it depends on how many appointments each patient had",
                              "מדד אחר: תלוי במספר התורים של כל מטופל, ולכן לא בר השוואה לשיעור לפי תור")}},
    "recommend": rec("appointment", "Neighbourhoods are compared on the appointment slots of their health units.",
                     "ההשוואה בין שכונות נעשית על משבצות התורים של יחידות הבריאות בכל שכונה.",
                     "fit to the purpose", "התאמה למטרה", "high", "גבוהה")},
 "same_day_dups": {
    "options": ["keep", "one"], "dimension": "episodes",
    "question": t("Several appointments of one patient on the same day?", "כמה תורים של אותו מטופל באותו יום?"),
    "labels": {"keep": t("every appointment counts", "כל תור נספר"),
               "one": t("one per patient per day (missed only if all were missed)", "תור אחד לכל מטופל ביום (החמיץ רק אם החמיץ את כולם)")},
    "rationale": {
        "keep": {"measures": t("every appointment record", "כל רשומת תור"),
                 "use_when": t("each record is a separate slot with a different clinician", "כשכל רשומה היא משבצת נפרדת אצל מטפל אחר"),
                 "cost": t("one visit with several records counts several times", "ביקור אחד עם כמה רשומות נספר כמה פעמים")},
        "one": {"measures": t("a patient's visit on a day", "ביקור של מטופל ביום"),
                "use_when": t("several records on one day are the same visit", "כשכמה רשומות באותו יום הן אותו ביקור"),
                "cost": t("a patient who attended one appointment and missed another that day counts as attending",
                          "מטופל שהגיע לתור אחד והחמיץ אחר באותו יום ייספר כמי שהגיע")}},
    "recommend": rec("keep", "Nothing in the data shows that records on the same day are one visit; each record is a slot.",
                     "אין בנתונים מידע שמראה שרשומות של אותו יום הן אותו ביקור; כל רשומה היא משבצת.",
                     "assumption", "הנחה", "low", "נמוכה")},
 "validity": {
    "options": ["keep", "drop_impossible", "drop_impossible_age0"], "dimension": "validity",
    "question": t("What to do with suspect records?", "מה עושים עם רשומות חשודות?"),
    "labels": {"keep": t("keep everything", "משאירים הכל"),
               "drop_impossible": t("drop impossible records (booked after the appointment, negative age, age over 100)",
                                    "מוציאים רשומות בלתי אפשריות (תור שנקבע אחרי מועדו, גיל שלילי, גיל מעל 100)"),
               "drop_impossible_age0": t("also drop age 0", "מוציאים גם גיל 0")},
    "rationale": {
        "keep": {"measures": t("everything as recorded", "הכל כפי שנרשם"), "use_when": t("no reason to suspect errors", "כשאין סיבה לחשוד"),
                 "cost": t("recording errors stay in", "שגיאות רישום נשארות")},
        "drop_impossible": {"measures": t("possible records only", "רק רשומות אפשריות"),
                            "use_when": t("always, when the error is certain", "תמיד, כשהשגיאה ודאית"), "cost": t("almost none", "כמעט אין")},
        "drop_impossible_age0": {"measures": t("without infants or missing ages", "בלי תינוקות או גיל חסר"),
                                 "use_when": t("age 0 stands for a missing value", "אם גיל 0 הוא ערך חסר"),
                                 "cost": t("removes real infants, a group that attends well", "מוציא תינוקות אמיתיים, שהם קבוצה עם הגעה גבוהה")}},
    "recommend": rec("drop_impossible", "A certain error goes; age 0 is plausible for infants, so it stays.",
                     "שגיאה ודאית יוצאת; גיל 0 סביר לתינוקות, ולכן נשאר.", "logic", "היגיון", "high", "גבוהה")},
 "saturday": {
    "options": ["keep", "drop"], "dimension": "eligibility",
    "question": t("Saturday appointments?", "תורים בשבת?"),
    "labels": {"keep": t("kept", "נשארים"), "drop": t("dropped", "יוצאים")},
    "rationale": {"keep": {"measures": t("every appointment", "כל התורים"), "use_when": t("they are ordinary appointments", "כשאלה תורים רגילים"),
                           "cost": t("39 unusual appointments", "39 תורים חריגים")},
                  "drop": {"measures": t("weekdays only", "ימי חול בלבד"), "use_when": t("Saturday is a special activity", "אם שבת היא פעילות מיוחדת"),
                           "cost": t("almost none", "כמעט אין")}},
    "recommend": rec("keep", "No established reason to remove them.", "אין סיבה מבוססת להוציא אותם.", "logic", "היגיון", "moderate", "בינונית")},
 "frequent": {
    "options": ["keep", "drop"], "dimension": "outliers",
    "question": t("Patients with more than 10 appointments in the period?", "מטופלים עם יותר מ-10 תורים בתקופה?"),
    "labels": {"keep": t("kept", "נשארים"), "drop": t("dropped", "יוצאים")},
    "rationale": {
        "keep": {"measures": t("every patient", "כל המטופלים"), "use_when": t("a course of treatment is part of the workload", "כשסדרת טיפולים היא חלק מהעומס"),
                 "cost": t("248 patients with 4,392 appointments weigh heavily in small neighbourhoods",
                           "248 מטופלים עם 4,392 תורים מכריעים שכונות קטנות")},
        "drop": {"measures": t("ordinary patients", "מטופלים רגילים"),
                 "use_when": t("courses of treatment (e.g. physiotherapy) are a different service", "כשסדרות טיפולים (כמו פיזיותרפיה) הן שירות אחר"),
                 "cost": t("removes a real part of the workload", "מוציא חלק אמיתי מהעומס")}},
    "recommend": rec("keep", "Appointments in a course of treatment are slots that can be missed too.",
                     "גם תורים בסדרת טיפולים הם משבצות שאפשר להחמיץ.", "assumption", "הנחה", "moderate", "בינונית")},
}


def inv(dim, q_en, q_he, status, r_en, r_he, d_en="", d_he=""):
    item = {"dimension": dim, "question": t(q_en, q_he), "status": status, "reason": t(r_en, r_he)}
    if d_en:
        item["direction"] = t(d_en, d_he)
    return item


INVENTORY = [
 inv("time_zero", "When is a no-show recorded?", "מתי נקבע שהמטופל לא הגיע?", "not_evaluable",
     "only the appointment date is given, with no time, and nothing on when or how the no-show was recorded",
     "יש רק תאריך התור, בלי שעה, ובלי מידע מתי ואיך נרשמה אי-ההגעה", "unknown", "לא ידוע"),
 inv("event", "Do cancellations or reschedules count as no-shows?", "ביטול מראש או דחייה: נחשבים אי-הגעה?", "not_evaluable",
     "the data hold no cancellations or reschedules; whether a cancelled appointment stays as a no-show record is unknown",
     "אין בנתונים ביטולים או דחיות; לא ידוע אם תור שבוטל נשאר כרשומה של אי-הגעה",
     "upward if cancellations were recorded as no-shows", "כלפי מעלה אם ביטולים נספרו כאי-הגעה"),
 inv("window", "Time window", "חלון זמן", "not_relevant", "the event is attending the appointment on its day", "האירוע הוא הגעה לתור ביומו"),
 inv("lookback", "Patient history", "היסטוריה קודמת של המטופל", "not_relevant", "the metric needs no history", "המדד לא דורש היסטוריה"),
 inv("follow_up", "Is the outcome known for every appointment?", "האם התוצאה ידועה לכל התורים?", "not_relevant",
     "every appointment took place before the data end and has an attendance value",
     "כל התורים כבר התקיימו עד סוף הנתונים, ולכל אחד יש ערך הגעה"),
 inv("competing", "Patients admitted or deceased before the appointment", "מטופלים שאושפזו או נפטרו לפני התור", "not_evaluable",
     "no information on admission or death", "אין מידע על אשפוז או פטירה", "slightly upward", "כלפי מעלה מעט"),
 inv("coverage", "Are all health units of a neighbourhood in the data?", "האם כל יחידות הבריאות בשכונה בנתונים?", "not_evaluable",
     "the way the data were collected is not fully documented", "אין תיעוד מלא של אופן איסוף הנתונים", "unknown", "לא ידוע"),
 inv("aggregation", "Rate over the whole period or a weekly average?", "שיעור לכל התקופה או ממוצע שבועי?", "not_tested",
     "the period is short (six weeks) and a pooled rate fits a comparison", "התקופה קצרה (שישה שבועות), ושיעור מצרפי מתאים להשוואה",
     "small", "קטן"),
 inv("attribution", "Neighbourhood of the health unit or of the patient's home?", "שכונה של יחידת הבריאות או של מגורי המטופל?",
     "not_evaluable",
     "the field describes where the appointment is; the home neighbourhood is not in the data. The comparison is between "
     "health units in neighbourhoods, not between neighbourhood populations",
     "המשתנה מתאר את מקום התור; שכונת המגורים לא קיימת בנתונים. ההשוואה היא בין יחידות בשכונות, לא בין אוכלוסיות שכונות",
     "unknown", "לא ידוע"),
 inv("small_numbers", "From what size is a neighbourhood compared?", "מאיזה גודל שכונה נכללת בהשוואה?", "not_tested",
     "fixed in advance: the 69 neighbourhoods with at least 200 appointments. Below that the 95% CI of a 20% rate is +-5.5 pp "
     "or wider, so gaps between neighbourhoods are mostly noise. 12 small neighbourhoods are not compared",
     "נקבע מראש: 69 השכונות עם 200 תורים לפחות. מתחת לזה רווח הסמך של שיעור של 20% הוא ±5.5 נקודות אחוז או יותר, והפער "
     "בין שכונות הוא בעיקר רעש. 12 שכונות קטנות לא מושוות"),
 inv("vintage", "Records updated late", "רשומות שעודכנו מאוחר", "not_evaluable", "one file with no update dates",
     "קובץ אחד בלי תאריכי עדכון", "unknown", "לא ידוע"),
 inv("coding_change", "Coding changes", "שינויי קידוד", "not_relevant", "a six-week period", "תקופה של שישה שבועות"),
]

REFERENCES = [
 "Hoppen, J. (n.d.). *Medical appointment no shows* [Data set]. Kaggle. "
 "https://www.kaggle.com/datasets/joniarroba/noshowappointments",
 "Salazar, L. H. A., Leithardt, V. R. Q., Parreira, W. D., da Rocha Fernandes, A. M., Barbosa, J. L. V., & Correia, S. D. "
 "(2022). Application of machine learning techniques to predict a patient's no-show in the healthcare sector. "
 "*Future Internet, 14*(1), Article 3. https://doi.org/10.3390/fi14010003",
]
