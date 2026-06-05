# 🚀 Job Automation - Setup Guide (सेटअप गाइड)

Daily automatic job scraper जो LinkedIn, Indeed, Glassdoor, और Remotive से jobs ढूंढता है,
आपके resume से match करता है, और Google Sheet में लिख देता है।

**Laptop बंद होने पर भी चलता है!** (GitHub Actions cloud में run होता है)

---

## 📋 Setup Steps (कुल 3 steps)

### Step 1: RapidAPI Key बनाओ (5 min) 🔑

ये **FREE** है — कोई payment नहीं देनी।

1. **RapidAPI पर जाओ:** https://rapidapi.com/
2. **Sign Up करो** (Google account से भी हो जाएगा)
3. **JSearch API page खोलो:** https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
4. **"Subscribe to Test"** बटन दबाओ → **Basic (Free)** plan select करो
5. ऊपर **"X-RapidAPI-Key"** दिखेगा → ये copy करो ✅

> **ध्यान रखो:** Free plan में 200 requests/month मिलती हैं — daily automation के लिए काफी है (हम ~6 requests/day use करते हैं = ~180/month)

---

### Step 2: Google Apps Script Setup करो (10 min) 📊

ये script आपकी Google Sheet में jobs लिखेगा।

1. **अपनी Google Sheet खोलो:** https://docs.google.com/spreadsheets/d/16nVB2YIWyYgEiNu7nvhLbiyv0zlNojayuct4lfnzT1g

2. **Extensions → Apps Script** पर click करो

3. पहले से जो code है वो **पूरा delete** करो

4. `apps_script.js` file का सारा code **copy-paste** करो (इस project folder में है)

5. **Deploy करो:**
   - ऊपर **"Deploy"** button → **"New deployment"** click करो
   - **Type** select करो: ⚙️ → **"Web app"**
   - **Execute as:** `Me (आपका email)`
   - **Who has access:** `Anyone`
   - **Deploy** click करो

6. **Authorization:**
   - "Authorize access" click करो
   - अपना Google account select करो
   - "Advanced" → "Go to Untitled project (unsafe)" → "Allow"

7. **Web App URL copy करो** ← ये बहुत ज़रूरी है! 🔑
   - Deploy होने के बाद एक URL मिलेगा (जैसे: `https://script.google.com/macros/s/AKfyc.../exec`)
   - ये URL copy करो ✅

> **Test करो:** Browser में वो URL paste करो। अगर `{"status":"ok","message":"Job Automation API is running!"}` दिखे तो सब सही है!

---

### Step 3: GitHub Repository बनाओ (10 min) ☁️

ये automation cloud में daily चलेगा — laptop बंद होने पर भी।

#### 3a. GitHub पर Repository बनाओ

1. **GitHub पर जाओ:** https://github.com/new
2. Repository name: `job-automation`
3. **Public** रखो (free users ke liye Actions sirf public repos mein chalte hain)
4. **Create repository** click करो

#### 3b. Code Push करो

अपने computer पर Terminal/PowerShell खोलो और ये commands चलाओ:

```powershell
cd "C:\Users\Neeraj Dheeman\.gemini\antigravity\scratch\job-automation"

git init
git add .
git commit -m "Initial commit: Job Automation"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/job-automation.git
git push -u origin main
```

> ⚠️ `YOUR_USERNAME` की जगह अपना GitHub username डालो!

#### 3c. Secrets Add करो (बहुत ज़रूरी!)

1. GitHub पर अपनी repository खोलो
2. **Settings** → **Secrets and variables** → **Actions** पर जाओ
3. **"New repository secret"** click करो
4. दो secrets add करो:

| Name | Value |
|------|-------|
| `RAPIDAPI_KEY` | Step 1 में जो API key मिली थी |
| `APPS_SCRIPT_URL` | Step 2 में जो Web App URL मिला था |

---

## ✅ Testing (पहली बार test करो)

### Manual Run

1. GitHub पर अपनी repository खोलो
2. **"Actions"** tab पर जाओ
3. Left side में **"Daily Job Scraper"** click करो
4. **"Run workflow"** button click करो
5. कुछ minutes wait करो
6. अपनी Google Sheet check करो — jobs आ जानी चाहिए! 🎉

### Local Test (अपने computer पर)

```powershell
$env:RAPIDAPI_KEY = "your_rapidapi_key_here"
$env:APPS_SCRIPT_URL = "your_apps_script_url_here"
py -3.12 main.py
```

---

## 📊 Google Sheet Columns

जब automation चलेगा, sheet में ये columns होंगे:

| Column | Description |
|--------|-------------|
| Date Found | कब मिली |
| Job Title | पद का नाम |
| Company | कंपनी |
| Location | जगह |
| Salary | सैलरी |
| Experience | अनुभव required |
| Match Score | Resume से कितना match (%) |
| Skills Matched | कौन से skills match हुए |
| Source | कहाँ से मिली (LinkedIn/Indeed/etc) |
| Apply Link | 🔗 Apply करने का link |
| Status | Applied / Not Applied (manually भरो) |

---

## ⏰ Schedule

- **Daily 8:00 AM IST** पर automatically चलता है
- **Laptop बंद होने पर भी** चलता है (GitHub cloud में)
- **Manual trigger** भी कर सकते हो (Actions tab → Run workflow)

---

## 🔧 Troubleshooting

### "RAPIDAPI_KEY not set"
→ GitHub Secrets में `RAPIDAPI_KEY` add करो (Step 3c)

### "APPS_SCRIPT_URL not set"  
→ GitHub Secrets में `APPS_SCRIPT_URL` add करो (Step 3c)

### "No jobs found"
→ शायद सब jobs पहले से sheet में हैं (duplicate check)
→ या search keywords से matching jobs nahi mili

### "Failed to write to Google Sheet"
→ Apps Script redeployment check करो
→ Web App URL sahi है या nahi verify करो (browser mein open karke)

### GitHub Actions fail ho raha hai
→ Actions tab → failed run click करो → logs padho
→ Usually secrets ya dependency issue hota hai

---

## 💡 Pro Tips

1. **Status Column Use करो** — Jab apply karo toh "Applied" likh do, tracking easy hogi
2. **Filter by Match Score** — 80%+ wali jobs pe pehle focus karo
3. **Sheet Share करो** — Dosto ke saath share kar sakte ho
4. **Customize Keywords** — `config.py` mein `RESUME_SKILLS` aur `TARGET_TITLES` change kar sakte ho

---

## 📁 Project Structure

```
job-automation/
├── main.py                    # Main script (sab yahan se chalta hai)
├── config.py                  # Settings (roles, locations, skills)
├── models.py                  # Job data structure
├── requirements.txt           # Python dependencies
├── apps_script.js             # Google Sheet script (copy paste karo)
├── README_SETUP.md            # Yeh file!
├── scrapers/
│   ├── jsearch_scraper.py     # LinkedIn+Indeed+Glassdoor (PRIMARY)
│   ├── remotive_scraper.py    # Remote jobs (FREE, no key needed)
│   └── naukri_scraper.py      # Naukri fallback
├── matcher/
│   └── resume_matcher.py      # Resume keyword matching
├── sheets/
│   └── google_sheets.py       # Google Sheet writer
├── utils/
│   └── dedup.py               # Duplicate remover
└── .github/
    └── workflows/
        └── daily_jobs.yml     # GitHub Actions (daily 8 AM)
```
