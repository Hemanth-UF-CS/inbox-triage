# Runbook

For whoever runs the inbox triage day to day. You don't need to know
Python. You need to know how to run one command and review drafts.

## What this does

Once a day (or whenever you run it), it reads the unread mail in the
shared inbox, sorts it, and writes a draft reply for each one. It never
sends anything. You read each draft, fix what needs fixing, and hit send.

## The daily routine

1. Run it:

   ```
   python run.py --gmail
   ```

   It prints one line per email with the category and where the draft is.

2. Open Gmail, go to **Drafts**. There's a draft for each message.

3. For each draft:
   - Read it. Does it sound right? Is it accurate?
   - **Anything in [SQUARE BRACKETS] is a blank you need to fill in.** The
     tool leaves those when it doesn't know something (an exact event
     date, a specific person's name). Don't send a reply with brackets in
     it.
   - Fix anything that's off, then send.

4. The original emails get a label like `Triage/Volunteers` so you can
   filter your inbox to one type at a time.

## When to trust it and when not to

- It's good at sorting and at writing a friendly first reply.
- It does **not** know things you haven't told it. If someone asks a
  question that needs a real answer (a specific number, a policy, a
  person's availability), it will either use the facts in `config/org.yaml`
  or leave a placeholder. Always check.
- Anything in the **Needs-Review** pile (category "other") is mail it
  wasn't sure about — spam, vendors, press, unclear messages. Skim those
  yourself.

## Keeping replies accurate

The single best thing you can do is keep `config/org.yaml` up to date.
That file holds the facts the tool is allowed to state — donation link,
hours, orientation schedule, address. When something changes (new event,
new giving page), update that file and every future draft uses the new
info. You can edit it in any text editor.

## If something breaks

- **"command not found" / Python errors:** the person who set this up
  needs to check the install. Run `python -m pytest tests/` — if those
  pass, the code is fine and it's a credentials or network issue.
- **"Nothing to triage":** there's no unread mail. That's normal.
- **A draft looks wrong or made something up:** don't send it. Note what
  it got wrong and, if it's a fact, add the correct version to
  `config/org.yaml` so it stops happening.

## What it can never do

It cannot send email. The access it was given only allows creating drafts.
Even if something went wrong, the worst case is a bad draft sitting in your
Drafts folder waiting for you — never an email going out on its own.
