/**
 * CHT Contact Summary - Patient profile cards with mental health context
 * Displays PHQ-9/GAD-7 scores, triage tier, and shared-phone warnings
 */

const getLatestObservation = (reports, formName) => {
  return (reports || [])
    .filter(r => r.form === formName)
    .sort((a, b) => new Date(b.reported_date) - new Date(a.reported_date))[0];
};

const calculateScore = (responses) => {
  if (!responses) return 0;
  return Object.values(responses).reduce((sum, val) => sum + (parseInt(val) || 0), 0);
};

const getTrigeTier = (phq9Score, gad7Score, item9SelfHarm) => {
  if (item9SelfHarm) return { tier: 3, label: "🚨 CRISIS", color: "#d32f2f", urgent: true };
  if (phq9Score >= 20 || gad7Score >= 20) return { tier: 3, label: "HIGH RISK", color: "#f57c00" };
  if (phq9Score >= 10 || gad7Score >= 10) return { tier: 2, label: "MODERATE", color: "#fbc02d" };
  return { tier: 1, label: "LOW RISK", color: "#388e3c" };
};

module.exports = {
  filters: {
    defaults: true,
    types: ["person"]
  },
  context: {
    pregnant: false,
    previousPregnancies: false,
    chwVisitedRecently: false,
    under5Child: false,
    activePregnancy: false,
    sortByLastVisitDate: false,
    sortByLastContactDate: false,
    sortByName: true
  },
  cards: [
    {
      label: "contact.profile",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-person",
      fields: [
        {
          label: "Name",
          value: `${contact.first_name || ""} ${contact.last_name || ""}`,
          width: 12
        },
        {
          label: "Phone",
          value: contact.phone,
          width: 6
        },
        {
          label: "Sex/Gender",
          value: contact.sex || contact.gender,
          width: 6
        },
        {
          label: "Date of Birth",
          value: contact.date_of_birth,
          width: 6
        },
        {
          label: "Age",
          value: utils.calcAge(contact.date_of_birth),
          width: 6
        }
      ]
    },
    {
      label: "Mental Health Assessment",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-screening",
      fields: function(contact, utils) {
        const phq9Report = getLatestObservation(contact.reports, "mhgap_screening");
        const phq9Score = phq9Report ? calculateScore(phq9Report.phq9_responses) : null;
        const gad7Score = phq9Report ? calculateScore(phq9Report.gad7_responses) : null;
        const item9SelfHarm = phq9Report ? phq9Report.item9_suicidal_ideation === true : false;
        
        const triageInfo = getTrigeTier(phq9Score || 0, gad7Score || 0, item9SelfHarm);
        
        const fields = [
          {
            label: "Triage Status",
            value: `${triageInfo.label}`,
            width: 12,
            icon: triageInfo.urgent ? "icon-warning" : undefined
          }
        ];
        
        if (phq9Score !== null) {
          fields.push({
            label: "PHQ-9 Score",
            value: `${phq9Score}/27 ${phq9Score >= 10 ? "⚠️" : "✓"}`,
            width: 6
          });
        }
        
        if (gad7Score !== null) {
          fields.push({
            label: "GAD-7 Score",
            value: `${gad7Score}/21 ${gad7Score >= 10 ? "⚠️" : "✓"}`,
            width: 6
          });
        }
        
        if (phq9Report) {
          fields.push({
            label: "Last Assessment",
            value: utils.formatDate(phq9Report.reported_date),
            width: 12
          });
        }
        
        if (item9SelfHarm) {
          fields.push({
            label: "🚨 Self-Harm Risk Detected",
            value: "IMMEDIATE ESCALATION REQUIRED",
            width: 12
          });
        }
        
        return fields;
      }
    },
    {
      label: "Shared Phone Warning",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-alert",
      appliesIf: function(contact) {
        return contact.shared_phone === true;
      },
      fields: [
        {
          label: "⚠️ Shared Phone Device",
          value: "SMS messages will not contain diagnosis or sensitive health data",
          width: 12
        }
      ]
    },
    {
      label: "Recent Counseling",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-care",
      fields: function(contact, utils) {
        const counselingReport = getLatestObservation(contact.reports, "mhgap_counseling_session");
        
        if (!counselingReport) {
          return [{
            label: "Status",
            value: "No counseling sessions recorded",
            width: 12
          }];
        }
        
        return [
          {
            label: "Last Session Date",
            value: utils.formatDate(counselingReport.reported_date),
            width: 6
          },
          {
            label: "Provider",
            value: counselingReport.provider_name || "Unknown",
            width: 6
          },
          {
            label: "Duration (minutes)",
            value: counselingReport.session_duration_minutes || "Not recorded",
            width: 6
          },
          {
            label: "Topics Covered",
            value: (counselingReport.topics || []).join(", ") || "Not recorded",
            width: 12
          }
        ];
      }
    },
    {
      label: "Medication Adherence",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-medication",
      fields: function(contact, utils) {
        const adherenceReports = (contact.reports || [])
          .filter(r => r.form === "medication_adherence")
          .sort((a, b) => new Date(b.reported_date) - new Date(a.reported_date))
          .slice(0, 7);
        
        if (adherenceReports.length === 0) {
          return [{
            label: "Status",
            value: "No adherence data recorded",
            width: 12
          }];
        }
        
        const adherentDays = adherenceReports.filter(r => r.took_medication === true).length;
        const compliancePercent = Math.round((adherentDays / adherenceReports.length) * 100);
        
        return [
          {
            label: "7-Day Compliance Rate",
            value: `${compliancePercent}% (${adherentDays}/${adherenceReports.length} days)`,
            width: 12
          },
          {
            label: "Status",
            value: compliancePercent >= 80 ? "✓ Good adherence" : "⚠️ Needs improvement",
            width: 12
          }
        ];
      }
    },
    {
      label: "Referral History",
      appliesToType: "person",
      showHeader: true,
      headerIcon: "icon-referral",
      fields: function(contact, utils) {
        const referrals = (contact.reports || [])
          .filter(r => r.form === "crisis_escalation")
          .sort((a, b) => new Date(b.reported_date) - new Date(a.reported_date))
          .slice(0, 1);
        
        if (referrals.length === 0) {
          return [{
            label: "Status",
            value: "No referrals on record",
            width: 12
          }];
        }
        
        const latestReferral = referrals[0];
        return [
          {
            label: "Latest Referral",
            value: utils.formatDate(latestReferral.reported_date),
            width: 6
          },
          {
            label: "Status",
            value: latestReferral.referral_status || "Pending",
            width: 6
          },
          {
            label: "Referred to",
            value: latestReferral.referred_to_facility || "Not recorded",
            width: 12
          }
        ];
      }
    }
  ]
};
