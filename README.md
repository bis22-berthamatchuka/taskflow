# TaskFlow

A task management system that shows managers which department is falling behind.

## Features
- Create, view, edit and delete tasks and departments
- Dashboard ranking departments by on-time completion
- Overdue and late tasks counted separately
- The dashboard is public; tasks and departments need a manager login
## How performance is measured
A task counts once it is finished or its deadline has passed.
On-time rate = tasks finished by the deadline / tasks counted.
Below 60% is "Underperforming". Departments with fewer than 3 counted tasks are not judged.

Limitation: this treats every task as equal in size and difficulty.

## Run it (Windows)
    python -m venv venv
    venv\Scripts\activate.bat
    pip install -r requirements.txt
    echo choose-a-password> password.txt
    flask --app app seed
    flask --app app run
Open http://127.0.0.1:5000 and log in with the password you put in `password.txt`.
Use Command Prompt, not PowerShell. Demo data is made up.

## Built with
Python, Flask, SQLite, HTML, CSS
