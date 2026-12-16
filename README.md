# TaskFlow

A task management system that shows managers which department is falling behind.
## Screenshots

![Dashboard](dashboard.png)
![Manager login](login.png)
![All tasks](task3.png)
![Overdue tasks](task2.png)
![Tasks finished on time](task1.png)
![Departments](departments.png)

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
After starting the app, open `http://127.0.0.1:5000` in your browser (this address only works on your own computer while the app is running) and log in with the password you put in `password.txt`.

## Built with
Python, Flask, SQLite, HTML, CSS
