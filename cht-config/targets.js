/**
 * CHT Targets Configuration - Monthly performance goals and KPIs
 * for mental health screening, counseling, and medication adherence
 */

module.exports = [
  // Target 1: Screening Coverage
  {
    id: "mhgap_screening_coverage",
    title: "Mental Health Screening Coverage (PHQ-2/PHQ-9)",
    icon: "icon-screening",
    type: "count",
    goal: 80,
    appliesTo: "contacts",
    appliesToType: ["chw_area", "phc_clinic"],
    idType: "contact",
    passesIf: function(contact) {
      return (contact.reports || []).some(r => r.form === "mhgap_screening");
    },
    aggregationLevel: ["month"]
  },

  // Target 2: PHQ-9 Case Identification
  {
    id: "phq9_case_rate",
    title: "Moderate-Severe Depression Cases (PHQ-9 ≥10)",
    icon: "icon-depression",
    type: "count",
    goal: 15,
    appliesTo: "contacts",
    appliesToType: ["person"],
    idType: "contact",
    passesIf: function(contact) {
      const phq9Reports = (contact.reports || [])
        .filter(r => r.form === "mhgap_screening" && r.phq9_score >= 10);
      return phq9Reports.length > 0;
    },
    aggregationLevel: ["month", "quarter", "year"]
  },

  // Target 3: GAD-7 Case Identification
  {
    id: "gad7_case_rate",
    title: "Moderate-Severe Anxiety Cases (GAD-7 ≥10)",
    icon: "icon-anxiety",
    type: "count",
    goal: 12,
    appliesTo: "contacts",
    appliesToType: ["person"],
    idType: "contact",
    passesIf: function(contact) {
      const gad7Reports = (contact.reports || [])
        .filter(r => r.form === "mhgap_screening" && r.gad7_score >= 10);
      return gad7Reports.length > 0;
    },
    aggregationLevel: ["month", "quarter"]
  },

  // Target 4: Crisis Escalation Response
  {
    id: "crisis_escalation_rate",
    title: "Crisis Cases Escalated Within 5 Minutes",
    icon: "icon-crisis",
    type: "percent",
    goal: 95,
    appliesTo: "reports",
    appliesToType: ["crisis_escalation"],
    idType: "report",
    passesIf: function(contact, report) {
      if (!report || report.form !== "crisis_escalation") return false;
      const escalatedInTime = report.escalation_timestamp && 
        (report.escalation_timestamp - report.detection_timestamp) < (5 * 60 * 1000);
      return escalatedInTime === true;
    },
    aggregationLevel: ["month"]
  },

  // Target 5: Counseling Session Completion
  {
    id: "counseling_completion_rate",
    title: "30-Day Counseling Retention Rate",
    icon: "icon-counseling",
    type: "percent",
    goal: 70,
    appliesTo: "contacts",
    appliesToType: ["person"],
    idType: "contact",
    passesIf: function(contact) {
      const thirtyDaysAgo = Date.now() - (30 * 24 * 60 * 60 * 1000);
      const recentSessions = (contact.reports || [])
        .filter(r => r.form === "mhgap_counseling_session" && r.reported_date > thirtyDaysAgo);
      return recentSessions.length >= 2;  // At least 2 sessions in 30 days
    },
    aggregationLevel: ["month", "quarter"]
  },

  // Target 6: Medication Adherence
  {
    id: "medication_adherence_rate",
    title: "Medication Adherence (Daily Compliance)",
    icon: "icon-medication",
    type: "percent",
    goal: 80,
    appliesTo: "contacts",
    appliesToType: ["person"],
    idType: "contact",
    passesIf: function(contact) {
      const medicationReports = (contact.reports || [])
        .filter(r => r.form === "medication_adherence")
        .sort((a, b) => b.reported_date - a.reported_date)
        .slice(0, 7);  // Last 7 days
      
      if (medicationReports.length === 0) return false;
      
      const adherentDays = medicationReports.filter(r => r.took_medication === true).length;
      return (adherentDays / medicationReports.length) >= 0.8;
    },
    aggregationLevel: ["month"]
  },

  // Target 7: Stock Adequacy
  {
    id: "psychotropic_stock_adequacy",
    title: "Psychotropic Medication Stock (>30 days supply)",
    icon: "icon-stock",
    type: "percent",
    goal: 85,
    appliesTo: "contacts",
    appliesToType: ["phc_clinic", "psychiatric_hub"],
    idType: "contact",
    passesIf: function(contact) {
      const lastStockCheck = (contact.reports || [])
        .filter(r => r.form === "stock_check")
        .sort((a, b) => b.reported_date - a.reported_date)[0];
      
      return lastStockCheck && lastStockCheck.days_supply > 30;
    },
    aggregationLevel: ["month"]
  },

  // Target 8: Referral Completion
  {
    id: "referral_completion_rate",
    title: "Crisis Referral Follow-up Completion",
    icon: "icon-referral",
    type: "percent",
    goal: 90,
    appliesTo: "reports",
    appliesToType: ["crisis_escalation"],
    idType: "report",
    passesIf: function(contact, report) {
      if (!report || report.form !== "crisis_escalation") return false;
      const thirteenDaysAgo = Date.now() - (13 * 24 * 60 * 60 * 1000);
      
      // Check if referral was followed up within 13 days
      return report.referral_accepted === true && 
             report.followup_date && 
             report.followup_date < thirteenDaysAgo;
    },
    aggregationLevel: ["month"]
  },

  // Target 9: User Activity
  {
    id: "chw_app_usage",
    title: "CHW Active App Usage (Weekly)",
    icon: "icon-activity",
    type: "percent",
    goal: 75,
    appliesTo: "contacts",
    appliesToType: ["chw_area"],
    idType: "contact",
    passesIf: function(contact) {
      const sevenDaysAgo = Date.now() - (7 * 24 * 60 * 60 * 1000);
      const recentActivity = (contact.reports || [])
        .some(r => r.reported_date > sevenDaysAgo);
      return recentActivity;
    },
    aggregationLevel: ["month"]
  },

  // Target 10: Data Quality
  {
    id: "form_completion_rate",
    title: "Form Completion Rate (Full fields)",
    icon: "icon-quality",
    type: "percent",
    goal: 95,
    appliesTo: "reports",
    appliesToType: ["mhgap_screening", "crisis_escalation", "mhgap_counseling_session"],
    idType: "report",
    passesIf: function(contact, report) {
      if (!report) return false;
      const requiredFields = ["form", "reported_date", "reported_by"];
      return requiredFields.every(field => report[field] !== undefined && report[field] !== null);
    },
    aggregationLevel: ["month"]
  }
];
