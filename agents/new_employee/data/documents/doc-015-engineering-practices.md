# Engineering practices and code review
Document number: DOC-015
Department: Software Engineering
Owner: Sameh Helmy
Last updated: 2026-09-05

## Branches and code review

We use GitLab, and no change is merged into the main branch before review by at least one engineer and passing the automated tests. Branches are named with the pattern feature or fix followed by the ticket number.

## Tests

Automated tests must cover at least 70 percent of the new code. Any bug fix comes with a test that prevents it from coming back.
