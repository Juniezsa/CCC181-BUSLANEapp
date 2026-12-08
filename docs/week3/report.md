# BUSLANE Week 3 report

## 1. Title details
- **App:** BUSLANE
- **Setting:** Bus terminal queue, peak travel seasons
- **Name:** Juniezsa Cassandra C. Bacus
- **Student ID:** 2024-0291
- **Section:** CS2A
- **Date:** December 12, 2026
- **Pull request:** [\[link to your PR\]](https://github.com/Juniezsa/CCC181-BUSLANEapp/pull/2)

## 2. Personas
**Oberin Dallas, the Person Waiting** (21, IT student going home for school breaks)
> "Prepared and arrived early at the Bus terminal to avoid the rush hour and crowding..."

Top tasks: join the line and get a ticket (FR-01), check my position and estimated boarding time (FR-02), receive reminders (FR-04), priority lane (FR-07), see seats and cancel (FR-08).

**Christian Gomes, the Staff Member** (32, ticket conductor)
> "We are prepared for the crowd during peak seasons, but you won't really be able to predict what will happen..."

Top tasks: see waiting passengers in order (FR-03), mark Boarded in one tap (FR-03), re-send notification and mark No Show (FR-05), set bus status (FR-06).

Full personas: [docs/week3/personas.md](personas.md)

## 3. Screens
![Join on a queue | phone](screenshots/joinqueue-phone1.png)
![Join on a queue | phone](screenshots/joinqueue-phone2.png) <br>
Persona 1 uses it to join the bus queue. <br>
Requirement Ids:
 - FR-01
 - FR-07

![Join on a queue | laptop](screenshots/joinqueue-laptop.png) <br>
Persona 1 uses it to join the bus queue. <br>
Requirement Ids:
 - FR-01
 - FR-07

![View my ticket | phone](screenshots/ticket-phone.png)  <br>
Person 1 uses it to view their ticket. To know and get informed with the details and position they are currently at (Waiting, Called, Boarded). <br>
Requirement Ids:
 - FR-02
 - FR-04
 - FR-07
 - FR-08
 - FR-01

![View my ticket | laptop](screenshots/ticket-laptop.png) <br>
Person 1 uses it to view their ticket. To know and get informed with the details and position they are currently at (Waiting, Called, Boarded). <br>
Requirement Ids:
 - FR-02
 - FR-04
 - FR-07
 - FR-08
 - FR-01

![Staff Dashboard | phone](screenshots/staffdashboard-phone1.png) 
![Staff Dashboard | phone](screenshots/staffdashboard-phone2.png) <br>
Persona 2 uses it to Notify, Call, and Board the passengers of the bus. Can also view how much seats have been occupied and how many have boarded and is waiting in line for the bus. They can also input the estimated time of arrival for the bus that will reflect on the boarding time section in the passengers ticket.
Requirement Ids:
 - FR-03
 - FR-06
 - FR-05
 - FR-04
 - FR-07

![Staff Dashboard | laptop](screenshots/staffdashboard-laptop.png)  <br>
Persona 2 uses it to Notify, Call, and Board the passengers of the bus. Can also view how much seats have been occupied and how many have boarded and is waiting in line for the bus. They can also input the estimated time of arrival for the bus that will reflect on the boarding time section in the passengers ticket.
Requirement Ids:
 - FR-03
 - FR-06
 - FR-05
 - FR-04
 - FR-07

## 4. Design decisions
1. **I put a Ticket Summary beside the join form, with the Get Ticket button under it, because** my self-review found that a passenger should check their details before confirming. On the phone the form comes first and the summary follows, so Oberin sees the most important part first and can still check his trip before he submits.

2. **I put "Leave queue" on the ticket page behind a confirmation pop-up, beside "Return to home," because** Oberin may enter a wrong trip or change his plans, and my self-review said users need a way to undo a mistake. The pop-up prevents an accidental tap, which matters because he carries 2 to 3 large bags and may tap with one hand.

3. **I gave the staff dashboard a Boarded button on every passenger row, plus Boarded, Seats Left and Waiting counters at the top, because** Christian's persona says he only has one hand free and hates counting seats by walking the aisle. The counters replace the counting, and I kept the layout simple, with fewer buttons, so it is easy to use one-handed.


## 5. Self-review

**Main problems found**
1. **Join is longer than "two or three taps."** The form has two text fields and five dropdowns, which breaks Oberin's rule about joining quickly.
2. **Low contrast and small text.** The Get Ticket button is gray on dark gray, and the From/To labels, helper text and ticket details are small, which breaks Oberin's large-text, high-contrast rule.
3. **No note about priority boarding on the Ticket screen.** The ticket shows "6th in Line" but never explains that priority passengers may board first, so Oberin could think someone cut in.
4. **Confusing navigation.** "My Ticket" and "Queue" were easy to mix up, and the Queue button took time to find on the phone.
5. **Staff dashboard gaps.** No-Show looks active on every row with no waiting period or per-passenger re-send, there is no passenger status column, and the Boarded and No-Show buttons are small and close together with no undo.

**What I changed or kept**
- On the phone wireframe, the Join Queue button became **My Tickets** after submitting, so the passenger can reach their ticket quickly.
- I kept **Join Queue** in the menu so one person can make a ticket for someone who has no phone.
- I kept **Return to home** and **Leave queue** on the Ticket screen so a passenger can undo a mistake.
- I kept the Staff dashboard layout because it has fewer buttons and is easier to navigate with one hand.
- Priority passengers are on top of the queue.

## 6. Accessibility
Lighthouse Accessibility scores (full evidence and keyboard and checklist results: [docs/week3/accessibility.md](accessibility.md)):

| Screen | Score |
| --- | --- |
| Homepage | 100 |
| Join | 100 (after one fix, see below) |
| Ticket | 100 |
| Staff dashboard | 100 |

**Most important issue fixed:** In the keyboard test, the staff dashboard filters submitted as soon as an arrow key changed a dropdown, which skipped options and made the Type filter hard to use without a mouse. I removed the automatic submit and added an "Apply filters" button, so keyboard users can choose an option and then apply it.

**Other fixes:**
- Join scored 99 because the phone input had the wrong attribute. I changed it to `type="tel"`, `autocomplete="tel-national"` and `inputmode="numeric"`, and it scored 100.
- Join form error messages are now linked to their fields with `aria-describedby` and `aria-invalid`.
- Buttons and inputs are at least 44 px tall on phones, and the navbar links in the mobile menu have higher contrast.


## 7. Usability test
One tester (student, 21) completed all three tasks without help.

| Task | Finished? | Time | Notes |
| --- | --- | --- | --- |
| 1. Join the queue | Yes | about 30 s | Picked a Bus and Stops combination that does not exist |
| 2. Find number and people ahead | Yes | about 20 s | No hesitation |
| 3. Call next and mark served | Yes | about 40 s | Hesitated on which button to click first |

**Improvement:** The Stops dropdown now only shows stops that exist for the chosen Bus.

![Before: Aircon with 5 stops](screenshots/usability-before.png)
![After: Aircon with no 5 stops](screenshots/usability-after1.png)
![After: Non-Aircon with no Non-stop](screenshots/usability-after2.png)

Full notes: [docs/week3/usability-test.md](usability-test.md)

## 8. Reflection
The Hardest part was deciding whether a feature will get to stay or not, if it violates any rules and such.
The choices for the trips and bus types will change once the data is moved to database. Showing and accessing your current tickets interface will also change.

## 9. Declaration
I used Claude (an AI assistant by Anthropic) to clarify what each part of the activity asks for and what the next step should be. I also used it for:
- figuring out how to access and use `flask --app app run --debug --host 0.0.0.0` due to firewall and wifi issues
- a template and checklist for the usability test notes, and help wording the persona-rule comparisons from my own test results
- the code: help in finding which area and where is the errors and why
- a structure and draft for this report
- drafts of the design decisions and the self-review summary, which I edited based on my own `feedback.md` and `personas.md`

The personas, wireframes, self-review, usability test results and the final wording are my own. No other outside sources were used.