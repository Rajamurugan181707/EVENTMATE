# EVENTMATE
### Ramanujan Integer Partition-Based College Event Management System
> **"Plan Smart. Divide Better. Celebrate Together."**

- **Permanent Live Website (Render — Free Forever):** https://eventmate-ft8v.onrender.com
- **Teacher Portal (Full Access):** https://eventmate-ft8v.onrender.com/login/teacher
- **Student Portal (Limited Access):** https://eventmate-ft8v.onrender.com/login/student
- **Mirror (Railway):** https://eventmate-production-b169a123.up.railway.app

EVENTMATE is a full-stack Flask + SQLite web application built for college event planning and mathematics-based hackathon demonstrations. Its core identity is applying **Srinivasa Ramanujan's Integer Partition Function $p(n)$** and **constrained integer partitioning** to solve real campus event allocation problems: budgets, volunteer squads, and task workloads.

---

## Key Mathematical & Product Features

1. **Smart Budget Partitioner (Priority 1)**
   - Scales real event budgets (e.g., ₹5,000 in ₹500 units → $n=10$) into exact integer units.
   - Computes both unrestricted $p(n)$ and constrained practical allocations matching category counts and min/max expense bounds.
   - Interactive side-by-side comparison charts, balance scores, one-click save to database, actual spend tracking, and downloadable CSV reports.
2. **Volunteer Group Partitioner (Priority 2)**
   - Partitions $N$ volunteers (e.g., $N=8 \implies p(8)=22$) under practical team size and group count bounds.
   - One-click creation of `VolunteerGroups` and automatic assignment of volunteers, plus CSV roster export.
3. **Partition Visualizer (Priority 3)**
   - Interactive Ferrers / Young dot diagrams with Conjugate (Transpose) toggle.
   - Exact $p(n)$ via Euler's Pentagonal Number Theorem DP, Hardy–Ramanujan asymptotic formula comparison, Ramanujan congruence verifier ($5k+4$, $7k+5$, $11k+6$), $p(n)$ growth curve, and parts-count distribution chart.
4. **Task Partition Generator & Task Management**
   - Partitions event tasks across teams and tracks Pending, In Progress, and Completed deliverables.
5. **Constrained Partition Generator & Comparison Studio**
   - Explicitly contrasts unrestricted $p(n)$ with constrained $p_C(n)$ and compares up to 4 distributions side-by-side.
6. **Discover Ramanujan's Mathematics**
   - Student-friendly educational hub covering Ramanujan's life, generating function $\prod_{k\ge 1}(1-x^k)^{-1} = \sum p(n)x^n$, verified $p(1)\dots p(5)$ walkthroughs, and live interactive calculator.
7. **Complete College Event Management & RBAC**
   - Three roles: **Admin**, **Event Organizer**, and **Student**.
   - Event creation & approval workflow, search/filter, registration with confirmation codes, printable event summaries, venue management, notification center, dark mode, and 11 relational SQLite tables.

---

## Installation & Execution

### Prerequisites
- Python 3.10+ (tested on Python 3.14)

### 1. Install Dependencies
```bash
cd EVENTMATE
pip install -r requirements.txt
```

### 2. Run the Application
The app signs login cookies with `EVENTMATE_SECRET_KEY` and **refuses to start without it**.

Local development (PowerShell shown; the dev switch also fills in the demo logins below and a throwaway key):
```powershell
$env:FLASK_DEBUG = "true"
python app.py
```
Anywhere else (a server, Railway, Render), set these environment variables first:

| Variable | What it is |
| :--- | :--- |
| `EVENTMATE_SECRET_KEY` | Required. A long random string, for example `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `EVENTMATE_TEACHER_PASSWORD` | Password for the sample teacher accounts (`teacher@eventmate.edu`, `faculty@eventmate.edu`) |
| `EVENTMATE_STUDENT_PASSWORD` | Password for the sample student accounts (`student@eventmate.edu` and 7 more) |
| `EVENTMATE_SHOW_DEMO_LOGINS` | Optional. Set to `true` to show the sample emails and their current passwords, with one-click fill, on the login pages. Anyone can then sign in with them, so leave it off for a real deployment. |

Open your browser and visit: **http://127.0.0.1:5000**

### 3. Two Dedicated Login Portals (Sample accounts created on first run)
| Portal | URL | Access Level | Sample email |
| :--- | :--- | :--- | :--- |
| **Teacher Login Portal** | `/login/teacher` | **Full Access** (Events, Budgets, Volunteers, Tasks, Venues, Control Center) | `teacher@eventmate.edu` |
| **Student Login Portal** | `/login/student` | **Limited Access** (Register for Events, Join Volunteers, My Tasks, Visualizer & Ramanujan Hub) | `student@eventmate.edu` |

Their passwords are the two environment variables above and are applied on every start. With `FLASK_DEBUG=true` and no variables set, the dev passwords `Teacher@123` / `Student@123` are used and shown on the login pages. In production they are shown only when `EVENTMATE_SHOW_DEMO_LOGINS=true`, with the passwords from the variables above. If the variables are unset in production, the sample accounts get random passwords nobody knows.

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```
