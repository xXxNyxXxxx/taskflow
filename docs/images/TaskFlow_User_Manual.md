# TaskFlow User Manual

**Welcome to TaskFlow** a calm, white-label project management and delivery governance workspace built for modern teams, agencies, and their clients.

This guide walks you through everything you need to know to set up your workspace, manage projects, collaborate without burnout, and share live progress with external stakeholders.

---

## Table of Contents

1. [Overview & Key Features](#1-overview--key-features)  
2. [Getting Started](#2-getting-started)  
3. [User Roles & Permissions](#3-user-roles--permissions)  
4. [Core Workflows](#4-core-workflows)  
5. [Troubleshooting & FAQ](#5-troubleshooting--faq)

---

## 1\. Overview & Key Features

### What TaskFlow Solves

Traditional project management tools often create "notification fatigue," unapproved deadline slips, and messy communication when external clients ask for status updates. TaskFlow solves these challenges by combining structured delivery rules with a low-contrast, distraction-free interface:

* **Strict Accountability Without Micromanagement:** Team members formally **Accept** or **Decline** assigned tasks, preventing silent bottlenecks.  
* **Master Deadline Protection:** Every project has a target completion date that automatically caps task and subtask due dates, preventing cascading schedule slips.  
* **Structured Blocker & Help Escalations:** Instead of letting tasks stall in silence, teammates log categorized hurdles (*Client Blocked*, *Technical Hurdle*, or *Ask for Help*) so Leads can step in immediately.  
* **Safe, Read-Only Client Portals:** Share live project milestones with external clients via a secure linkwithout giving them a login or exposing internal team notes.  
* **Fair Recognition & Analytics:** Reward on-time delivery (even when a client causes a delay) and monitor team workload balance in real time.

### Key Features at a Glance

* **White-Label Workspace:** Custom brand name, company logo, and calm color themes tailored to your organization.  
* **2-Tier Kanban Board:** Drag-and-drop workflow (*To Do*, *In Progress*, *Review*, *Done*) with nested subtasks and a built-in 1-day review buffer.  
* **Daily Workspace Pulse:** A calm daily summary of overdue items, upcoming 48-hour deadlines, pending acceptance SLAs, and active blockers.  
* **Calendar & Personal `.ics` Feeds:** Interactive monthly schedule plus a private calendar subscription link for Google Calendar, Apple Calendar, or Outlook.  
* **Client Progress Portal:** Zero-login, read-only stakeholder view with automatic redaction of internal discussions.  
* **Workspace Analytics:** Executive visibility into on-time delivery rates, project health, blocker turnaround times, and individual workload.

*![][image1]*

---

## 2\. Getting Started

### 2.1 Creating an Account & Signing In

How you join TaskFlow depends on how your workspace is configured:

#### Option A: Joining an Existing Team (Invite Code)

1. Obtain a team invite code (formatted like `TF-XXXXXXXXXXXX`) and your workspace signup URL from your **Super Admin**.  
2. Open the **Sign Up** page (`/signup`).  
3. If prompted, choose **Join with Invite Code**, then enter your **Invite Code**, **Full Name**, **Email Address**, and a **Password** (minimum 8 characters).  
4. Click **Complete Registration** to activate your account and enter your workspace.

#### Option B: Creating a New Organization (Self-Serve Mode)

1. Open the **Sign Up** page (`/signup`).  
2. Select **Create a New Workspace / Organization**.  
3. Enter your **Organization Name**, **Full Name**, **Email Address**, and **Password**.  
4. Click **Complete Registration**. You will automatically be assigned as the **Super Admin** of your new isolated workspace.

#### Signing In

1. Navigate to your workspace **Sign In** page (`/login`).  
2. Enter your registered **Email Address** and **Password**.  
3. *(Optional)* Check **Keep me signed in** to stay logged in across browser sessions.  
4. Click **Sign In**.

*![][image2]*

---

### 2.2 Initial Setup & Onboarding (For Super Admins)

If you are setting up a workspace for the first time, complete these three steps in order:

1. **Customize White-Label Branding:**  
   * Click **Workspace Settings** in the left sidebar.  
   * Enter your **Brand Name** (displayed in the sidebar and Client Portals), upload your company logo, and select a calm theme preset.  
   * Click **Save Settings**.  
2. **Configure Workspace Governance Rules:**  
   * On the same **Workspace Settings** page, set your \*\*Pending Assignment SLA (Hours)\*\*the window teammates have to accept or decline a newly assigned task.  
   * Choose whether to enable **Client Share Links**, **Team Recognition & Points**, and the **Daily Workspace Pulse**.  
3. **Invite Your Team:**  
   * Click **Team & Governance** in the left sidebar.  
   * Under **Generate Invite Code**, select the teammate's role (**Project Lead** or **Member**), choose an expiration window, and click **Create Invite**.  
   * Copy the generated invite code and send it to your teammate.

*![][image3]*

---

## 3\. User Roles & Permissions

TaskFlow uses three internal roles plus a read-only external Client view to keep responsibilities clear and data secure.

| Capability / Action | Super Admin | Project Lead | Member | External Client (Portal Link) |
| :---- | :---: | :---: | :---: | :---: |
| **Workspace Branding, Theme & SLA Settings** | Yes |  |  |  |
| **Generate / Revoke Team Invite Codes** | Yes |  |  |  |
| **Activate / Deactivate Team Accounts** | Yes |  |  |  |
| **Create Projects & Apply Templates** | Yes | Yes |  |  |
| **Create & Assign Top-Level Tasks** | Yes | Yes |  |  |
| **Approve Deadline Extensions** | Yes | Yes |  |  |
| **View Workspace Analytics (`/analytics`)** | Yes | Yes |  |  |
| **Generate / Revoke Client Portal Links** | Yes | Yes |  |  |
| **Accept / Decline Assigned Tasks** | Yes | Yes | Yes |  |
| **Create & Manage Subtasks** | Yes | Yes | Yes *(Self/Unassigned)* |  |
| **Move Cards Across Kanban Columns** | Yes | Yes *(Except Locked Done)* | Yes *(Own Active Tasks)* |  |
| **Log Blockers & Help Escalations** | Yes | Yes | Yes |  |
| **Post Internal Task Comments** | Yes | Yes | Yes |  |
| **Reopen Locked "Done" Tasks** | Yes |  |  |  |
| **Permanently Purge Deleted Projects** | Yes | Request Only |  |  |
| **View Public Milestones & Client Blockers** | Yes | Yes | Yes | Yes *(Read-Only)* |

---

## 4\. Core Workflows

### 4.1 Creating & Organizing a Project (Leads & Admins)

1. Click **Projects** in the left sidebar.  
2. In the **New Project** panel on the right, enter a **Project Title**, select a **Target Completion Date**, and assign a **Project Lead**.  
3. *(Optional)* Choose a saved **Project Template** to pre-populate standard deliverables and subtasks automatically clamped to your target date.  
4. Click **Create Project**, then click **Open Kanban Board** on the project card.

*![][image4]*

---

### 4.2 Working on the Kanban Board (All Team Members)

#### Step 1: Accepting or Declining a New Assignment

When a Project Lead assigns a top-level deliverable to you, it appears on the board with a dashed border and a **Pending** badge:

1. Open the project's **Kanban Board** (or click the task directly from your **Overview** dashboard).  
2. Click **Accept Task** to confirm ownership and unlock card movement, **or** enter a brief reason and click **Decline** so the Project Lead can reassign it immediately.

#### Step 2: Moving Work Through Columns

* Drag and drop your confirmed task cards across **To Do**, **In Progress**, **Review**, and **Done**or open **Details & Actions** on the card to select a status from the dropdown menu.  
* Once a task is moved to **Done**, it becomes **Locked** to protect completed records and recognition points (only a Super Admin can reopen a locked task).

#### Step 3: Breaking Work into Subtasks

1. Open **Details & Actions** on a parent deliverable.  
2. Under **\+ Add Subtask**, enter a subtask title and due date (subtask due dates automatically enforce at least a 1-day review buffer before the parent task's due date).  
3. **Members** can assign subtasks to themselves or leave them unassigned; **Project Leads** can assign subtasks to any teammate.

*![][image5]*

---

### 4.3 Logging Blockers, Asking for Help & Extending Deadlines

#### Logging a Blocker or Asking for Help

If you are stuck or waiting on someone else, flag the task right away rather than letting it go overdue:

1. Open **Details & Actions** on the blocked task (or click **Ask for Help / Log Hurdle** on a subtask).  
2. Choose the blocker category:  
   * **Client Blocked:** Waiting on client assets, feedback, or approval.  
   * **Technical Hurdle:** Environment, dependency, or technical issue.  
   * **Ask for Help:** Requesting assistance or reassignment from a teammate or Lead.  
3. Enter a clear description of the hurdle and click **Log Blocker**.  
4. Once resolved, click **Resolve** on the blocker banner and enter a brief resolution note.

#### Requesting or Approving a Deadline Extension (Leads & Admins)

1. Open **Details & Actions** on the task and scroll to **Extend Due Date**.  
2. Select the **New Due Date** (cannot exceed the project's master Target Completion Date).  
3. Choose the extension type:  
   * **Client-Blocked:** Preserves the assignee's on-time recognition bonus because the delay originated outside the team.  
   * **Internal Delay:** Logs an internal extension and adjusts the on-time bonus accordingly.  
4. Enter an audit reason (minimum 15 characters for *High* or *Critical* priority tasks) and click **Approve Extension**.

*![][image6]*

---

### 4.4 Sharing a Read-Only Client Progress Portal (Leads & Admins)

Keep external stakeholders informed without inviting them into your internal workspace:

1. Open the project's **Kanban Board** and click **Client Portal** in the top project toolbar.  
2. Select an expiration window (*7 days*, *30 days*, *90 days*, or *No expiration*) and click **Create Link** (or **Rotate Link** to invalidate an older link immediately).  
3. Copy the full URL displayed in the highlighted box (`https://<your-domain>/portal/<token>`) and send it to your client.  
4. **What Your Client Sees:**  
   * Your workspace's custom brand name, logo, and theme.  
   * Overall completion percentage bar, milestone status breakdown, and deliverable due dates.  
   * **Client-Blocked** action items so they know if your team is waiting on them.  
   * *Automatically Hidden:* Internal team comments, technical hurdles, staff email addresses, and recognition points.

*![][image7]*

---

### 4.5 Tracking Schedules & Workspace Analytics

* **Calendar & Personal `.ics` Feed (`/calendar`):**  
  * View all upcoming project targets and task due dates on a monthly calendar.  
  * Copy your **Personal Calendar Subscription URL (`.ics`)** to sync your assigned deadlines directly into Google Calendar, Apple Calendar, or Outlook.  
* **Workspace Analytics (`/analytics`  Leads & Admins):**  
  * Monitor your workspace's **On-Time Delivery Rate**, **Deliverables Completed**, **Deadline Extensions** (Client vs. Internal), and **Active Blockers**.  
  * Review **Project Delivery Health** progress bars, **Blocker & Escalation Bottlenecks** (average resolution turnaround in hours), and **Team Workload & Delivery Balance** across every team member.

*![][image8]*

---

## 5\. Troubleshooting & FAQ

### Sign-In & Account Access

**Q: Why don't I see an option to create a new organization on the Sign Up page?**  
**A:** Your TaskFlow deployment is running in **Private Workspace Mode**, which restricts account creation to invited team members only. Ask your workspace Super Admin for a team invite code (`TF-XXXXXXXXXXXX`) to join via `/signup`.

**Q: I was suddenly logged out and cannot sign back in.**  
**A:** Your Super Admin may have deactivated your user account or paused your organization's workspace. Contact your Super Admin to verify that your account status is active.

---

### Kanban Board & Tasks

**Q: Why can't I drag a task card to another column?**  
**A:** Check the card's status badges:

* **Pending:** You must click **Accept Task** on the card before moving it.  
* **Declined:** Declined tasks cannot be moved until reassigned by a Project Lead (or until you submit a **Request to Reclaim Task**).  
* **Locked (Done):** Completed tasks are locked to preserve audit and recognition history. Only a Super Admin can move a locked task back to an active column.  
* **Archived Project:** Archived projects are strictly read-only.

**Q: Why won't the system let me pick a specific due date for a task or subtask?**  
**A:** TaskFlow enforces two automatic date rules:

1. Top-level tasks cannot have a due date later than the **Project Target Completion Date**.  
2. Subtasks must be due at least **1 day before** their parent task's due date (unless the parent task is due today) to ensure review time.

---

### Client Portal & Calendar

**Q: My client says the Client Portal link shows a "404 Not Found" error.**  
**A:** A portal link will return `404` if:

1. The link expired or was revoked/rotated by a Project Lead. Generate a fresh link from the **Client Portal** menu on the project board.  
2. **Client Share Links** are disabled globally in **Workspace Settings** (a Super Admin can re-enable them).  
3. Part of the URL token was cut off when copiedensure the full `/portal/<token>` address is pasted.

**Q: How do I reset my calendar `.ics` link if I accidentally shared it?**  
**A:** Open **Calendar** in the left sidebar and click **Rotate Calendar Feed URL**. Your old `.ics` link will stop working immediately, and you can paste the newly generated URL into your calendar app.