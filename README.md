# Cold Outreach Skill

An AI assistant that runs your cold outreach from start to finish. It finds prospects, writes a short message sequence for each one, waits for your yes, sends, follows up, answers replies and books calls.

It works in **Claude Code** and **Codex**. It isn't tied to any industry. You tell it about your business once, and it works from that.

**[Download the skill (zip)](https://github.com/integrationcentral/cold-outreach-skill/releases/latest/download/cold-outreach.zip)**

Prefer a PDF? [This guide](Cold-Outreach-Skill-Guide.pdf) · [Short debrief](Cold-Outreach-Skill-Debrief.pdf)

## What it does

| Step | What happens | Who does it |
|---|---|---|
| 1. Setup | A short interview about your business, your offer and who you want to reach | You answer, once |
| 2. Find | Builds a prospect list, with one checked reason to contact each person | The assistant |
| 3. Write | Drafts a first message and follow-ups for each prospect, in your voice | The assistant |
| 4. Approve | Shows you everything on one page | **You say yes, or ask for changes** |
| 5. Send | Sends approved messages, then follow-ups on the days you chose | The assistant |
| 6. Replies | Reads replies, drafts answers, offers your booking link, logs booked calls | The assistant |
| 7. Summary | Tells you what went out, who replied and what needs you | The assistant |

**Channels:** email, LinkedIn DMs and Instagram DMs. Turn each one on or off during setup.

## What you need

- **Claude Code or Codex**, on a Mac or PC
- **Python 3.9 or later.** Most Macs already have it. To check on a Mac, open Terminal and run `python3 --version`. On a PC, open PowerShell and run `python --version`. If the PC doesn't have it, install it from [python.org](https://www.python.org/downloads/) and tick **Add python.exe to PATH** on the first screen
- **An email account connected to your assistant**, such as the Gmail connector
- **For booking:** a booking link (Calendly or similar) or a connected calendar
- **For DMs:** the assistant's browser access turned on, and you logged in to LinkedIn or Instagram in that browser

## Install

1. [Download the zip](https://github.com/integrationcentral/cold-outreach-skill/releases/latest/download/cold-outreach.zip) and unzip it. On a PC, right-click the zip and choose **Extract All**. You'll get a folder named `cold-outreach`.
2. Move that folder here:

| Tool | On a Mac | On a PC |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `%USERPROFILE%\.claude\skills\` |
| Codex | `~/.agents/skills/` | `%USERPROFILE%\.agents\skills\` |

**On a Mac:** `~` means your home folder. Open Finder, press **Cmd + Shift + G**, and paste the path.

**On a PC:** open File Explorer, click the address bar, paste the path, and press Enter. `%USERPROFILE%` is your own folder, such as `C:\Users\YourName`.

If the `skills` folder doesn't exist yet, create it. On a PC, if the unzipped folder holds a second `cold-outreach` folder inside it, move the inner one.

3. Restart the app.

You can install it in both tools. They'll share the same prospect list if you work in the same folder.

## First run

1. Make an empty folder for your outreach, such as `Documents/outreach-work`, and open it in Claude Code or Codex.
2. Type: **Set up cold outreach for my business.**
3. Answer the interview. It covers:
   - **Your business:** what you do and where
   - **The sender:** whose name is on the messages, and how they write
   - **The offer:** what it is, the price, what's included
   - **Who to contact:** your ideal customer, who to skip, and where to find them
   - **The ask:** reply, book a call or look at something
   - **Limits:** how many new people a day, and when follow-ups go out
   - **Never contact:** clients, competitors and anyone else to leave alone
4. The assistant saves your answers in `outreach/profile.md`. You can open and edit that file any time.

Have these ready before you start: two or three things you've written (so it can match your voice), your booking link, and your never-contact list.

## Everyday use

Type any of these:

| You type | What happens |
|---|---|
| **Find 10 new prospects** | It researches and adds them to the list |
| **Write the sequences** | It drafts messages for everyone new |
| **Show me what's waiting** | It shows the approval page |
| **Yes, approve them** | It records your yes. Only then can anything send |
| **Do the daily run** | It sends what's due, checks replies and gives you a summary |
| **Pause everything** | Nothing sends until you say resume |
| **Never contact [name]** | Adds them to the never-contact list |

### Running it on a schedule

Once you're happy with it, have it run by itself on weekdays. Ask the assistant: **Schedule the daily run.** In Claude Code this is a scheduled task. In Codex it's an automation.

Your computer needs to be on for a scheduled run. For DMs, the browser needs to stay logged in.

## The safety rules

A small script inside the skill keeps your list and decides what's allowed to send. The assistant can't override it.

- **Nothing sends without your yes.** Your approval is recorded against the exact wording. If a message changes afterward, it needs a new yes.
- **A reply stops the sequence.** No more follow-ups go to someone who answered.
- **An opt-out is permanent.** If someone says stop, they're never contacted again, even if they get added a second time.
- **The never-contact list is checked twice:** when someone is added and again before every send.
- **Daily caps hold.** Each channel has its own limit for new people per day.
- **Email waits for warm-up,** if you set a date. No cold email goes out before it.
- **No weekends,** unless you change the sending days.

During setup you choose whether answers to replies also need your approval or can go out on their own.

## Protecting your domain (optional, recommended)

Cold email sent the wrong way lands in spam and can hurt all of your business's email. During setup, the assistant offers these steps. You can skip any of them, but we recommend all five:

1. **A separate sending domain.** Send cold email from a second domain close to your main one, with its own inbox. Your main email is then never at risk.
2. **Authentication records.** The assistant checks that your sending domain has its SPF, DKIM and DMARC records, and tells you exactly what to add if one is missing.
3. **Warm-up.** A new inbox needs at least two weeks of warm-up before cold email. You give the assistant the date warm-up ends, and the safety script holds all cold email until then.
4. **A low start.** Begin with 5 to 10 new people a day. Raise it only after several clean days.
5. **Bounce watch.** If too many emails bounce, the assistant pauses email and tells you.

### Using Instantly (optional)

[Instantly](https://instantly.ai) is a warm-up and cold email tool. You can use it two ways:

- **Warm-up only.** Connect your sending inbox in Instantly and turn warm-up on. Leave it on. The skill does the sending through your email account, and asks you for the inbox's warm-up health before the first send.
- **Sending too.** The skill still finds prospects, writes and gets your approval. It then hands you the approved sequences to load into an Instantly campaign.

## Good to know

- **Start small.** Approve and send a batch of three to five first, and read the results before raising your daily cap.
- **Email rules.** Every email includes your mailing address and a plain way to opt out. Keep both.
- **LinkedIn.** LinkedIn's rules don't allow automated messaging, and it can restrict accounts that use it. The option is there. Using it is your decision.
- **Instagram.** DMs are sent through the browser, logged in as you.
- **Logins and security checks.** The assistant never types your password or solves a security check. If one appears, it stops that channel and tells you.
- **Your data stays with you.** The prospect list, your profile and every message live in the `outreach` folder on your computer.

## Using Grok as a second researcher

Grok can't run the skill, but it's useful for finding more prospects. The skill includes a ready-made prompt in `references/grok-prompt.md`. Ask your assistant: **Give me the Grok prompt for my business.** Paste it into Grok, then paste Grok's results back. The assistant checks each one on the live page before adding it.

## What's in the download

| File | What it is |
|---|---|
| `SKILL.md` | The instructions the assistant follows |
| `scripts/outreach.py` | The script that holds the list and enforces the rules |
| `scripts/test_outreach.py` | Tests for the script |
| `references/profile-template.md` | The questions asked during setup |
| `references/grok-prompt.md` | The fill-in prompt for Grok |

## If something goes wrong

| Problem | Try this |
|---|---|
| The assistant doesn't know the skill | Check the folder is named `cold-outreach` and sits directly inside the skills folder, then restart the app |
| "python3: command not found", or "Python was not found" on a PC | Install Python from [python.org](https://www.python.org/downloads/). On a PC, tick **Add python.exe to PATH** during the install, then restart the app |
| A message says REFUSED | That's the safety script. The message next to it says which rule stopped it |
| Nothing is sending | Ask **What's waiting for approval?** Also check that today is a sending day and that it isn't paused |
| A follow-up didn't go out | Follow-ups wait for their day, and stop if the person replied |
