

\# QueueCare – System Architecture



\## 1. Architecture Overview



QueueCare follows a modular Flask application structure.



The application separates authentication, patient functionality, administrator functionality, database models, and HTML templates.



The Flask application factory initializes the application and registers its blueprints.



\## 2. Main Components



\### Authentication Module



Location: `app/auth/`



Responsibilities:



\- Patient registration

\- User login and logout

\- Password verification

\- Role-based redirection

\- Authentication integration



\### Patient Module



Location: `app/patients/`



Responsibilities:



\- Patient dashboard

\- Profile management

\- Doctor directory

\- Doctor specialization filtering

\- Appointment booking

\- Appointment cancellation

\- Appointment rescheduling

\- Appointment history



\### Administrator Module



Location: `app/admin/`



Responsibilities:



\- Administrator dashboard

\- System statistics

\- Doctor availability management

\- Appointment overview

\- Administrator-only access control



\### Database Models



Location: `app/models/`



The application currently contains the following models:



\*\*User\*\*

\- Stores user information.

\- Stores email and password hash.

\- Defines the user's role.

\- Tracks account activation.



\*\*Doctor\*\*

\- Stores doctor information.

\- Includes specialization and qualifications.

\- Stores consultation fees and contact details.

\- Tracks doctor availability.



\*\*Appointment\*\*

\- Stores appointment information.

\- Connects patients with doctors.

\- Stores appointment dates and times.

\- Tracks appointment status and queue number.



\## 3. Application Factory



The `create\_app()` function in `app/\_\_init\_\_.py`:



1\. Creates the Flask application.

2\. Loads configuration.

3\. Initializes database extensions.

4\. Initializes login management.

5\. Initializes CSRF protection.

6\. Registers the authentication blueprint.

7\. Registers the patient blueprint.

8\. Registers the administrator blueprint.

9\. Defines the application entry route.



\## 4. Database Relationships



The current database design includes:



\- A user can have multiple appointments.

\- A doctor can have multiple appointments.

\- Each appointment belongs to one patient.

\- Each appointment belongs to one doctor.



The appointment model uses foreign keys to connect users and doctors.



\## 5. Authentication and Authorization



Flask-Login manages authenticated user sessions.



Passwords are stored as hashes rather than plain text.



The administrator module uses an authorization decorator to restrict administrator routes.



Patient and administrator users are redirected to their respective dashboards after login.



\## 6. Application Flow



1\. A user opens the application.

2\. The user accesses the login or registration page.

3\. The authentication module validates credentials.

4\. The application identifies the user's role.

5\. The user is redirected to the appropriate dashboard.

6\. The user accesses permitted application functionality.

7\. Database operations are performed through SQLAlchemy.



\## 7. Technology Architecture



| Layer | Technology |

|---|---|

| Presentation | HTML, CSS, Bootstrap, Jinja2 |

| Application | Python and Flask |

| Authentication | Flask-Login |

| Security | Flask-WTF |

| ORM | Flask-SQLAlchemy |

| Database | MySQL |

| Database Driver | PyMySQL |



\## 8. Future Integration



The wider QueueCare project also includes doctor, receptionist, and queue management functionality.



These modules must be integrated and tested with the existing patient and administrator modules before the complete system can be considered finalized.



