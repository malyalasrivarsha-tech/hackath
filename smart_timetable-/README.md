# Smart AI Timetable Assistant

A full-stack web application for intelligent timetabling, goal setting, exam preparation, and performance analytics. Built with Flask, SQLite, and vanilla JavaScript with a modern Notion/Google Calendar–inspired UI.

## Features

- **Timetable**: Add subjects, tasks, deadlines, study duration. Daily, weekly, and calendar views. Drag-and-drop reschedule. Mark tasks complete.
- **Goals**: Short-term and long-term goals. System breaks long-term goals into weekly plans and short-term into daily tasks, then injects them into your timetable.
- **Auto-reschedule**: Missed or incomplete tasks are automatically moved to the next available slot (avoids exam days and sleep hours).
- **Exams**: Add exams with difficulty and importance. Generate revision plans; priority score = importance × difficulty / days remaining. Auto-add revision slots.
- **Analytics**: Completion rate, study hours per subject, productivity score, missed vs completed (Chart.js).

## Tech Stack

- **Backend**: Python Flask
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Database**: SQLite
- **Charts**: Chart.js
- **Design**: Responsive, soft gradients, DM Sans + JetBrains Mono

## Project Structure

```
smart_timetable/
├── app.py                 # Flask app, DB, API, intelligent logic
├── requirements.txt
├── database.db            # Created on first run
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── timetable.html
│   ├── goals.html
│   ├── exams.html
│   └── analytics.html
└── static/
    ├── css/style.css
    └── js/
        ├── main.js        # Theme, modals
        └── timetable.js   # Timetable views, task CRUD, drag-drop
```

## Setup & Run

1. **Create virtual environment (recommended)**

   ```bash
   cd smart_timetable
   python -m venv venv
   venv\Scripts\activate   # Windows
   # source venv/bin/activate  # macOS/Linux
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app**

   ```bash
   python app.py
   ```

4. Open **http://127.0.0.1:5000** in your browser.

On first run, the app creates `database.db` and seeds demo data (3 subjects, 2 exams, 2 goals, 10 tasks).

## API Overview

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/subjects` | GET, POST | List / create subjects |
| `/api/subjects/<id>` | PUT, DELETE | Update / delete subject |
| `/api/tasks` | GET, POST | List (optional range) / create tasks |
| `/api/tasks/<id>` | PUT, DELETE | Update / delete task |
| `/api/tasks/<id>/reschedule` | POST | Auto-reschedule task |
| `/api/goals` | GET, POST | List / create goals (generates plan) |
| `/api/goals/<id>` | PUT, DELETE | Update / delete goal |
| `/api/exams` | GET, POST | List / create exams |
| `/api/exams/<id>` | PUT, DELETE | Update / delete exam |
| `/api/exams/generate-plan` | POST | Add revision slots to timetable |
| `/api/analytics/summary` | GET | Completion, productivity, missed |
| `/api/analytics/productivity` | GET | Productivity score (query: days) |
| `/api/analytics/completion` | GET | Daily completion data |
| `/api/analytics/subject-hours` | GET | Study minutes per subject |

## Intelligence (Rule-based)

- **generate_goal_plan(goal_type, deadline, available_hours, goal_id, title, priority)**  
  Splits goals into daily (short-term) or weekly (long-term) tasks and returns task list; backend injects into DB.

- **auto_reschedule(task_id)**  
  Finds next free slot avoiding exams and 22:00–06:00; updates task.

- **generate_exam_preparation_plan()**  
  Uses priority_score = importance × difficulty / days_remaining; adds revision tasks up to a cap.

- **calculate_productivity_score(user_id, days)**  
  (completed / total) × consistency_factor over the period.

Code is structured so a real AI model can be plugged in later.

## Extra Features

- **Dark mode**: Toggle in sidebar; preference stored in localStorage.
- **Motivational messages**: Random tip on dashboard.
- **Responsive layout**: Sidebar collapses on small screens.

## License

MIT.
