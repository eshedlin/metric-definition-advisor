"""Rationale, recommendations and inventory for the incidence example, written before the
results were computed. Every text is given in English and Hebrew."""


def t(en, he):
    return {"en": en, "he": he}


PURPOSES = {"burden": t("estimating the number of new cases (burden)", "אומדן מספר המקרים החדשים (נטל)"),
            "trend": t("comparing years or regions", "השוואה בין שנים או אזורים")}
MATERIALITY_NOTE = t("an assumption for this example: about 8% of a rate of 6 per 1,000 person-years, "
                     "the size of a year-on-year change worth acting on",
                     "הנחה לצורך הדוגמה: כ-8% משיעור של 6 לאלף שנות אדם, בגודל שינוי שנתי שמצדיק פעולה")


def both(opt, en, he):
    return {"burden": {"option": opt, "why": t(en, he)}, "trend": {"option": opt, "why": t(en, he)}}


R = {
 "washout_years": dict(
    rationale={
        2: {"measures": t("cases with no record in the previous 2 years", "מקרים בלי רשומה בשנתיים הקודמות"),
            "use_when": t("a chronic disease with visits at least every year or two", "מחלה כרונית עם ביקור לפחות פעם בשנה או שנתיים"),
            "cost": t("prevalent cases with a longer gap between visits still count as new", "חולים קיימים עם הפסקה ארוכה בין ביקורים עדיין נספרים כחדשים")},
        0: {"measures": t("anyone diagnosed in the year, new or not", "כל מי שאובחן בשנה, חדש או לא"),
            "use_when": t("never for incidence: this is closer to a period prevalence", "אף פעם לא להיארעות: זה קרוב יותר לשכיחות תקופתית"),
            "cost": t("counts existing patients as new cases", "סופר חולים קיימים כמקרים חדשים")},
        1: {"measures": t("cases with no record in the previous year", "מקרים בלי רשומה בשנה הקודמת"),
            "use_when": t("conditions with frequent visits", "מצבים עם ביקורים תכופים"),
            "cost": t("more prevalent cases misclassified as new", "יותר חולים קיימים מסווגים כחדשים")},
        5: {"measures": t("cases with no record in 5 years", "מקרים בלי רשומה ב-5 שנים"),
            "use_when": t("rare visits and long enrolment", "ביקורים נדירים ותקופת ביטוח ארוכה"),
            "cost": t("fewer people have 5 years of history, so the population shrinks", "לפחות אנשים יש 5 שנות היסטוריה, ולכן האוכלוסייה מצטמצמת")}},
    recommend=both(2, "Follow-up visits recur within about a year, so two years separates prevalent from new cases at a moderate cost in eligible people.",
                   "ביקורי מעקב חוזרים בערך תוך שנה, ולכן שנתיים מפרידות בין חולים קיימים לחדשים במחיר מתון של אנשים זכאים.")),
 "short_lookback": dict(
    rationale={
        "exclude": {"measures": t("incidence among people with a full washout", "היארעות בקרב מי שיש לו תקופת ניקוי מלאה"),
                    "use_when": t("history is needed to call a case new", "נדרשת היסטוריה כדי לקבוע שמקרה חדש"),
                    "cost": t("new enrollees are left out; they may differ", "מבוטחים חדשים נשארים בחוץ, והם עשויים להיות שונים")},
        "include": {"measures": t("everyone covered, with unknown history treated as none", "כל המבוטחים, כשהיסטוריה לא ידועה נחשבת כאין"),
                    "use_when": t("never for incidence unless enrolment is unrelated to illness", "לא להיארעות, אלא אם ההצטרפות לא קשורה למחלה"),
                    "cost": t("prevalent cases of new enrollees count as new", "חולים קיימים בקרב מצטרפים חדשים נספרים כחדשים")}},
    recommend=both("exclude", "A case cannot be called new without the history to check it.", "אי אפשר לקבוע שמקרה חדש בלי ההיסטוריה שבודקת זאת.")),
 "prevalent_in_den": dict(
    rationale={
        "exclude": {"measures": t("person-time of people who can become a new case", "זמן חשיפה של מי שיכול להפוך למקרה חדש"),
                    "use_when": t("always for incidence", "תמיד להיארעות"), "cost": t("none", "אין")},
        "keep": {"measures": t("person-time including people already ill", "זמן חשיפה כולל מי שכבר חולה"),
                 "use_when": t("never for incidence", "אף פעם לא להיארעות"),
                 "cost": t("the denominator includes people not at risk, so the rate is too low", "המכנה כולל מי שלא בסיכון, ולכן השיעור נמוך מדי")}},
    recommend=both("exclude", "People already ill are not at risk of becoming a new case.", "מי שכבר חולה אינו בסיכון להפוך למקרה חדש.")),
 "case_def": dict(
    rationale={
        "1dx": {"measures": t("anyone with one diagnosis record", "כל מי שיש לו רשומת אבחנה אחת"),
                "use_when": t("diagnoses are rarely recorded without disease", "אבחנה כמעט לא נרשמת בלי מחלה"),
                "cost": t("one-off rule-out codes count as cases", "קודים חד-פעמיים לשלילת מחלה נספרים כמקרים")},
        "2dx": {"measures": t("diagnoses confirmed by a second record within a year", "אבחנות שאושרו ברשומה שנייה תוך שנה"),
                "use_when": t("rule-out codes are common and follow-up is about yearly", "קודים לשלילת מחלה נפוצים והמעקב בערך שנתי"),
                "cost": t("misses true cases who die, leave or are not seen again within a year", "מחמיץ מקרים אמיתיים שנפטרו, עזבו או לא נראו שוב תוך שנה")},
        "2dx_730": {"measures": t("diagnoses confirmed within two years", "אבחנות שאושרו תוך שנתיים"),
                    "use_when": t("follow-up visits are less frequent", "ביקורי המעקב פחות תכופים"),
                    "cost": t("needs two years of later data; more chance of a later unrelated record", "דורש שנתיים של נתונים מאוחרים; סיכוי גדול יותר לרשומה מאוחרת לא קשורה")}},
    recommend={k: {"option": "2dx_730",
                   "why": t("Confirmation removes one-off rule-out codes. Follow-up visits here recur after up to about 14 months, so a one-year window misses many true cases and a two-year window misses fewer; it still misses cases who die, leave or are not seen again.",
                            "האישור מסיר קודים חד-פעמיים לשלילת מחלה. ביקורי המעקב כאן חוזרים אחרי עד כ-14 חודשים, ולכן חלון של שנה מחמיץ מקרים אמיתיים רבים וחלון של שנתיים מחמיץ פחות; הוא עדיין מחמיץ מקרים שנפטרו, עזבו או לא נראו שוב."),
                   "basis": t("design logic and the visit pattern; the code itself needs validation (PPV and sensitivity against chart review)",
                              "היגיון התכנון ודפוס הביקורים; הקוד עצמו דורש תיקוף (ערך מנבא חיובי ורגישות מול בדיקת תיקים)"),
                   "certainty": t("low", "נמוכה")} for k in ("burden", "trend")}),
 "denominator": dict(
    rationale={
        "person_time": {"measures": t("the time each person was at risk", "הזמן שבו כל אדם היה בסיכון"),
                        "use_when": t("enrolment is staggered", "ההצטרפות והעזיבה מפוזרות לאורך השנה"), "cost": t("needs exact coverage dates", "דורש תאריכי כיסוי מדויקים")},
        "midyear_pop": {"measures": t("people covered on 1 July, times one year", "המבוטחים ב-1 ביולי, כפול שנה"),
                        "use_when": t("only a population count is available", "רק ספירת אוכלוסייה זמינה"),
                        "cost": t("an approximation; cases among people not covered on 1 July stay in the numerator", "קירוב; מקרים בקרב מי שלא היה מבוטח ב-1 ביולי נשארים במונה")}},
    recommend=both("person_time", "Exact coverage dates are available, so the exact denominator is possible.", "תאריכי הכיסוי זמינים, ולכן אפשר להשתמש במכנה המדויק.")),
}

INVENTORY = [
 {"dimension": "grain", "question": t("Unit of analysis", "יחידת הניתוח"), "status": "not_relevant",
  "reason": t("first onset per person is the event by definition", "הופעה ראשונה לכל אדם היא האירוע מעצם ההגדרה")},
 {"dimension": "time_zero", "question": t("Onset date: first record or confirming record?", "תאריך ההופעה: הרשומה הראשונה או הרשומה המאשרת?"), "status": "not_tested",
  "reason": t("the first record is used; using the confirming date would move some December cases into 2025", "נעשה שימוש ברשומה הראשונה; שימוש בתאריך האישור יעביר חלק ממקרי דצמבר ל-2025"),
  "direction": t("small, down", "קטן, כלפי מטה")},
 {"dimension": "window", "question": t("Calendar year 2024", "שנת 2024 הקלנדרית"), "status": "not_relevant",
  "reason": t("fixed by the question", "נקבע על ידי השאלה")},
 {"dimension": "episodes", "question": t("Recurrence after remission?", "הישנות אחרי הפוגה?"), "status": "not_relevant",
  "reason": t("a chronic disease: first onset only", "מחלה כרונית: הופעה ראשונה בלבד")},
 {"dimension": "follow_up", "question": t("Confirmation window cut by the data end?", "חלון האישור נחתך בסוף הנתונים?"), "status": "tested",
  "reason": t("diagnosis data run to the end of 2026; a window past the data end is not evaluable", "נתוני האבחנות נמשכים עד סוף 2026; חלון שחורג מסוף הנתונים אינו ניתן לחישוב")},
 {"dimension": "competing", "question": t("Deaths during 2024?", "פטירות במהלך 2024?"), "status": "not_evaluable",
  "reason": t("no death dates; deaths end coverage, so person-time stops", "אין תאריכי פטירה; פטירה מסיימת את הכיסוי, ולכן זמן החשיפה נעצר"),
  "direction": t("small", "קטן")},
 {"dimension": "coverage", "question": t("Diagnoses recorded outside the system?", "אבחנות שנרשמו מחוץ למערכת?"), "status": "not_evaluable",
  "reason": t("no linkage to other providers", "אין קישור לספקים אחרים"), "direction": t("down", "כלפי מטה")},
 {"dimension": "attribution", "question": t("Region of a case", "אזור של מקרה"), "status": "not_relevant",
  "reason": t("one population, no regional split in the example", "אוכלוסייה אחת, אין פילוח אזורי בדוגמה")},
 {"dimension": "vintage", "question": t("Late-recorded diagnoses", "אבחנות שנרשמו באיחור"), "status": "not_relevant",
  "reason": t("synthetic closed extract", "קובץ סגור סינתטי")},
 {"dimension": "coding_change", "question": t("Coding changes", "שינויי קידוד"), "status": "not_relevant",
  "reason": t("one code throughout", "קוד אחד לאורך כל התקופה")},
 {"dimension": "validity", "question": t("Positive predictive value of the code", "ערך מנבא חיובי של הקוד"), "status": "approximated",
  "reason": t("approached by the confirmation decision; no chart review", "מקורב באמצעות החלטת האישור; אין בדיקת תיקים"),
  "direction": t("up if rule-out codes remain", "כלפי מעלה אם נשארים קודים לשלילת מחלה")},
 {"dimension": "outliers", "question": t("Outliers", "ערכים חריגים"), "status": "not_relevant", "reason": t("counts of people", "ספירת אנשים")},
 {"dimension": "small_numbers", "question": t("Small numbers", "מספרים קטנים"), "status": "not_relevant",
  "reason": t("about 150 cases; no subgroup reporting", "כ-150 מקרים; אין דיווח לפי תת-קבוצות")},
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
    "washout_years": (t("the visit pattern of the disease (design)", "דפוס הביקורים במחלה (תכנון)"), t("moderate", "בינונית")),
    "short_lookback": (t("logic: definition of a new case", "היגיון: הגדרה של מקרה חדש"), t("high", "גבוהה")),
    "prevalent_in_den": (t("logic: definition of the population at risk", "היגיון: הגדרת האוכלוסייה בסיכון"), t("high", "גבוהה")),
    "denominator": (t("logic: fit to the purpose", "היגיון: התאמה למטרה"), t("high", "גבוהה")),
}
_add_meta({k: v["recommend"] for k, v in R.items()}, META)
