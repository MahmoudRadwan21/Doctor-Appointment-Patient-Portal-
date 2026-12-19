# NFR-1: Performance & Load Testing Verification

To validate **NFR-1** (system response time under concurrent load must remain under `2000 ms`), a load test was executed using **Apache JMeter 5.6.3** against the local Flask server (`http://127.0.0.1:5000`). The test simulated **50 concurrent users** with a 10-second ramp-up period and 5 loops targeting the primary public routes (`/`, `/doctors`, `/login`, and `/register`).

## Test Configuration

| Parameter | Value |
| :--- | :--- |
| **Tool** | Apache JMeter 5.6.3 (Non-GUI CLI Mode) |
| **Target URL** | `http://127.0.0.1:5000` |
| **Concurrent Users (Threads)** | 50 |
| **Ramp-Up Period** | 10 seconds |
| **Loop Count** | 5 |
| **Response Time Threshold (NFR-1)** | <= 2000 ms |
| **Test Plan File** | `tests/performance/nfr1_performance_test.jmx` |
| **Raw Results File** | `tests/performance/nfr1_results.jtl` |
| **HTML Dashboard Report** | `docs/jmeter_report/index.html` |

## Test Results Summary (`nfr1_results.jtl`)

| Endpoint / Metric | Samples | FAIL | Error % | Avg (ms) | Min (ms) | Max (ms) | Median (ms) | 90th Pct (ms) | 95th Pct (ms) | 99th Pct (ms) | Throughput (req/s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Total (All Requests)** | **2000** | **0** | **0.00%** | **3.91** | **1** | **117** | **3.00** | **6.00** | **7.00** | **15.00** | **205.21** |
| GET Find a Doctor (`/doctors`) | 250 | 0 | 0.00% | 6.09 | 4 | 23 | 5.00 | 8.00 | 14.00 | 17.49 | 25.98 |
| GET Find a Doctor (`/doctors`)-0 | 250 | 0 | 0.00% | 2.74 | 1 | 11 | 2.00 | 3.00 | 6.00 | 10.00 | 25.99 |
| GET Find a Doctor (`/doctors`)-1 | 250 | 0 | 0.00% | 3.24 | 2 | 14 | 3.00 | 4.00 | 7.00 | 11.00 | 26.01 |
| GET Home Page (`/`) | 250 | 0 | 0.00% | 6.40 | 4 | 117 | 5.00 | 7.00 | 13.00 | 23.37 | 25.68 |
| GET Home Page (`/`)-0 | 250 | 0 | 0.00% | 2.79 | 1 | 91 | 2.00 | 3.00 | 5.00 | 10.94 | 25.69 |
| GET Home Page (`/`)-1 | 250 | 0 | 0.00% | 3.45 | 2 | 21 | 3.00 | 4.00 | 8.00 | 11.98 | 25.94 |
| GET Login Page (`/login`) | 250 | 0 | 0.00% | 3.16 | 2 | 16 | 3.00 | 4.00 | 6.00 | 11.49 | 26.02 |
| GET Register Page (`/register`) | 250 | 0 | 0.00% | 3.40 | 2 | 29 | 3.00 | 4.00 | 5.00 | 18.33 | 26.04 |

*(Note: `/` and `/doctors` triggered redirects, so JMeter recorded each sub-request separately (`-0`, `-1`), bringing the total logged samples in the Statistics table to 2,000 with a 100% pass rate.)*

## Verification Conclusion

* **Pass Rate:** **100% PASS** (`0` failed requests out of `2000` samples).
* **APDEX Score:** **1.000** across all endpoints (well within the `500 ms` toleration threshold).
* **Response Time:** Average response time was **`3.91 ms`**, 95th percentile was **`7.00 ms`**, and maximum recorded latency was **`117 ms`** — well below the **`2000 ms`** NFR-1 threshold.
* **Verdict:** **NFR-1 is satisfied.**


## Authenticated Flow Test (logged-in patient)

The first test above only covers public pages (`/` and `/doctors` redirect to `/login` for visitors). To measure the real pages, a second plan logs in as a patient (CSRF token extracted automatically) and requests the doctor search, a doctor profile, "My appointments" and the notification inbox. A content assertion on "My appointments" makes the test fail if the login does not succeed.

| Parameter | Value |
| :--- | :--- |
| **Tool** | Apache JMeter 5.6.3 (Non-GUI CLI Mode) |
| **Concurrent Users (Threads)** | 50 |
| **Ramp-Up Period** | 10 seconds |
| **Loop Count** | 5 (the cookies are cleared each loop, so every loop logs in again) |
| **Response Time Threshold (NFR-1)** | <= 2000 ms |
| **Test Plan File** | `tests/performance/nfr1_authenticated_test.jmx` |
| **Raw Results File** | `tests/performance/nfr1_auth_results.jtl` |

| Metric | Result |
| :--- | :---: |
| Top-level requests | 1500 |
| Samples in the results file (including internal redirects) | 2250 |
| Failed requests | 0 (0.00%) |
| Share of samples answered within 2000 ms | 100.00% |
| Average response time | 99 ms |
| 95th percentile | 429 ms |
| Maximum | 532 ms |
| Throughput | 117.5 requests/s |

**Verdict:** the requirement (at least 95% of requests within 2 seconds) is satisfied, with 100% of the samples within 2 seconds, also for the pages that need a login and query the database.

Command used:

    jmeter -n -t tests\performance\nfr1_authenticated_test.jmx -Jemail=<patient email> -Jpassword=<password> -Jspecialty_id=30 -Jdoctor_id=135 -l tests\performance\nfr1_auth_results.jtl