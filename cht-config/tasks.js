/**
 * CHT Tasks Configuration - Automated workflows for mental health screening,
 * crisis detection, and clinical follow-up
 */

module.exports = [
  // Task 1: PHQ-9/PHQ-2 Screening (Patient-Initiated via USSD)
  {
    name: "mhgap_screening_reminder",
    title: "mhGAP Mental Health Screening",
    icon: "icon-form",
    appliesTo: "reports",
    appliesToType: ["mhgap_screening"],
    appliesIf: function() {
      return true;
    },
    actions: [
      {
        type: "report",
        form: "mhgap_assessment",
        label: "Complete Assessment"
      }
    ],
    resolvedIf: function(contact, report, event, dueDate) {
      const doc = report || contact;
      return doc.mhgap_complete === true;
    }
  },

  // Task 2: 5-Minute Crisis Review (Automated for Item 9 Positive)
  {
    name: "item9_crisis_assessment",
    title: "🚨 Crisis Assessment Required - Item 9 Positive",
    icon: "icon-warning",
    appliesTo: "contacts",
    appliesToType: ["person"],
    appliesIf: function(contact) {
      const latestObservation = (contact.reports || [])
        .filter(r => r.item9_selfharm_risk === true)
        .sort((a, b) => b.reported_date - a.reported_date)[0];
      
      if (!latestObservation) return false;
      
      const fiveMinutesAgo = Date.now() - (5 * 60 * 1000);
      return latestObservation.reported_date > fiveMinutesAgo;
    },
    actions: [
      {
        type: "report",
        form: "crisis_escalation",
        label: "Start Crisis Escalation"
      }
    ],
    resolvedIf: function(contact, report, event, dueDate) {
      return report && report.crisis_escalation_complete === true;
    },
    priority: "high"
  },

  // Task 3: 14-Day mhGAP Counseling Follow-up
  {
    name: "mhgap_counseling_followup",
    title: "mhGAP Counseling Session Follow-up",
    icon: "icon-care",
    appliesTo: "contacts",
    appliesToType: ["person"],
    appliesIf: function(contact) {
      const lastCounseling = (contact.reports || [])
        .filter(r => r.form === "mhgap_counseling_session")
        .sort((a, b) => b.reported_date - a.reported_date)[0];
      
      if (!lastCounseling) return false;
      
      const fourteenDaysAgo = Date.now() - (14 * 24 * 60 * 60 * 1000);
      return lastCounseling.reported_date < fourteenDaysAgo;
    },
    dueDate: function(contact, report, event) {
      return new Date(Date.now() + (14 * 24 * 60 * 60 * 1000));
    },
    actions: [
      {
        type: "report",
        form: "mhgap_counseling_session",
        label: "Record Counseling Session"
      }
    ],
    resolvedIf: function(contact, report, event, dueDate) {
      const thirtyDaysFromNow = new Date(Date.now() + (30 * 24 * 60 * 60 * 1000));
      return report && report.reported_date > dueDate && report.reported_date < thirtyDaysFromNow;
    }
  },

  // Task 4: Medication Stock Alert (Low Buffer Stock)
  {
    name: "psychotropic_stock_alert",
    title: "⚠️ Psychotropic Medication Stock Low (<14 days)",
    icon: "icon-stock",
    appliesTo: "contacts",
    appliesToType: ["phc_clinic", "psychiatric_hub"],
    appliesIf: function(contact) {
      // This would be queried from the analytics.stock_levels table
      // For simulation, return true if stock_check report exists and shows low stock
      const lastStockCheck = (contact.reports || [])
        .filter(r => r.form === "stock_check")
        .sort((a, b) => b.reported_date - a.reported_date)[0];
      
      return lastStockCheck && lastStockCheck.days_supply < 14;
    },
    priority: "high",
    actions: [
      {
        type: "report",
        form: "stock_replenishment_order",
        label: "Place Replenishment Order"
      }
    ],
    resolvedIf: function(contact, report, event, dueDate) {
      return report && report.stock_replenishment_complete === true;
    }
  },

  // Task 5: Monthly Reporting Deadline
  {
    name: "monthly_mental_health_report",
    title: "📊 Monthly Mental Health Performance Report",
    icon: "icon-report",
    appliesTo: "contacts",
    appliesToType: ["phc_clinic", "psychiatric_hub", "chw_area"],
    appliesIf: function(contact) {
      const today = new Date();
      const isLastWeekOfMonth = today.getDate() > 23;
      
      const lastReport = (contact.reports || [])
        .filter(r => r.form === "monthly_mh_report")
        .sort((a, b) => b.reported_date - a.reported_date)[0];
      
      if (!lastReport) return isLastWeekOfMonth;
      
      const lastReportMonth = new Date(lastReport.reported_date).getMonth();
      const currentMonth = today.getMonth();
      
      return isLastWeekOfMonth && lastReportMonth < currentMonth;
    },
    dueDate: function(contact, report, event) {
      const today = new Date();
      const lastDayOfMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0);
      return lastDayOfMonth;
    },
    actions: [
      {
        type: "report",
        form: "monthly_mh_report",
        label: "Submit Monthly Report"
      }
    ],
    resolvedIf: function(contact, report, event, dueDate) {
      return report && report.reported_date.getMonth() === dueDate.getMonth();
    }
  }
];
