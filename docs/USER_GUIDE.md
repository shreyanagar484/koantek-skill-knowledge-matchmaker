# User Guide

How to use the Koantek Skill & Knowledge Matchmaker as a consultant. No technical knowledge needed.

---

## What the app is for

You're on a client engagement and get stuck on something, say a Unity Catalog permissions design or an
MLflow deployment. Somewhere in Koantek a colleague has solved exactly this before, but you don't know who.

The Matchmaker lets you:

1. **List what you know.** Your skills, how strong you are in each, and which projects you've used them on.
2. **Find who knows what.** Search for a skill and get a ranked list of colleagues, with the reason each
   one is a good match.
3. **Ask for help.** Send a request for a short **knowledge-sharing session** or a **technical review**.
   The other person accepts or declines, and you both track it to completion.

## Signing in

Open the app link your administrator shared. You sign in with your normal **Databricks workspace login**;
there is no separate account or password.

The first time you open the app, a profile is created for you automatically and you land on **My profile**.

## 1. Set up your profile (2 minutes)

Go to **My profile**.

**About me**
* **Name**: how colleagues will see you.
* **Title**: e.g. *Senior Data Engineer*.
* **Timezone**: pick from the list (e.g. *Asia/Kolkata*). This helps people find colleagues they can
  meet live.
* **Region** and **Bio**: optional. Mention specialities and certifications.

Click **Save profile**.

**My skills**
1. Choose a skill from the list. If it isn't there, use the option to add a new skill to the catalogue.
2. Set your **level** and **years of experience**, then click **Add skill**.

| Level | Meaning |
|---|---|
| 1 · Beginner | Used it a little, learning |
| 2 · Working knowledge | Can do common tasks with some help |
| 3 · Proficient | Use it independently on real projects |
| 4 · Advanced | Handle complex cases, can guide others |
| 5 · Expert | Go-to person, deep experience |

You can change a level or remove a skill at any time from the same table.

> Tip: be honest with levels. People who rate themselves accurately get the right requests.

## 2. Register your project

Go to **Projects → + Register project**.

* **Project name** and **Client** (required).
* **Industry**, **Your role**, **Start date** and **End date** (optional).
* **Tech stack**: the skills the project uses (e.g. Delta Lake, Unity Catalog).
* **Description**: what the project is about. **Avoid confidential client details.**

Click **Create project**. You become a team member automatically.

On the project's page, team members can:
* **Add teammates** (with their role) or remove them. The person who created the project can't be removed.
* **Edit the tech stack**, and **Mark completed** when the engagement ends (or mark it active again).

Only the creator can delete a project.

Using a skill on a registered project makes you rank higher for that skill in search, because it's
real-world evidence.

## 3. Find an expert

Go to **Discover**.

1. Under **Skills you need**, type and select one or more skills (e.g. *MLflow*).
2. Optional filters:
   * **Minimum level**: hide people below a level (e.g. 4 · Advanced).
   * **Same timezone as**: only people in your timezone.
   * **Must have all skills**: when you pick several skills, only show people who have all of them.
3. Click **Search**.

Each result shows:
* A **score** and how many of your requested skills the person covers.
* For every matched skill: their level, years of experience and the projects where they used it. For
  example: *"MLflow: Expert (5/5, 5 yrs) - used on Churn Prediction Platform"*.

**How ranking works:** people covering more of your skills come first. Ties are broken by score, which
rewards a higher level, more years of experience (up to 10) and use on a real project. You never appear in
your own results.

You can also browse everyone under **People** and open anyone's profile to see their skills and projects.

## 4. Ask for help

Click **Request help** on a search result or on someone's profile. Fill in:

* **Type**:
  * **Session**: a live or async knowledge-sharing conversation.
  * **Review**: ask them to review your design, code or approach.
* **Topic**: one line, e.g. *"Review my Delta Live Tables pipeline design"*.
* **Skill** and **Related project**: optional, gives context.
* **Message**: what you need, what you've tried, links to docs or code.
* **Timeframe**: e.g. *"Async this week"*. Their timezone is shown to help you.

Click **Send request**. You can't send the same pending request (same topic) to the same person twice.

## 5. Manage requests

Go to **Requests**. The badge in the top bar shows how many requests are waiting for you.

* **Inbox**: requests sent *to* you.
* **Sent**: requests you sent.
* Use the status filter to see only pending, accepted, etc.

Each request only shows the buttons you're allowed to use. You can add an optional note (e.g. a proposed
time or a meeting link) with any action.

| Status | Who can act | Possible next step |
|---|---|---|
| **Pending** | Recipient | **Accept** or **Decline** |
| **Pending** | Requester | **Cancel request** |
| **Accepted** | Either person | **Mark completed** once the session or review is done |
| **Accepted** | Requester | **Cancel request** |
| Declined / Completed / Cancelled | - | Final; no further actions |

Only the two people involved can see a request.

## Typical first session

1. **My profile**: set your name and timezone, add 3-5 skills.
2. **Projects**: register your current engagement with its tech stack.
3. **Discover**: search for a skill you need help with.
4. **Request help**: send a review or session request.
5. **Requests**: watch for the reply, then mark it completed afterwards.

## FAQ

**Who can see my profile?** Everyone who can sign in to the app (your Databricks workspace colleagues).

**Who can see my requests?** Only you and the other person on the request.

**A skill I need isn't in the list.** Add it from **My profile → My skills** (add a new skill). It becomes
available to everyone.

**I see a "database unavailable" message.** The database may be waking up. Wait a minute and refresh.
If it persists, contact the app administrator.
