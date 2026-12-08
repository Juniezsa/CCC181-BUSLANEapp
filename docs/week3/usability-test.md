# Usability test

## Test setup
- **Date:**  December 01, 2026
- **Tester:** Student, 21
- **Matches persona:** Oberin Dallas (Person Waiting) for Tasks 1 and 2; Christian Gomes (Staff Member) role-played for Task 3
- **Device:** iphone
- **Services tested:** Bus queue booking, staff dashboard
- **Recording or screenshots:** No recording. One photo taken during test, with the tester's permission, shown below.

proof of test
![proof of test](images/usabilitytest-Persona1.jpg)

## Task 1: "You just arrived. Get in line for [service]."
- **Finished?** yes
- **Time:** about 30 seconds
- **Hesitated at / said / surprised me:**  The tester picked a Bus and Stops combination that does not exist, then had to choose again.
- **Persona rule:** "Because Oberin wants to be in line before he leaves his boarding house, my interface must let him join the queue for a specific bus in two or three taps and immediately give him a ticket number." This held up only partly. The tester got a ticket in about 30 seconds, but the invalid Bus and Stops choice forced extra taps, so joining was not as quick as the rule asks.


## Task 2: "How many people are ahead of you? What is your number?"
- **Finished?** yes
- **Time:** about 20 seconds
- **Hesitated at / said / surprised me:** No hesitation noted
- **Persona rule:** "Because Oberin checks his place while preparing to leave, my interface must show his ticket number and position clearly." This held up, because the tester found both in about 20 seconds without help.

## Task 3: "Pretend you are the staff member. Call the next person and mark them as served."
- **Finished?** yes
- **Time:** about 40 seconds
- **Hesitated at / said / surprised me:** Hesitated at first on which button or process to click
- **Persona rule:** "Because Sir Christian must track each passenger while handing out tickets, my interface must have a one-tap Boarded button for each passenger." This partly held up. The tester finished, but the first hesitation suggests the button labels or the order of steps (Notify All, Call Next, then Boarded) was not obvious.

## Summary
- **What worked well:** The join form and the staff dashboard both worked well, and all three tasks were finished without help.
- **Most serious problem:** The Bus and Stops dropdowns allow combinations that do not exist, so the tester had to pick again after submitting.

## One improvement (10b)
- **Problem:** In Task 1 the tester chose a Bus and Stops combination that does not exist, then had to choose again.
- **Fix:** <br>In `app.py`, `form_options()` now builds the list of valid Bus and Stops combinations from `BUS_TYPE` and sends it to the page as `bus_options`. In `join.html`, a small script reads that list and filters the Stops dropdown when the Bus changes. Choosing Air Con shows only Non-Stop and Regular Trip, and choosing Non-Aircon shows only Regular Trip and 5 Stops. If the chosen Stops no longer fits the new Bus, it resets to "Choose…". The server-side check in `join()` is kept as a backup.
- **Before:** <br>
![Before: Aircon with 5 stops](screenshots/usability-before.png)
- **After:** <br>
![After: Aircon with no 5 stops](screenshots/usability-after1.png) ![After: Non-Aircon with no Non-stop](screenshots/usability-after2.png)