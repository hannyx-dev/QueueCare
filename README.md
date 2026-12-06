

\# QueueCare â€“ Clinic Appointment and Queue Management System



QueueCare is a web-based Clinic Appointment and Queue Management System developed using Python, Flask, and MySQL.



The system aims to simplify clinic operations by providing patient appointment management, doctor directory access, user authentication, and administrative management.



\## Project Overview



QueueCare provides a centralized platform for managing clinic appointments and related activities.



\### Implemented Features



\*\*Authentication\*\*

\- Patient registration and login

\- Secure password hashing

\- Logout functionality

\- Role-based access control

\- CSRF protection



\*\*Patient Module\*\*

\- Patient dashboard

\- Profile management

\- Doctor directory

\- Doctor specialization filtering

\- Appointment booking

\- Appointment history

\- Appointment cancellation

\- Appointment rescheduling

\- Appointment validation

\- Prevention of duplicate bookings



\*\*Administrator Module\*\*

\- Administrator dashboard

\- System statistics

\- Doctor directory management

\- Doctor availability management

\- Appointment overview

\- Role-based administrator access



\## Technology Stack



| Technology | Purpose |

|---|---|

| Python 3.13 | Backend programming |

| Flask 3.1.3 | Web framework |

| Flask-Login | User authentication |

| Flask-SQLAlchemy | Database ORM |

| Flask-WTF | CSRF protection |

| MySQL 8 | Database |

| PyMySQL | MySQL connectivity |

| HTML | Frontend structure |

| CSS / Bootstrap | Interface styling |

| Jinja2 | Template rendering |



\## Project Structure



```text

QueueCare/

â”‚

â”œâ”€â”€ app/

â”‚   â”œâ”€â”€ admin/

â”‚   â”‚   â”œâ”€â”€ \_\_init\_\_.py

â”‚   â”‚   â””â”€â”€ routes.py

â”‚   â”‚

â”‚   â”œâ”€â”€ auth/

â”‚   â”‚   â”œâ”€â”€ \_\_init\_\_.py

â”‚   â”‚   â””â”€â”€ routes.py

â”‚   â”‚

â”‚   â”œâ”€â”€ models/

â”‚   â”‚   â”œâ”€â”€ \_\_init\_\_.py

â”‚   â”‚   â”œâ”€â”€ user.py

â”‚   â”‚   â”œâ”€â”€ doctor.py

â”‚   â”‚   â””â”€â”€ appointment.py

â”‚   â”‚

â”‚   â”œâ”€â”€ patients/

â”‚   â”‚   â”œâ”€â”€ \_\_init\_\_.py

â”‚   â”‚   â””â”€â”€ routes.py

â”‚   â”‚

â”‚   â”œâ”€â”€ templates/

â”‚   â”‚   â”œâ”€â”€ admin/

â”‚   â”‚   â”œâ”€â”€ auth/

â”‚   â”‚   â”œâ”€â”€ patient/

â”‚   â”‚   â””â”€â”€ patient\_dashboard.html

â”‚   â”‚

â”‚   â”œâ”€â”€ extensions.py

â”‚   â””â”€â”€ \_\_init\_\_.py

â”‚

â”œâ”€â”€ docs/

â”œâ”€â”€ tests/

â”‚   â”œâ”€â”€ test\_admin.py

â”‚   â””â”€â”€ test\_patient\_flow.py

â”‚

â”œâ”€â”€ config.py

â”œâ”€â”€ create\_admin.py

â”œâ”€â”€ init\_db.py

â”œâ”€â”€ run.py

â”œâ”€â”€ requirements.txt

â”œâ”€â”€ .gitignore

â””â”€â”€ README.md

```



\## Installation and Setup



\### 1. Clone the repository



```bash

git clone https://github.com/hannyx-dev/QueueCare.git

cd QueueCare

```



\### 2. Create a virtual environment



```bash

python -m venv .venv

```



Activate it on Windows:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



\### 3. Install dependencies



```bash

pip install -r requirements.txt

```



\### 4. Configure environment variables



Create a `.env` file in the project root directory.



Add the following configuration:



```env

SECRET\_KEY=your\_secret\_key

DB\_USER=your\_database\_user

DB\_PASSWORD=your\_database\_password

DB\_HOST=localhost

DB\_PORT=3306

DB\_NAME=queuecare\_db

FLASK\_DEBUG=false

```



Replace the placeholder values with your local configuration.



Never upload the `.env` file to GitHub.



\### 5. Initialize the database



Make sure your MySQL server is running.



Execute:



```bash

python init\_db.py

```



\### 6. Create an administrator account



Execute:



```bash

python create\_admin.py

```



Follow the prompts to enter the administrator's name, email, and password.



\### 7. Run the application



```bash

python run.py

```



Open the application at:



http://127.0.0.1:5000/



\## Application Routes



| Route | Description |

|---|---|

| `/` | Application entry point |

| `/auth/register` | Patient registration |

| `/auth/login` | User login |

| `/auth/logout` | User logout |

| `/patient/dashboard` | Patient dashboard |

| `/patient/profile` | Patient profile |

| `/patient/doctors` | Doctor directory |

| `/patient/appointments` | Patient appointments |

| `/admin/dashboard` | Administrator dashboard |

| `/admin/doctors` | Doctor management |

| `/admin/appointments` | Appointment overview |



\## Testing



The project includes automated unit and application-flow tests using Python's `unittest` framework.



Run all tests:



```bash

python -m unittest discover -s tests -v

```



Current verified test results:



\- 13 patient module tests passed.

\- 6 administrator module tests passed.

\- 19 total tests passed.



\## Project Members



\- Hanniya Ahmad

\- Zehra



\## Repository



GitHub: https://github.com/hannyx-dev/QueueCare



\## Development Status



The patient and administrator modules have been implemented and tested.



Doctor, receptionist, and queue-related functionality is part of the wider project integration work.
