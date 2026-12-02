# Accessibility Test

## 9a. lighthouse scores

**Homepage** <br>
Score: 100 <br>
![homepage score](images/lh-homepage.png)

**Join** <br>
Score: 100 <br>
![join score](images/lh-join.png)

After some fixes for the preparation of keyboard testing the lighthouse scored *99* due to one attribute error <br>
![attribute that needs to be fixed](images/join_error.png)
Fixed this in the join.html <br>
The error was that the previous type="numeric" was wrong and the lighthouse does not really recognize phone but instead tel and tel-national. Changed type to type="tel" and autocomplete to autocomplete="tel-national" and added inputmode="numeric".

**Ticket** <br>
Score: 100 <br>
![ticket score](images/lh-ticket.png)

**Staff Dashboard** <br>
Score: 100 <br>
![staff score](images/lh-staff.png)

## 9b. keyboard test

Can you see where the focus is at every step? YES <br>
Can you reach and use every control? YES <br>
Does the skip link appear on the first Tab? YES
Write down anything that failed and how you fixed it.

**What I tested:** joined the queue from the home page, then on the staff
dashboard changed the Type filter, pressed CALL Next, and marked a ticket Boarded,
all with keyboard only (Tab, Shift+Tab, Enter, Space, arrow keys).

**Problems found and fixed**
- The staff filters submitted as soon as an arrow key changed a dropdown
  (`onchange="this.form.submit()"`), which skipped options. Removed it and added
  an "Apply filters" button.
- Join form error messages were not linked to their fields. Added
  `aria-describedby` and `aria-invalid`, with matching `id`s on the messages.

## 9c. manual check

| Check | Join | My place | Staff |
| --- | --- | --- | --- |
| Every input has a visible label | ✅ | ✅| ✅ |
| Error messages say what to do, in text | ✅ | ✅ | ✅ |
| Status is shown in words, not only color | ✅ | ✅ | ✅ |
| Text and buttons are readable at 375 px with no sideways page scroll | ✅ | ✅ | ✅ |
| Buttons are at least about 44 × 44 px on a phone | ✅ | ✅ | ✅ |
| Page has one `<h1>` and headings in order | ✅ | ✅ | ✅ |
| `<html lang="en">` (or your language) is set | ✅ | ✅ | ✅ |

**Fixes made during the checklist**
- Navbar link contrast was too low in the expanded mobile menu. Set the links to
  white and underlined the active page.
- Buttons were under 44 px tall on phones. Added `min-height: 44px` to `.btn`,
  `.form-control` and `.form-select` at phone width.
- The staff queue was a table on phones. Replaced it with one card per passenger
  under 768 px.
- Added a visible "Search" label to the staff search box.