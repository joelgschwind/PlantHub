# PlantHub

A private plant hub for your home. It runs on a Raspberry Pi, opens in the browser of any phone in
your network, and tells you each day which plants to check. The app itself is in German.

**New here? The [user guide](USER_GUIDE.md) shows every feature with screenshots.**

![Today, plant page, plant list and calendar on a phone](docs/screens.png)

- **Check first, then water.** You answer "Gegossen", "Noch feucht" or "war zu trocken", and the
  interval of that plant adjusts, separately for summer and winter.
- **14 categories with default values**, from tropical plants to balcony flowers. Editable, and you can add your own.
- Feeding, repotting, pruning and your own tasks, each with active months. Feeding pauses for new, sick or
  freshly repotted plants and never appears on dry soil.
- **About 350 species** with their own values where they differ from the category.
- **Works anywhere in the world.** Seasons, time zone, light and weather follow the town you choose.
- Places with light for every month, calculated from the sun's path and eight window directions. The hub warns
  when a plant does not fit, suggests better spots, and lists plants that would suit a place.
- Rain, heat and frost for plants outside (Open-Meteo, no account needed).
- One daily reminder on iPhone and Android through the free ntfy app.
- For one person or as many as you like. The history shows who did what.
- Photo diary, problems and treatments, fertilisers, calendar, holiday watering sheet, undo.
- Optional: name a plant from a photo with a free Pl@ntNet key.

## Install on the Raspberry Pi

You need Raspberry Pi OS (64-bit) and a terminal on the Pi.

1. Install Docker:

   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER
   ```

2. Give the Pi the name `planthub`, then restart it:

   ```bash
   sudo raspi-config nonint do_hostname planthub
   sudo reboot
   ```

3. Download and start PlantHub:

   ```bash
   git clone https://github.com/joelgschwind/PlantHub.git
   cd PlantHub
   docker compose up -d --build
   ```

4. Open **http://planthub.local:8080** on your phone **right away** and choose the household password.
   Until you do, anyone in your network could set it.
   If the name does not work, use the Pi's IP address (`hostname -I`), for example `http://192.168.1.50:8080`.

5. Add it to the home screen: on iPhone *Share → Add to Home Screen*, on Android *Menu → Add to Home screen*.

6. Choose your town when the app asks for it. Then open **Mehr → Erinnerungen** and follow the three steps.

PlantHub starts by itself after a power cut. In your router, give the Pi a fixed address.

## Update

```bash
cd PlantHub
git pull
docker compose up -d --build
```

Your plants, history and learned intervals stay. When you update to version 2, the app asks once for your town if
you have not entered one yet.

## Backup and restore

A backup runs every night into the `backup` folder; the last 14 days are kept. That folder is on the same
disk as the app, so point it to a USB stick or network drive:

```bash
cp .env.example .env
nano .env        # set PLANTHUB_BACKUP_DIR=/media/usb/planthub
docker compose up -d
```

Make sure the drive is mounted automatically at startup. Otherwise the backups land on the Pi's own disk.

To restore a nightly backup:

```bash
docker compose stop
docker compose run --rm planthub python -m app.backup restore /backup/planthub-2027-01-31.db
docker compose up -d
```

A file from *Alles herunterladen* (`.zip`) works the same way; copy it into the backup folder first.

## Reset the password

Forgot the household password? You need access to the Pi, but no plants, photos or settings are lost.

1. Open a terminal on the Pi and run:

   ```bash
   cd PlantHub
   docker compose exec planthub python -m app.auth reset
   ```

2. Open PlantHub on your phone **right away**. Until a new password is set, anyone in your network could choose one.
3. Enter a new password, choose who you are if the app asks, and tap **Passwort speichern**.
4. Sign in again on all other phones with the new password.

If the command says that the service is not running, start it with `docker compose up -d` and try again.

Do you still know the password? Then change it in the app under **Mehr → Passwort**.

## Privacy and security

- Plants, photos, password and reminder topic stay in the `data` folder on the Pi. Git ignores it.
- Do not open a port to the internet. For access from outside, use a VPN such as Tailscale.
- Reminder texts pass through ntfy.sh. The topic works like a password. You can enter your own ntfy server instead.
- Open-Meteo receives the town you search for and its coordinates, and Pl@ntNet only the photos you ask it to identify.

## Code

| File | Purpose |
| --- | --- |
| `app/care.py` | Care rules as pure functions |
| `app/catalog.py` | Categories and tips |
| `app/species.csv` | Species; a value is only filled in where it differs from the category |
| `app/sun.py` | Sun position, day length, light per month |
| `app/where.py` | The home location, used by seasons, clock and light |
| `app/services.py` | Everything that changes plant data |
| `app/main.py` | Web pages |
| `app/jobs.py` | Reminder, weather, frost alert, backup |
| `app/online.py` | ntfy, Open-Meteo, Pl@ntNet |
| `app/db.py` | SQLite tables and migrations |
| `app/static/style.css` | Design: colours and sizes are at the top |
| `app/static/sprite.svg` | Icons (Lucide, ISC license) and plant illustrations |

Python 3.13 with FastAPI, SQLite and server-rendered pages. No build step.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload --port 8080
```

Planned next: MQTT sensors (the `readings` table is ready), a wall display view, QR stickers.

The font is Schibsted Grotesk (SIL Open Font License).

Default values and toxicity notes come from common practice and carry no guarantee.
