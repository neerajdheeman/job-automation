// ============================================================
// Google Apps Script - Job Automation Sheet Writer
// ============================================================
// Yeh script Google Sheet ke Extensions > Apps Script mein paste karna hai
// Setup instructions ke liye README_SETUP.md padho
// ============================================================

const SHEET_NAME = 'Jobs';  // Sheet tab ka naam
const HEADERS = [
  'Date Found',      // Kab mili yeh job
  'Job Title',       // Job ka title
  'Company',         // Company ka naam
  'Location',        // Location/City
  'Salary',          // Salary range
  'Experience',      // Required experience
  'Match Score',     // Resume se kitna match hua (%)
  'Skills Matched',  // Kaunsi skills match hui
  'Source',          // Kahan se mili (Naukri/Indeed/TimesJobs)
  'Apply Link',      // Apply karne ka link
  'Status'           // Application status (user manually update karega)
];

/**
 * POST request handle karta hai - Python script yahan data bhejegi
 * 
 * Expected payload format:
 * {
 *   "action": "append",
 *   "data": [
 *     ["2026-06-03", "Python Developer", "TCS", "Bangalore", "10-15 LPA", "3-5 years", "85.5%", "python, django", "Naukri", "https://...", ""]
 *   ]
 * }
 */
function doPost(e) {
  try {
    const sheet = getOrCreateSheet();
    const data = JSON.parse(e.postData.contents);
    
    if (data.action === 'append' && data.data) {
      // Existing links nikalo duplicate check ke liye
      const existingLinks = getExistingLinks(sheet);
      let rowsAdded = 0;
      
      for (const row of data.data) {
        const applyLink = row[9]; // Apply Link column (0-indexed)
        
        // Duplicate check - agar link pehle se hai toh skip karo
        if (applyLink && existingLinks.has(applyLink)) {
          continue;
        }
        
        sheet.appendRow(row);
        existingLinks.add(applyLink);
        rowsAdded++;
      }
      
      // Sort by Match Score (descending) - Column G (7th column)
      if (sheet.getLastRow() > 1) {
        const range = sheet.getRange(2, 1, sheet.getLastRow() - 1, HEADERS.length);
        range.sort({column: 7, ascending: false});
      }
      
      // Conditional formatting lagao (colors, etc.)
      applyFormatting(sheet);
      
      return ContentService.createTextOutput(
        JSON.stringify({success: true, rowsAdded: rowsAdded})
      ).setMimeType(ContentService.MimeType.JSON);
    }
    
    return ContentService.createTextOutput(
      JSON.stringify({success: false, error: 'Invalid action'})
    ).setMimeType(ContentService.MimeType.JSON);
    
  } catch (error) {
    return ContentService.createTextOutput(
      JSON.stringify({success: false, error: error.toString()})
    ).setMimeType(ContentService.MimeType.JSON);
  }
}

/**
 * Sheet create karo agar nahi hai, headers add karo
 * Pehli baar chalane pe yeh automatically sheet aur headers bana dega
 */
function getOrCreateSheet() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sheet = ss.getSheetByName(SHEET_NAME);
  
  if (!sheet) {
    // Naya sheet tab banao
    sheet = ss.insertSheet(SHEET_NAME);
    
    // Headers add karo first row mein
    sheet.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]);
    
    // Header formatting - blue background, white text, bold
    const headerRange = sheet.getRange(1, 1, 1, HEADERS.length);
    headerRange.setBackground('#1a73e8');    // Google blue
    headerRange.setFontColor('#ffffff');      // White text
    headerRange.setFontWeight('bold');        // Bold
    headerRange.setHorizontalAlignment('center'); // Center align
    
    // Header row freeze karo (scroll karne pe bhi dikhe)
    sheet.setFrozenRows(1);
    
    // Columns auto-resize karo
    for (let i = 1; i <= HEADERS.length; i++) {
      sheet.autoResizeColumn(i);
    }
    
    // Important columns ko wider banao
    sheet.setColumnWidth(2, 250);  // Job Title - zyada jagah chahiye
    sheet.setColumnWidth(3, 200);  // Company
    sheet.setColumnWidth(8, 300);  // Skills Matched - long list hoti hai
    sheet.setColumnWidth(10, 300); // Apply Link - URLs lambe hote hain
  }
  
  return sheet;
}

/**
 * Existing apply links nikalo (duplicates check ke liye)
 * Sheet mein jo links pehle se hain unka Set return karta hai
 */
function getExistingLinks(sheet) {
  const links = new Set();
  const lastRow = sheet.getLastRow();
  
  // Agar sirf header hai toh empty set return karo
  if (lastRow <= 1) return links;
  
  const linkColumn = 10; // Apply Link column (1-indexed)
  const values = sheet.getRange(2, linkColumn, lastRow - 1, 1).getValues();
  
  for (const row of values) {
    if (row[0]) links.add(row[0].toString());
  }
  
  return links;
}

/**
 * Conditional formatting lagao - Match Score ke hisaab se colors
 * High match = Green, Low match = default
 */
function applyFormatting(sheet) {
  const lastRow = sheet.getLastRow();
  if (lastRow <= 1) return;
  
  // Match Score column ko color karo (Column G = 7)
  const matchRange = sheet.getRange(2, 7, lastRow - 1, 1);
  
  // Pehle se existing rules hatao is column ke liye
  const rules = sheet.getConditionalFormatRules();
  const newRules = rules.filter(r => {
    const ranges = r.getRanges();
    return !ranges.some(range => range.getColumn() === 7);
  });
  
  // Green for high match (>= 70%) - achhi match green dikhegi
  newRules.push(
    SpreadsheetApp.newConditionalFormatRule()
      .whenTextContains('7')
      .setBackground('#c6efce')   // Light green background
      .setFontColor('#006100')     // Dark green text
      .setRanges([matchRange])
      .build()
  );
  
  // Apply Link column ko blue aur clickable banao
  const linkRange = sheet.getRange(2, 10, lastRow - 1, 1);
  linkRange.setFontColor('#1a73e8'); // Google blue - links jaisi dikhein
  
  sheet.setConditionalFormatRules(newRules);
}

/**
 * GET request ke liye - testing/health check
 * Browser mein web app URL open karke check kar sakte ho ki kaam kar raha hai
 */
function doGet(e) {
  return ContentService.createTextOutput(
    JSON.stringify({
      status: 'ok',
      message: 'Job Automation API is running!',
      timestamp: new Date().toISOString()
    })
  ).setMimeType(ContentService.MimeType.JSON);
}
