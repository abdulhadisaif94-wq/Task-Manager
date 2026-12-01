![Python](https://shields.io)
![FastAPI](https://shields.io)
![Pydantic](https://shields.io)
![JWT](https://shields.io)


# Multi-User Task Manager API & Web App

A multi-user Task Manager built with **FastAPI**, **Pydantic v2**, and a dark glassmorphism frontend (`program.html`). Users can securely sign up, generate strong passwords, log in with JWT Bearer authentication, and manage their own personal tasks with filtering and priority sorting.

## Features

- **User Authentication & Security (`authentication.py`)**
  - Sign up and login with `OAuth2PasswordRequestForm` and HS256 JWT access tokens (`PyJWT`)
  - Salted SHA-256 password hashing with timing-safe verification (`secrets.compare_digest`)
  - Input sanitization & validation with Pydantic v2 (`@field_validator` and `@model_validator`)
  - Environment-based secret configuration using `pydantic-settings` (`key.env`)
  - Endpoint rate limiting with `slowapi` (`5/minute` on auth routes)
- **Cryptographic Password Generator (`passwordgen.py`)**
  - Uses Python's `secrets` module and `SystemRandom().shuffle()` to generate customizable strong passwords (`GET /password-generator`)
- **Task CRUD & Filtering (`main.py`)**
  - Create, read, full update (`PUT`), partial update (`PATCH` with `exclude_unset=True`), and delete tasks
  - Chained dependency guard (`Depends(task_exists)`) enforcing authentication (`401`), task existence (`404`), and user ownership (`403`)
  - Filter tasks by completion status, priority (`1–4`), or keyword search (`q`), plus priority sorting
  - Custom HTTP middleware measuring request latency (`X-Process-Time`)
- **Frontend UI (`program.html`)**
  - Single-page dark glassmorphism interface with one-click password generation, `localStorage` JWT handling, and live task management

<img width="1917" height="871" alt="Screenshot 2026-12-01 120251" src="https://github.com/user-attachments/assets/c5aca370-b618-4bea-aece-310bf69228cf" />
<img width="1916" height="873" alt="Screenshot 2026-12-01 120234" src="https://github.com/user-attachments/assets/bad55584-025a-4626-85da-e327185cc0a3" />


## Project Structure

```text
Task-Manager/
├── main.py              # FastAPI app, middleware, task models, and protected CRUD routes
├── authentication.py    # Auth router (/signup, /login, /me), JWT logic, hashing, & settings
├── passwordgen.py       # Cryptographically secure PasswordGenerator class
├── program.html         # Frontend UI served at GET /
└── key.env              # Local secret config (ignored by Git)
```

## Quick Start

### 1. Clone the repository & activate a virtual environment
```bash
git clone https://github.com
cd Task-Manager
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### 2. Install dependencies
```bash
pip install "fastapi[standard]" pyjwt pydantic-settings slowapi
```

### 3. Configure environment variables
Create a file named `key.env` in the root folder and add your secret key:
```env
SECRET_KEY=replace-this-with-a-long-random-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```
*(Tip: Generate a strong key with `python -c "import secrets; print(secrets.token_hex(32))"`)*

### 4. Run the server
```bash
fastapi dev main.py
```
- **Web App UI:** `http://127.0.0`
- **Interactive API Docs (Swagger):** `http://127.0.0docs`

## License
This project is licensed under the MIT License—see the [LICENSE](LICENSE) file for details.
