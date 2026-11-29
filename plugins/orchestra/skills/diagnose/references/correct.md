# Correct mode

Trigger: the owner corrects one instance of a mistake. The failure to prevent: fixing that one spot while the same mistake stays elsewhere, then being corrected again.

## Steps
1. Fix the named instance. After 2 failed corrections, clear the attempt and restart from the files and test results.
2. Name the mistake as a class in one sentence ("handlers read the env var directly instead of config").
3. Find every instance in the repo: grep for the pattern and its variants, and read recent commits, reverts and review comments for the same class (with no named instance, mine those). A class counts once it happened twice. Fix them all in the same change set, or list the ones you could not fix with the reason.
4. Add a check so the class cannot return. Use the highest level that works:
   - Architecture: one owner for the state, one supported way to do the task, wrong imports hidden, hand-synced lists replaced by one source, dead examples deleted.
   - Types: make the bad state unwritable.
   - A lint or CI check whose error names the file, type or function to use. If the pattern is already common, fail only when a change adds more, and keep its exceptions in a list that only shrinks: a small PR may take one entry off (the owner approves any schedule for that).
   - A behavior test (fix or delete any test that still passes when the behavior breaks).
   - Docs or an agent rule last, only for judgment calls nothing can check.
   - An exception to the new check sits on the offending line with a reason, an expiry and the owner's approval.
5. Prove the check: run it against a real past instance and see it fail, then pass after the fix. Run the same command locally, and in CI when CI runs on push (in a repo where CI runs only by hand, run it locally).
6. Keep a rule table pairing each rule with its check; create it with the first enforced rule. When the check makes the mistake impossible, remove the row and the rule's sentence. If the rule already existed and nothing enforced it, that is a repeat: enforce it at a higher level now.

## Report
The class, the instances found and fixed, the check added and its level, and why a higher level did not work.
