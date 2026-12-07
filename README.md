# AfyaAkili - Community Mental Health Platform

**An open-source, offline-first mental health platform for Sub-Saharan Africa**

🏥 Built on **Community Health Toolkit (CHT)** | 📱 USSD/SMS Gateway | 🏛️ **DHIS2** Integration | 🔐 **HL7 FHIR R4** Compliant

## 🎯 Overview

AfyaAkili (Swahili: "Mental Health") is a Digital Public Good designed to bring evidence-based mental health screening and intervention to remote communities through:

- **USSD/SMS Triage** - PHQ-2/PHQ-9/GAD-7 screening via feature phones
- **Crisis Detection** - Item 9 self-harm ideation detection with <5-min escalation
- **Community Health Worker Integration** - CHT-based patient management
- **Privacy-First Design** - Zero psychiatric diagnosis on shared phones
- **National Reporting** - Automatic DHIS2 HMIS aggregation with PII stripping

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Git
- Make

### Setup & Launch

```bash
# Clone repository
git clone https://github.com/your-org/afya-akili.git
cd afya-akili

# Copy environment template
cp .env.example .env

# Start all services
make up

# Wait for services to stabilize
sleep 15

# Check health
make status

# View logs
make logs
```

### Services Running

```
✓ CouchDB         (5984)   - Patient data & CHT configuration
✓ PostgreSQL      (5432)   - FHIR resources & analytics
✓ Redis           (6379)   - Session management & caching
✓ RabbitMQ        (5672)   - Event messaging & queues
✓ Keycloak        (8080)   - OAuth2/OIDC identity provider
✓ USSD Gateway    (8001)   - USSD/SMS webhook handler
✓ Clinical Bridge (N/A)    - CHT event consumer
✓ DHIS2 Adapter   (N/A)    - ETL to national HMIS
```

## 📋 Project Structure

```
afya-akili/
├── docker-compose.yml              # Complete dev stack definition
├── .env.example                    # Environment variables template
├── Makefile                        # Operational commands
│
├── infra/                          # Infrastructure configuration
│   ├── couchdb/local.ini          # CouchDB 3.x optimization
│   └── postgres/init.sql          # FHIR database schema
│
├── cht-config/                     # CHT declarative configuration
│   ├── app_settings.json          # 4-tier facility hierarchy
│   ├── tasks.js                   # Automated workflows (5-min crisis, 14-day follow-up)
│   ├── targets.js                 # Monthly KPIs (screening coverage, adherence rate)
│   ├── contact-summary.templated.js # Patient profile cards with mental health badges
│   └── forms/app/                 # Form definitions
│       ├── mhgap_screening.json   # PHQ-2/PHQ-9/GAD-7 questions
│       └── crisis_escalation.json # Crisis triage & referral
│
├── services/
│   │
│   ├── ussd-gateway/              # Python FastAPI USSD service
│   │   ├── app/
│   │   │   ├── main.py           # Webhook endpoints & health checks
│   │   │   ├── state_machine.py  # Redis session manager (15-min TTL, Argon2 PIN)
│   │   │   ├── triage_engine.py  # Stepped PHQ assessment & Item 9 detection
│   │   │   ├── privacy_filter.py # Outbound SMS sanitizer (zero diagnosis leak)
│   │   │   └── config.py         # Settings
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   │
│   ├── clinical-bridge/           # Node.js/TypeScript event consumer
│   │   ├── src/
│   │   │   ├── index.ts          # RabbitMQ event handler
│   │   │   ├── cht_injector.ts   # Push referrals to CHT CouchDB
│   │   │   ├── crisis_dispatcher.ts # <5-min voice callback + supervisor alert
│   │   │   └── stock_monitor.ts  # Psychotropic buffer stock alerts
│   │   ├── Dockerfile
│   │   └── package.json
│   │
│   └── dhis2-adapter/            # Python ETL worker
│       ├── app/
│       │   ├── etl.py            # PII stripping, UUID->OrgUnit mapping
│       │   └── dhis2_client.py   # /api/dataValueSets pusher
│       ├── Dockerfile
│       └── requirements.txt
│
└── tests/
    ├── test_ussd_flow.py         # USSD PHQ-2/9, crisis, panic-wipe (9999)
    └── test_privacy_filter.py    # Zero psychiatric term leakage assertions
```

## 🏗️ Architecture

### Data Flow: Patient USSD Screening → Crisis Escalation

```
Patient (Feature Phone)
    ↓
    └─→ USSD *150*
        ↓
    ┌─→ USSD Gateway (FastAPI)
    │   - Parse USSD request
    │   - PHQ-2 → PHQ-9 stepped screen
    │   - Detect Item 9 self-harm risk
    │   - Triage to Tier 1/2/3
    │   ├─→ [Tier 1] Low risk → Provide psychoeducation, 1-month follow-up
    │   ├─→ [Tier 2] Moderate → Schedule PHC counseling within 7 days
    │   └─→ [Tier 3] Crisis → ESCALATE
    │       ├─→ <2 min: Auto-alert district supervisor (email + SMS)
    │       ├─→ <5 min: Voice callback to patient via MNO API
    │       └─→ Create referral record in CHT
    │           ↓
    │       Clinical Bridge (Node.js)
    │       - Consume RabbitMQ event (ReferralCreated, AcuteCrisisTriggered)
    │       - Inject referral into CHT CouchDB /api/v1/records
    │       - Track crisis callback response
    │       ↓
    │       CHT Core (Community Health Workers)
    │       - Receive alert notification
    │       - Contact patient/family
    │       - Schedule urgent facility visit
    │       - Record follow-up encounter
    │       ├─→ Patient data encrypted at rest
    │       └─→ Offline sync with hub facility
    │           ↓
    │       DHIS2 Adapter (Python ETL)
    │       - Consume aggregated metrics from CHT
    │       - Strip PII: Remove names, IDs, contacts
    │       - Hash MSISDN (SHA-256)
    │       - Map CHT UUIDs → DHIS2 OrgUnits
    │       - Push to /api/dataValueSets
    │       ↓
    │       DHIS2 (National HMIS)
    │       - Monthly mental health KPIs
    │       - Screening coverage, case detection rates
    │       - Referral completion rates
    │       - Stock-out alerts
    │       ↓
    │       District Mental Health Dashboard
    │       - Real-time performance monitoring
    │       - Resource allocation optimization
    │
    └─→ Privacy & Security Layer
        - Shared phone device detection
        - SMS sanitizer (removes "depression", "anxiety", "suicidal")
        - PII hashing (MSISDN → SHA-256)
        - Argon2id PIN encryption
        - Panic-wipe code (9999) erases all session data
        - Full audit trail (access logs, data modifications)
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Screening** | FastAPI (Python) | USSD/SMS webhook handler |
| **Session Management** | Redis | 15-min TTL session state, Argon2 PINs |
| **Patient Records** | CouchDB 3.x | CHT-compatible, offline-first replication |
| **Analytics** | PostgreSQL | FHIR resources, audit logs, stock levels |
| **Event Bus** | RabbitMQ | Asynchronous clinical workflows |
| **CHT Integration** | Community Health Toolkit | Community health worker app & configuration |
| **National Reporting** | DHIS2 | Ministry of Health HMIS |
| **IAM** | Keycloak | OAuth2/OIDC, role-based access |

## 📱 USSD Flow Example

### PHQ-2 Screening (Initial)
```
Incoming USSD: *150#

Response:
├─ "AfyaAkili - Screening
├─ Over the last 2 weeks:
├─ 1. Little interest in activities?
├─    0=Never, 1=Several days, 2=Half, 3=Every day
├─ Reply: 0-3"

User enters: 2
```

### PHQ-9 Full Assessment (If PHQ-2 ≥ 3)
```
Request:
├─ "2. Feeling down, depressed, or hopeless?
├─    0=Never, 1=Several days, 2=Half, 3=Every day
├─ Reply: 0-3"

[Continues through 9 items]

Item 9 (CRITICAL):
├─ "9. Thoughts that you would be better off dead
├─    or hurting yourself?
├─    0=Never, 1=Several days, 2=Half, 3=Every day
├─ Reply: 0-3"
```

### Crisis Detection & Escalation
```
If Item 9 ≥ 1:

IMMEDIATE RESPONSE:
├─ "🚨 URGENT CRISIS DETECTED
├─ Please call your clinic now:
├─ [CLINIC NAME]
├─ [PHONE]"

BACKEND (Async):
├─ <2 min: Send supervisor alert email/SMS
├─ <5 min: Initiate voice callback to patient
├─ Create CHT referral record
├─ Alert community health worker
```

### Shared Phone Safety
```
If patient has "shared phone" flag:

Outbound SMS will NOT contain:
❌ "depression", "anxiety", "suicidal"
❌ Specific diagnoses or PHQ-9 scores
❌ Medication names
❌ Psychiatric facility references

Instead:
✓ "Contact your health facility for help"
✓ "Take your medication as prescribed"
✓ Generic wellness guidance
```

## 🔐 Security & Privacy Features

### Session Security
- **15-minute TTL**: Sessions auto-expire, forcing re-authentication
- **Argon2id PIN**: 4-digit PIN encrypted with Argon2 (resistant to GPU attacks)
- **MSISDN Hashing**: Phone numbers stored as SHA-256 hashes
- **Shared Phone Detection**: Flags devices, applies SMS sanitization

### Data Privacy
- **PII Stripping**: ETL removes names, IDs, contacts before DHIS2 submission
- **Cryptographic MSISDN Hashing**: One-way mapping (phone → hash)
- **Panic-Wipe Code (9999)**: User can send SMS to delete all session data
- **Audit Logging**: Every access logged (who, when, what, from where)
- **End-to-End Encryption**: CHT messages encrypted in transit & at rest

### Outbound SMS Sanitizer
Prevents psychiatric diagnosis disclosure on shared devices:
```python
# Before (Original):
"You have depression (PHQ-9: 15). Take fluoxetine 20mg daily."

# After (Sanitized for shared phone):
"You have a **HEALTH_CONDITION**. Take your **MEDICATION** daily."
```

## 🧪 Testing

### Run USSD PHQ-2/9 Tests
```bash
make test-ussd
# Tests: Session creation, response storage, triage assessment, 
#        panic-wipe, Item 9 crisis detection
```

### Run Privacy Filter Tests
```bash
make test-privacy
# Tests: Psychiatric term removal, SMS length limits,
#        safe-window logic, audit logging
```

### Run Full Test Suite
```bash
docker-compose exec -T ussd-gateway pytest tests/ -v --cov
```

## 📊 Makefile Commands

```bash
make up              # Start all services
make down            # Stop all services
make restart         # Restart all services
make logs            # Follow all logs
make logs-ussd       # Follow USSD Gateway logs
make logs-bridge     # Follow Clinical Bridge logs
make status          # Show service health
make seed-cht        # Initialize CHT with sample data
make test-ussd       # Run USSD pytest suite
make test-privacy    # Run privacy filter tests
make sync-dhis2      # Trigger manual DHIS2 sync
make clean           # Remove all volumes (DESTRUCTIVE)
```

## 🌍 Deployment

### Local Development
```bash
make up
```

### Staging/Production
See [DEPLOYMENT.md](./DEPLOYMENT.md) for:
- Multi-region CouchDB replication
- Keycloak setup with district authentication
- DHIS2 integration configuration
- SSL/TLS certificate management
- Database backup strategies
- RabbitMQ clustering

## 📚 Documentation

- [ARCHITECTURE.md](./ARCHITECTURE.md) - Detailed system design
- [USSD_FLOW.md](./USSD_FLOW.md) - Step-by-step USSD protocol
- [CHT_CONFIG.md](./CHT_CONFIG.md) - Community Health Toolkit setup
- [FHIR_MAPPING.md](./FHIR_MAPPING.md) - HL7 FHIR R4 resource mappings
- [DHIS2_INTEGRATION.md](./DHIS2_INTEGRATION.md) - HMIS reporting guide
- [API.md](./API.md) - REST API endpoints

## 🤝 Contributing

This is an open-source Digital Public Good. Contributions are welcome!

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

Please read [CONTRIBUTING.md](./CONTRIBUTING.md) for details on our code of conduct and development process.

## 📄 License

This project is licensed under the **AGPL-3.0 License** - see [LICENSE](./LICENSE) file for details.

The AGPL-3.0 license ensures that any modifications or deployments remain open-source and benefit the global health community.

## 🙏 Acknowledgments

- **Community Health Toolkit (CHT)** - CHT team at Medic Mobile
- **Digital Public Goods Alliance** - For open-source health tools
- **World Health Organization (WHO)** - mhGAP intervention guide
- **Ministry of Health** partners across East Africa

## 📞 Contact & Support

- **GitHub Issues**: Report bugs and request features
- **Email**: hello@afya-akili.org
- **Slack Community**: [Join our workspace](https://afya-akili.slack.com)

---

**Built with ❤️ for mental health in Africa**
