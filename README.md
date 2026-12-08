# Inbox Triage

A small tool for nonprofits that run everything out of one shared inbox.
Volunteer sign-ups, donation questions, and event FAQs all land in the
same place, and one person answers them by hand. This reads the unread
mail, sorts each message into **volunteer / donation / event / other**,
and writes a draft reply in the org's own voice.

It does **not** send anything. Every reply is saved as a draft for a human
to read, fix, and send. That's the point — the tool does the typing, a
person stays in control.

## How it works

```
inbox  ->  classify (Claude)  ->  draft reply (Claude)  ->  file as draft
```

Two calls to Claude per email. The first picks a category and gives a
one-line reason. The second writes the reply, leaning on a set of standing
facts you provide (donation link, hours, orientation schedule) so it
doesn't make things up. Anything it isn't sure about gets left as a
`[PLACEHOLDER]` for the staffer to fill in, and the run flags it.

## Try it without any setup

The local backend reads sample emails from a folder and writes drafts to
another folder. No Gmail account, no Google credentials.

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...        # free-tier credits are fine
python run.py --local examples/inbox examples/drafts
```

You'll get something like:

```
[volunteer] Want to help out on weekends
            from Dana Whitfield <dana.w@gmail.com>
            why: wants to help on Saturday mornings
            draft: examples/drafts/Volunteers/reply-01-volunteer.eml
```

Open the files in `examples/drafts/` to read the drafts.

## Point it at a real Gmail inbox

1. Make a Google Cloud project, enable the Gmail API, and download an
   OAuth client (`Desktop app`) as `config/credentials.json`.
2. Run it:

   ```bash
   python run.py --gmail
   ```

   First run opens a browser to grant access. The
   [`gmail.modify` scope](https://developers.google.com/workspace/gmail/api/auth/scopes)
   grants Gmail read, compose, and send access. The application's Gmail
   backend creates drafts and adds labels. A person reviews and sends
   drafts in Gmail. Keep the cached OAuth token private.

Drafts show up in the Gmail Drafts folder. Incoming mail gets a
`Triage/Volunteers`, `Triage/Donations`, etc. label so the right person
can filter to their pile.

## Make the replies sound like you

Edit `config/org.yaml`. That's where the voice, sign-off, and standing
facts live. No code changes needed. See the comments in that file.

## Running the tests

```bash
python -m pytest tests/ -v
```

The tests use a fake Claude client, so they run offline and cost nothing.

## Handing this off

See [RUNBOOK.md](RUNBOOK.md) — a one-page guide for the person who'll
actually run this day to day.

## Layout

```
run.py              CLI entry point
triage/
  triager.py        the two Claude calls (classify, draft)
  backends.py       Gmail + local-file backends
  gmail_auth.py     Google OAuth helper
  categories.py     the four buckets and where they route
  models.py         Email / Triaged data holders
  org.py            loads voice + facts from config
config/org.yaml     your org's voice and facts
examples/inbox/     sample emails to try it on
tests/              offline test suite
```

## License

MIT. See [LICENSE](LICENSE).
