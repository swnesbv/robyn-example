# Robyn Example

Async web application built with [Robyn](https://robyn.tech/) (≥ 0.88) and
[SQLAlchemy](https://www.sqlalchemy.org/) 2.1+ (asyncio).

## Features

- **Auth** — registration, login via JWT cookie (`HttpOnly`, `SameSite=Lax`),
  email verification, password reset, avatar upload (Pillow resize), account deletion.
- **Chat** — real-time WebSocket chat; author identity is verified server-side from JWT.
- **Schedule** — create schedules with time slots and book free slots.
- **DB** — PostgreSQL (`asyncpg`) or SQLite (`aiosqlite`); tables are created on startup,
  demo data is seeded once (idempotent). Shutdown only disposes the engine — data is kept.

## Requirements

- Python **3.11..3.14** (SQLAlchemy 2.1 minimum)
- `SQLAlchemy[asyncio]` extra is required (greenlet is no longer installed by default in 2.1)

## Quick Start

```bash
git clone https://github.com/swnesbv/robyn-example.git
cd robyn-example

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env             # edit SECRET and SMTP settings

python main.py