# Netflix Confirm for Home Assistant

Home Assistant custom integration that monitors your Gmail inbox for Netflix confirmation emails and fires a Home Assistant event immediately when one arrives. Works with any service — not just Netflix.

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)

---

## Architecture

```
┌─────────┐    IMAP    ┌─────────────────────┐     Event      ┌──────────────────┐
│  Gmail  │◄───────────│ HA Integration      │───────────────►│  HA Automation   │
│         │   Polling  │ (HACS, on HA Green) │                │  (your rules)    │
└─────────┘            └─────────────────────┘                └────────┬─────────┘
                                                                      │
                                ┌─────────────────────────────────────┼─────────┐
                                │                                     │         │
                       ┌────────▼────────┐                 ┌─────────▼────────┐  │
                       │  Click Server   │                 │  Other Actions   │  │
                       │  (Docker/VPS)   │                 │  (notify, etc.)  │  │
                       │  Playwright     │                 │                  │  │
                       └─────────────────┘                 └──────────────────┘  │
```

The **Home Assistant integration** listens to Gmail and fires events. The actual browser click runs on a separate lightweight server (Docker container) which you can host on a VPS, Render, Railway, or any cloud provider.

---

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click **"Custom Repositories"**
3. Add URL: `https://github.com/yevh-k/ha-netflix-confirm`
4. Category: **Integration**
5. Install **Netflix Confirm**
6. Restart Home Assistant
7. Go to **Settings → Devices & Services → Add Integration → Netflix Confirm**

### Manual

1. Copy `custom_components/netflix_confirm/` to your Home Assistant `config/custom_components/`
2. Restart Home Assistant

---

## Configuration

During setup, enter:

| Field | Description | Example |
|-------|-------------|---------|
| **Gmail Address** | Your Gmail account | `you@gmail.com` |
| **App Password** | Gmail App Password (16 chars) | `abcd efgh ijkl mnop` |
| **Sender Email** | Email to monitor | `info@account.netflix.com` |
| **Keywords** | Comma-separated subject filters | `Netflix,confirm,verify` |

> ⚠️ **You must use an App Password**, not your regular Gmail password. Enable 2FA in Google Account → Security → App Passwords.

---

## Home Assistant Automation Example

Create an automation that triggers when a confirmation email arrives:

```yaml
automation:
  - alias: "Netflix Email Confirmation"
    trigger:
      - platform: event
        event_type: netflix_confirm_email_received
    action:
      # Option 1: Send webhook to click-server (recommended)
      - service: rest_command.netflix_click
        data:
          url: "{{ trigger.event.data.link }}"

      # Option 2: Send notification with the link
      - service: notify.mobile_app_your_phone
        data:
          title: "Netflix Confirmation"
          message: "{{ trigger.event.data.subject }}"
          data:
            clickAction: "{{ trigger.event.data.link }}"
```

### REST Command configuration (`configuration.yaml`)

```yaml
rest_command:
  netflix_click:
    url: "http://YOUR_CLICK_SERVER:8000/click"
    method: post
    payload: '{"url": "{{ url }}"}'
    content_type: "application/json"
    timeout: 30
```

Replace `YOUR_CLICK_SERVER` with your click-server address (see below).

---

## Click Server Setup

The click server is a lightweight Docker container that receives a URL via HTTP POST and clicks the confirmation button using Playwright + Chromium.

### Deploy on Render.com (Free Tier)

1. Fork or clone this repo
2. On Render, create a new **Web Service**
3. Connect your repo, set root directory to `click-server/`
4. Runtime: **Docker**
5. Add environment variables if needed
6. Copy the service URL (e.g., `https://your-click-server.onrender.com`)
7. Use `https://your-click-server.onrender.com/click` in your HA REST command

### Deploy on VPS / Any Docker Host

```bash
cd click-server
docker build -t netflix-click-server .
docker run -d -p 8000:8000 --name click-server netflix-click-server
```

### Health Check

```bash
curl http://localhost:8000/health
```

---

## Sensor

The integration creates a sensor `sensor.netflix_confirm` with:

| Attribute | Description |
|-----------|-------------|
| `state` | Current status: `idle`, `connecting`, `connected`, `email_received`, `error` |
| `last_email` | Subject of the last matched email |
| `last_email_time` | ISO timestamp of the last email |
| `monitored_sender` | Which sender email is being watched |

---

## Event Data

When `netflix_confirm_email_received` fires, it includes:

```json
{
  "subject": "Важливо! Як оновити домогосподарство Netflix",
  "link": "https://www.netflix.com/ManageAccountAccess?g=...",
  "sender": "info@account.netflix.com",
  "timestamp": "2026-07-31T11:25:00"
}
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `LOGIN failed` | Use App Password, not regular Gmail password |
| Integration shows "error" | Check Home Assistant logs (`Settings → System → Logs`) |
| Click server returns 404 | Netflix may have changed their page — update `CONFIRM_SELECTORS` in `click-server/main.py` |
| Events not firing | Verify sender email and keywords match your emails |

---

## For Other Services

This integration works with any email confirmation flow:

1. Change `Sender Email` during setup
2. Update `keywords` to match your service's email subjects
3. Update `LINK_PATTERNS` in `custom_components/netflix_confirm/__init__.py` to match your service's URLs
4. Update `CONFIRM_SELECTORS` in `click-server/main.py` to match the confirmation button

---

## License

MIT
