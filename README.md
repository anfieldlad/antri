# antri

[![CI](https://github.com/anfieldlad/antri/actions/workflows/ci.yml/badge.svg)](https://github.com/anfieldlad/antri/actions/workflows/ci.yml)

*Antri* is Indonesian for "to queue".

antri waits in an online ticket queue for you, for a race, a concert or a similar
sale, and calls you back when it is your turn. You fill in the form and pay yourself.

## Why

Getting a ticket for a popular sale means being on standby. You have to be at the
computer before the announced time, keep refreshing in case the queue opens early
(one 11:00 sale opened its queue at 10:50), and then sit through a queue that can
take an hour or more, without reloading or closing the tab. If the sale is at 11:00
on a Monday, your Monday morning is gone.

antri does the standby for you. Set it up the evening before, then go about your
day. It opens the page at the time you choose, joins the queue as soon as it
appears, waits in line, and pushes an alert to your phone when it is your turn.
You only need to be there for the part that needs you: the form and the payment.

Starting early matters too. On common waiting-room setups such as Queue-it, people
who are on the page **before** the sale opens are put in a random order when it
opens, while people who arrive **after** go to the back of the line. Being early
helps more than being fast, and antri is early every time.

## What it does

1. Waits until `--start` (a time today, or a date and time days ahead), keeping the
   computer awake, then opens the event page in a visible browser window.
2. Reloads the page every 20 seconds or so until it turns into a waiting room.
3. Once queued, it **stops reloading**, because reloading can cost your place. It
   only reads your position and ETA, and tells you when you pass 1000, 500, 100
   and so on.
4. When the page leaves the waiting room, it sounds an alarm, speaks, brings the
   window to the front and can push a notification to your phone.

The browser profile is kept between runs, so you can log in and save autofill
details the day before.

## What it does not do

- It does not fill in forms, click pay or buy anything.
- It does not solve CAPTCHAs. When one appears, antri alerts you and waits.
- It does not open several sessions to jump the queue. One run holds one place.

These limits are on purpose. Automated buying breaks most ticket sites' terms and
gets orders cancelled.

## Install

You need Python 3.10 or later. With [pipx](https://pipx.pypa.io):

```bash
pipx install git+https://github.com/anfieldlad/antri.git
```

```bash
pipx run --spec playwright playwright install chromium
```

Or in a virtual environment:

```bash
python3 -m venv .venv && .venv/bin/pip install git+https://github.com/anfieldlad/antri.git
```

```bash
.venv/bin/playwright install chromium
```

## Usage

The day before, log in to the ticket site with antri's browser profile and save
your details for autofill:

```bash
antri login https://tickets.example.com
```

Check that alerts work:

```bash
antri test-alert
```

On the day, start 30 to 60 minutes before the announced time:

```bash
antri run https://tickets.example.com/event --start 10:15
```

Some sites need you to click a button to enter the queue. antri can click it once:

```bash
antri run https://tickets.example.com/event --start 10:15 --join-text "Register now"
```

To get alerts on your phone, install the [ntfy](https://ntfy.sh) app, subscribe to a
long random topic name and pass it with `--ntfy`. ntfy topics are public, so anyone
who knows the name can read the messages.

```bash
antri run https://tickets.example.com/event --start 10:15 --ntfy queue-k3v9x2m7q
```

### Leaving it to run on its own

You don't need to be at the computer when the sale opens. Say a sale opens at 11:00
on Monday 7 December. On Sunday evening, run:

```bash
antri run https://tickets.example.com/event --start "2026-12-07 10:15" --ntfy queue-k3v9x2m7q
```

antri waits until Monday 10:15, then opens the page and joins the queue when it opens.
Your phone gets a push when antri is scheduled, when it starts, when you join the
queue, as the queue moves, and an urgent one when it is your turn. Then come back
and finish the purchase yourself. Many sites only hold your turn for a few minutes.

While you are away:

- On macOS, antri keeps the computer from sleeping by itself. Closing the lid still
  puts a laptop to sleep, so leave it open and plugged in. On Linux, turn off
  automatic suspend yourself.
- If antri crashes or the browser window closes, you get an urgent push saying so.
- If a CAPTCHA appears, antri sends an urgent push and waits. Someone has to solve it
  at the computer.
- Log in with `antri login` beforehand, so the session is still valid on the day.

Keep the antri browser window open while it runs.

### Options for `antri run`

| Option | Default | Meaning |
|---|---|---|
| `--start WHEN` | now | When to open the page: `HH:MM` today, or `"YYYY-MM-DD HH:MM"`. 24-hour clock. |
| `--interval SECONDS` | 20 | Reload interval before the queue opens. Minimum 10. |
| `--queue-interval SECONDS` | 15 | How often to read the position once queued. |
| `--join-text TEXT` | | Text of a button to click once to enter the queue. |
| `--ready-text TEXT` | see below | Text that means the sale is open, for sites without a queue. Repeatable. |
| `--ntfy TOPIC` | | Also push notifications to this ntfy topic. |
| `--quiet` | | No desktop notifications or sounds. |
| `--chrome` | | Use the installed Google Chrome instead of Playwright's Chromium. |
| `--profile DIR` | `~/.antri/profile` | Browser profile directory. |

## How it recognises pages

`antri.detect` sorts each page into one of four kinds, in this order:

1. **Challenge.** CAPTCHA text, or a reCAPTCHA, hCaptcha or Turnstile frame.
2. **Queue.** A position ("Your position", "Posisi anda", ...), a known waiting-room
   phrase, or a waiting-room host such as `queue-it.net`. The word "queue" alone is
   not enough, because event pages mention the queue before it opens.
3. **Ready.** One of the ready phrases, by default "Register now", "Buy tickets",
   "Get tickets", "Daftar sekarang" and "Beli tiket". Use `--ready-text` to replace
   them.
4. **Other.** Anything else.

Every site is different. Before the real sale, run antri against the event page and
check that it reads the page the way you expect. If your site's waiting room is not
recognised, please open an issue with the page text.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

```bash
.venv/bin/playwright install chromium
```

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest
```

The end-to-end tests (`-m e2e`) drive headless Chromium against a small fake
ticket site in `tests/fake_site.py`, so they need no network access.

## License

[MIT](LICENSE)
