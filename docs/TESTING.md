

\# QueueCare – Software Testing Documentation



\## 1. Testing Overview



QueueCare includes automated tests implemented using Python's built-in `unittest` framework.



The tests verify patient workflows, administrator functionality, authentication, authorization, validation, and appointment management.



\## 2. Test Files



| File | Purpose |

|---|---|

| `tests/test\_patient\_flow.py` | Patient functionality |

| `tests/test\_admin.py` | Administrator functionality |



\## 3. Patient Module Tests



The patient test suite contains 13 tests.



The tests cover:



1\. Patient registration, login, logout, and profile updates.

2\. Registration validation errors.

3\. Invalid login cases.

4\. Patient dashboard and route redirection.

5\. Doctor directory and specialization filtering.

6\. Appointment booking and appointment history.

7\. Appointment input validation.

8\. Prevention of patient and doctor double booking.

9\. Appointment cancellation and rebooking.

10\. Appointment rescheduling and scheduling conflicts.

11\. Appointment ownership and status restrictions.

12\. Patient profile validation.

13\. CSRF protection and non-patient role restrictions.



\## 4. Administrator Module Tests



The administrator test suite contains 6 tests.



The tests cover:



1\. Administrator login and dashboard access.

2\. Prevention of unauthorized patient access.

3\. Prevention of unauthenticated access.

4\. Viewing the doctor directory.

5\. Updating doctor availability.

6\. Viewing appointment records.



\## 5. Test Environment



The automated tests use:



\- Python `unittest`

\- Flask test client

\- In-memory SQLite database

\- Test application configuration



Using an in-memory database keeps test data isolated from the application's regular database.



CSRF is disabled in the administrator test fixture to allow direct test-client POST requests. The patient test suite separately verifies CSRF protection.



\## 6. Running the Tests



From the project root directory, execute:



```powershell

.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v

```



\## 7. Latest Verified Results



| Test Suite | Passed |

|---|---:|

| Administrator tests | 6 |

| Patient tests | 13 |

| Total | 19 |



\*\*Overall result: 19 tests passed, 0 failures.\*\*



These results reflect the latest successful local test execution.



\## 8. Testing Conclusion



The patient and administrator modules passed their automated test suites.



Further integration testing is required after the remaining project modules are incorporated.



