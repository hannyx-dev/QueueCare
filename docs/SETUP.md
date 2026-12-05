

\# QueueCare – Installation and Setup Guide



\## 1. Prerequisites



Install the following software:



\- Python 3.13

\- MySQL Server 8

\- Git

\- Visual Studio Code or another code editor



\## 2. Clone the Repository



```bash

git clone https://github.com/hannyx-dev/QueueCare.git

cd QueueCare

```



\## 3. Set Up the Python Environment



Create a virtual environment:



```bash

python -m venv .venv

```



Activate it on Windows PowerShell:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install project dependencies:



```bash

pip install -r requirements.txt

```



\## 4. Database Configuration



Start the MySQL service.



Create the project database if it does not already exist:



```sql

CREATE DATABASE queuecare\_db;

```



Configure the database credentials through the `.env` file.



Example:



```env

SECRET\_KEY=replace\_with\_a\_secret\_key

DB\_USER=your\_database\_user

DB\_PASSWORD=your\_database\_password

DB\_HOST=localhost

DB\_PORT=3306

DB\_NAME=queuecare\_db

FLASK\_DEBUG=false

```



The application reads these variables through `python-dotenv`.



\## 5. Database Initialization



Run:



```bash

python init\_db.py

```



The application uses Flask-SQLAlchemy to create the database tables defined by its models.



\## 6. Administrator Account Creation



Run:



```bash

python create\_admin.py

```



Enter the requested administrator information when prompted.



The administrator account is assigned the administrator role.



\## 7. Start the Application



Run:



```bash

python run.py

```



Visit:



http://127.0.0.1:5000/



\## 8. Running Tests



Run the complete automated test suite:



```bash

python -m unittest discover -s tests -v

```



The tests use an in-memory SQLite database and do not require the production MySQL database.



\## 9. Security Notes



\- Keep database credentials inside `.env`.

\- Do not commit `.env` to GitHub.

\- Use strong administrator passwords.

\- Keep debug mode disabled outside development.

\- The application uses password hashing and CSRF protection.



