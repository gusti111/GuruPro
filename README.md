# GuruPro

**GuruPro** is a modern, secure desktop application designed for educators to simplify classroom management, attendance tracking, and professional activities. Built with **Python** and **Firebase**.

## 🚀 How to Run

### Mode 1: Local Backend (default, no cloud deployment)

Simply run one command:
`ash
python main.py
`
The application automatically starts the local backend API (http://127.0.0.1:8080/api) before opening the login window. Closing the application also gracefully stops the backend - no orphaned processes.
Alternatively, you can run:
- start_gurupro.bat (Windows) - One-click launcher
- python run_backend.py in a separate terminal if you want the backend to run independently (e.g., for API development)

### Mode 2: Cloud Backend (Firebase Cloud Functions)

1. Upgrade your Firebase project to the **Blaze** plan (pay-as-you-go) at:
   https://console.firebase.google.com/project/gurupro-app-bc6cc/usage/details
2. Deploy the backend:
`ash
firebase deploy --only functions
`
3. Point the client to the Cloud URL:
`ash
set GURUPRO_API_URL=https://us-central1-gurupo-app-bc6cc.cloudfunctions.net/api
python main.py
`
(Or change _DEFAULT_BASE_URL in config.py)

> **Note:** In cloud mode, python main.py does **not** run a local backend. Server availability is validated at login.
> **Note:** Cloud Functions are ready under the unctions/ folder (entry point: unctions/main.py + unctions/flask_api/ package).

## ✨ Key Features

- **Interactive Dashboard:** A concise view of today's teaching schedule and key statistics, including overall student attendance percentage.
- **Class Management:** Create, view, and manage multiple classes with ease. Filter and search classes by semester or name. Import student lists from Excel files in the background so the UI remains responsive.
- **Attendance Tracking:** Record student attendance for each class session. View detailed attendance reports and summaries.
- **Remote Control (QR Code):** Connect mobile devices (PWA) by scanning a QR code to act as a remote. View and manage connected devices.
- **User Profile Management:** Update personal information (Name, NIP, Subject). Change account password. Export profile data to Excel as a backup.

## 💻 Technology Stack

- **Desktop Client:** Python with **PyQt6** for the graphical user interface.
- **Backend:** Serverless Google Cloud Functions written in Python.
- **Database:** Google **Firestore** (NoSQL).
- **Authentication:** Firebase Authentication (JWT-based).
- **File Storage:** Google Cloud Storage for secure file uploads (e.g., profile pictures).

## 🛡️ Security Architecture

This application is built with a **security-first mindset**, transitioning from a vulnerable architecture to a modern, layered defense model.

1. **Zero-Trust Client:** The desktop application has **no direct database access**. It contains no admin credentials or sensitive keys.
2. **Centralized API Gateway:** All actions (creating classes, storing attendance, etc.) are performed by sending authenticated requests to a secure backend API (Cloud Functions).
3. **JWT-Based Authorization:** Every backend request is verified using a short-lived JSON Web Token (JWT) obtained at login, ensuring only authenticated users can perform actions.
4. **Data Ownership Enforcement:** The backend strictly enforces data ownership. A user can **only** access or modify their own data (e.g., Teacher A cannot view or delete Class B's data).
5. **Server-Side Validation & Sanitization:** All client-submitted data - especially file uploads - is rigorously validated and sanitized on the server to prevent script injection and dangerous file uploads.
6. **Transactional Integrity:** Critical processes (e.g., user registration) are transactional. If any step fails (e.g., profile creation fails after authentication), the entire process is rolled back to prevent inconsistent or orphaned data.
7. **Layered Defense (Defense in Depth):** Additional security measures are applied on the backend, including:
   - **Rate Limiting:** Prevents abuse of resource-intensive endpoints.
   - **Immutable Field Protection:** Prevents privilege escalation by trying to modify critical fields like 
ole or owner_uid.
   - **Security Audit Logging:** Logs critical security events for monitoring and investigation.

## 📁 Project Structure

`
gurupro/
├── main.py                 # Entry point (launches UI & backend)
├── start_gurupro.bat       # Windows launcher
├── requirements.txt        # Python dependencies
├── config.py               # Configuration (API URL, etc.)
├── controllers/            # Backend API controllers
├── services/               # Business logic
├── backend/                # Local backend utilities
├── functions/              # Firebase Cloud Functions
├── ui/                     # PyQt6 UI files & logic
├── tests/                  # Unit & integration tests
└── README.md
`

## 🤝 Contributing

Contributions, bug reports, and feature requests are welcome. Please open an issue or submit a pull request.

## 📄 License

This project is licensed under the **MIT License** - see the LICENSE file for details.
