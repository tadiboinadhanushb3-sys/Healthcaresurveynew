
# COMMUNITY SERVICE PROJECT REPORT

## HEALTHCARE 360 – Community Health Awareness & Chronic Disease Prevention System

### Project Topic
A Community Survey on Chronic Diseases and Preventive Healthcare Practices in Powerpet, Eluru, Andhra Pradesh.

### Abstract
HEALTHCARE 360 is a secure web application for collecting anonymous community survey information and presenting preventive healthcare awareness. It uses Flask and SQLite, and calculates statistics and chart data only from records entered into the database. The local demonstration is preloaded with clearly labeled synthetic illustrative responses; these are not represented as community findings.

### Problem Statement
Community-level chronic disease awareness and preventive practices are difficult to assess consistently without a simple, structured and privacy-conscious survey system.

### Objectives
- Collect anonymous demographic, lifestyle and preventive healthcare responses.
- Support volunteers and authorized administrators.
- Visualize responses without inventing field findings.
- Produce CSV and PDF summaries.
- Provide medically responsible education.

### Proposed System
The application provides account registration, role-based authentication, a multi-section survey, dashboard analytics, record management, report exports and awareness resources. Its 36 synthetic demo records provide non-empty charts for a demonstration and are visibly classified separately from real survey submissions.

### Technology Stack
HTML5, CSS3, JavaScript, Bootstrap 5, Flask, SQLite, Chart.js, Font Awesome and ReportLab.

### System Modules
Authentication, dashboard, survey, analytics, record management, awareness, reporting, user administration and profile/activity views.

### Database
SQLite tables store users, survey responses and activity logs. Survey records remain in `instance/healthcare.db`; the `is_demo` flag identifies synthetic demo responses.

### Testing
Testing covers protected routes, database initialization, login CSRF behavior, survey submission, editing, deletion, exports and responsive browser views.

### Limitations
The reset-password workflow requires administrator assistance. The application is suitable for local CSP demonstration and needs HTTPS and operational backup procedures for public deployment.

### Conclusion
HEALTHCARE 360 demonstrates a complete database-driven Community Service Project workflow for responsible survey collection and preventive healthcare awareness.
