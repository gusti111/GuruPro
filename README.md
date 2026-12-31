<!--
  GuruPro README
  Keep claims aligned with the implementation. Update this document whenever
  setup, supported features, architecture, or deployment behaviour changes.
-->

<div align="center">
  <img src="docs/assets/gurupro-mark.svg" width="112" height="112" alt="GuruPro open-book brand mark" />

  <h1>GuruPro</h1>
  <p><strong>Smart Academic Management</strong></p>
  <p>A desktop workspace for educators to organise classes, schedules, attendance, and academic reports.</p>

  <a href="https://github.com/gusti111/GuruPro">
    <img src="https://img.shields.io/badge/project-GuruPro-2563EB?style=for-the-badge&logo=github&logoColor=white" alt="GuruPro on GitHub" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Desktop-PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6 desktop application" />
  <img src="https://img.shields.io/badge/Backend-Flask-111827?style=for-the-badge&logo=flask&logoColor=white" alt="Flask backend" />
  <img src="https://img.shields.io/badge/Cloud-Firebase-FFCA28?style=for-the-badge&logo=firebase&logoColor=111827" alt="Firebase" />

  <br />

  <img
    src="https://capsule-render.vercel.app/api?type=waving&color=0:0F172A,55:1D4ED8,100:38BDF8&height=170&section=header&text=Teach%20with%20clarity.%20Manage%20with%20confidence.&fontSize=24&fontColor=F8FAFC&fontAlignY=42&animation=twinkling"
    width="100%"
    alt="Animated GuruPro blue gradient banner"
  />
</div>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#getting-started">Get started</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#security">Security</a> ·
  <a href="#contributing">Contributing</a>
</p>

---

## Overview

**GuruPro** is a Python desktop application built to help educators manage recurring academic work from one workspace. It brings class records, teaching schedules, attendance, reporting, and connected-device management into a structured desktop experience.

The project combines a **PySide6 desktop interface** with a **Flask API**. The API can run locally or be hosted through **Firebase Cloud Functions**, while Firebase services provide the cloud data and identity infrastructure.

### What GuruPro helps organise

| Area | Purpose |
| --- | --- |
| Classes | Maintain class information and student records. |
| Schedules | Review and organise teaching schedules. |
| Attendance | Record attendance for class sessions. |
| Reports | Review attendance summaries and export report files. |
| Connected devices | Pair supported remote clients using a QR-based workflow. |
| Account settings | Manage educator profile and account-related settings. |

> **Project scope:** GuruPro is currently documented as a desktop-first application with a local/cloud API architecture. Cloud deployment, external PWA availability, and production readiness depend on the corresponding environment and deployment configuration.

## Features

### Academic workspace

- **Dashboard** — a quick overview of teaching activity and attendance information.
- **Class management** — create, view, search, and filter classes; import student data from Excel.
- **Teaching schedules** — access schedule information from the application workspace.
- **Attendance management** — record attendance and review session records.
- **Academic reports** — filter report data and export supported Excel and PDF outputs.
- **QR device pairing** — connect supported remote clients and view paired devices.
- **Educator profile** — maintain profile details and update account settings.
- **Data backup** — export profile information to an Excel file.

### Interface and experience

GuruPro includes a custom splash screen with an academic visual sequence, theme-aware UI styling, and page transitions. The splash animation is rendered by the desktop application; it is separate from the animated decorative banner at the top of this README.

## Technology stack

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Desktop UI | Python, PySide6, Qt Designer UI files | Desktop interface and interaction |
| Application logic | Python controllers and services | Feature orchestration and business logic |
| Local API | Flask | Local HTTP API for desktop operations |
| Cloud API | Firebase Cloud Functions for Python | Hosted API deployment option |
| Authentication | Firebase Authentication | User identity and token-based authentication |
| Database | Cloud Firestore | Application data storage |
| File storage | Google Cloud Storage / Firebase Storage integration | File and profile asset storage |
| Data exchange | REST/JSON, JWT, Excel | API communication, session authentication, and spreadsheet workflows |

The pinned Python dependencies are maintained in `requirements.txt`. Cloud Functions have a separate dependency file at `functions/requirements.txt`.

## Architecture

GuruPro separates the desktop interface from the API layer. The desktop client communicates with the configured API endpoint; the API layer handles application operations and integration with Firebase services.

```mermaid
flowchart LR
    U[Educator] --> UI[GuruPro Desktop<br/>Python + PySide6]
    UI -->|HTTP / JSON| API{Configured API}
    API -->|Local mode| LOCAL[Flask API<br/>127.0.0.1:8080]
    API -->|Cloud mode| CF[Firebase Cloud Functions]
    LOCAL --> AUTH[Firebase Authentication]
    LOCAL --> DB[(Cloud Firestore)]
    LOCAL --> FILES[(Cloud Storage)]
    CF --> AUTH
    CF --> DB
    CF --> FILES
    DEVICE[Supported remote client] -. QR pairing workflow .-> UI
```

### Backend modes

| Mode | API location | Intended use |
| --- | --- | --- |
| Local (default) | `http://127.0.0.1:8080/api` | Development and local operation |
| Cloud | Firebase Cloud Functions URL | Hosted API operation after deployment |

In local mode, `main.py` checks whether the local API is already responding and can start the Flask backend in a background thread when needed. In cloud mode, the desktop application uses the URL supplied through `GURUPRO_API_URL`.

## Getting started

### 1. Prerequisites

- Python installed and available on your command line.
- Git.
- Windows is supported by the included `start_gurupro.bat` launcher.
- Access to the Firebase project and its required services for a fully connected environment.
- For local Firestore access, the required service-account credential must be supplied securely by the project administrator.

### 2. Clone the repository

```bash
git clone https://github.com/gusti111/GuruPro.git
cd GuruPro
```

### 3. Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows Command Prompt**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Configure local credentials

The local backend may require a Google service-account credential at:

```text
gurupro_remote/service_account.json
```

Obtain the credential through the project administrator and place it locally at the expected path. **Never commit service-account JSON files, private keys, access tokens, or other credentials to Git.**

The repository's `.gitignore` excludes the expected service-account file path and common local environment files. Verify that your credential is not staged before committing.

### 6. Run GuruPro

**Recommended — start the desktop application:**

```bash
python main.py
```

In the default local configuration, the application checks the API and attempts to start the local Flask backend automatically before presenting the login experience.

**Alternative — Windows launcher:**

```bat
start_gurupro.bat
```

The batch launcher starts `run_backend.py` in a separate terminal, waits briefly, and then starts the desktop application.

**Alternative — run the backend separately:**

```bash
python run_backend.py
```

Then, from another terminal:

```bash
python main.py
```

The desktop client uses the responding local API instance.

## Configuration

GuruPro reads its API base URL from the `GURUPRO_API_URL` environment variable. If the variable is not set, the application uses the local API URL defined in `config.py`.

### Local API (default)

```text
http://127.0.0.1:8080/api
```

### Cloud API

The configured Firebase project URL follows this form:

```text
https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api
```

Set the environment variable before launching the desktop application.

**Windows PowerShell**

```powershell
$env:GURUPRO_API_URL = "https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api"
python main.py
```

**Windows Command Prompt**

```bat
set GURUPRO_API_URL=https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api
python main.py
```

**macOS / Linux**

```bash
export GURUPRO_API_URL="https://us-central1-gurupro-app-bc6cc.cloudfunctions.net/api"
python main.py
```

To return to local mode, unset the environment variable or open a new terminal where it has not been set.

### Firebase Cloud Functions deployment

Cloud deployment requires an appropriately configured Firebase project, Firebase CLI access, the required billing configuration for the services in use, and deployment permissions.

From the repository root:

```bash
firebase login
firebase use gurupro-app-bc6cc
firebase deploy --only functions
```

After deployment, configure `GURUPRO_API_URL` to the deployed API URL and launch GuruPro.

> **Billing note:** Firebase Cloud Functions deployment may require the Firebase Blaze plan. Blaze is pay-as-you-go; review current Firebase pricing, quotas, and billing settings before deploying. Do not assume cloud usage is free.

## Security

GuruPro's API-oriented design is intended to keep privileged data operations on the backend rather than relying on trust in the desktop client.

Key security responsibilities include:

- **Authentication:** authenticate users and verify the identity token on protected API requests.
- **Authorization and ownership:** enforce user-level access rules on the server for records and operations.
- **Server-side validation:** validate incoming fields and uploaded content at the API boundary.
- **Credential separation:** keep service-account credentials and private secrets outside the client repository.
- **Transactional operations:** use consistent server-side workflows for multi-step account or data operations.
- **Abuse resistance and auditability:** apply appropriate request controls and record security-relevant events where implemented.

These are architectural responsibilities, not a blanket security certification. Review the current backend implementation, Firebase rules, deployment configuration, and test results before using the system with real personal or institutional data.

### Credential handling checklist

- Do not commit `service_account.json`, private keys, or production tokens.
- Do not place admin credentials in desktop code or distribute them with the application.
- Restrict Firebase API keys and enabled services according to the provider's recommendations.
- Use separate credentials and data for development and production.
- Rotate any credential that has been exposed.
- Review Firestore rules and server-side ownership checks before a production release.

## Project structure

The following is a high-level guide to the main project areas:

```text
GuruPro/
├── asset/                  # Application visual assets and icons
├── backend/                # Desktop-side backend/database integration
├── controllers/            # Feature controllers
├── services/               # Application service layer
├── ui/                     # UI resources, theme, icons, splash, and components
├── gurupro_remote/         # Local Flask API application
├── functions/              # Firebase Cloud Functions implementation
├── tests/                  # Automated tests
├── config.py               # API endpoint and client configuration
├── main.py                 # Desktop application entry point
├── run_backend.py          # Standalone local API launcher
├── start_gurupro.bat       # Windows launcher
├── requirements.txt        # Desktop / project Python dependencies
└── README.md               # Project documentation
```

## Troubleshooting

<details>
<summary><strong>GuruPro cannot connect to the local API</strong></summary>

1. Confirm that the virtual environment is active and dependencies are installed.
2. Run `python main.py` and inspect the terminal output for backend startup warnings.
3. Check whether another process is already using port `8080`.
4. If running the backend separately, start `python run_backend.py` and keep that terminal open.
5. Confirm that `GURUPRO_API_URL` is not unintentionally pointing to a cloud endpoint.

</details>

<details>
<summary><strong>Firestore access fails in local mode</strong></summary>

Check that the service-account file is present at `gurupro_remote/service_account.json`, belongs to the intended Firebase project, and has the required permissions. Do not paste credentials into an issue or public discussion.

</details>

<details>
<summary><strong>Cloud mode cannot reach the API</strong></summary>

Verify that Cloud Functions were deployed successfully, the configured URL matches the deployed function endpoint, the Firebase project is correct, and the required services and billing configuration are active.

</details>

<details>
<summary><strong>Python package installation fails</strong></summary>

Upgrade `pip`, confirm that the intended Python interpreter is active, and review the package installation output. Some pinned packages may have operating-system or Python-version constraints.

</details>

## Development and contribution

Contributions, bug reports, and focused improvement proposals are welcome.

1. Fork the repository.
2. Create a descriptive feature or fix branch.
3. Keep changes scoped and explain the reason for the change.
4. Run the relevant checks available in the project.
5. Open a pull request with a clear summary and testing notes.

When reporting a bug, include the operating system, Python version, steps to reproduce, expected behaviour, actual behaviour, and relevant redacted logs. Never include credentials or personal student/teacher data.

## Roadmap and documentation discipline

Potential areas for continued improvement include:

- More complete setup and deployment validation.
- Clearer end-user and administrator documentation.
- Expanded automated coverage for critical workflows.
- Additional accessibility and usability refinements.
- Verified screenshots and release notes for user-facing changes.

This list is a set of development directions, not a statement that these items are already implemented.

## License

A `LICENSE` file was not present at the repository root when this README update was prepared. Until a license is added by the project owner, permissions for reuse, modification, and redistribution should not be assumed.

---

<div align="center">
  <img src="docs/assets/gurupro-mark.svg" width="48" height="48" alt="" />
  <p><strong>GuruPro</strong><br />Make academic work more organised, one class at a time.</p>
  <sub>Built with Python, PySide6, Flask, and Firebase.</sub>
</div>
