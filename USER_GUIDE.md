# PlantHub user guide

PlantHub tells you each day which plants to check, how to test their soil, and what else they need. This guide shows what the app can do and how to use it.

The app is in German, so the guide uses the German button names and explains them. To install PlantHub, see the [README](README.md).

<p align="center">
<img src="docs/guide/today.png" width="240" alt="Today screen with three plants to check">
<img src="docs/guide/plant.png" width="240" alt="Page of a Monstera with the next check date">
<img src="docs/guide/calendar.png" width="240" alt="Calendar with the coming weeks">
</p>

**Contents**

1. [How it works](#1-how-it-works)
2. [First steps](#2-first-steps)
3. [The daily round](#3-the-daily-round)
4. [Your plants](#4-your-plants)
5. [Feeding, repotting and other tasks](#5-feeding-repotting-and-other-tasks)
6. [Finding the right place](#6-finding-the-right-place)
7. [When a plant has a problem](#7-when-a-plant-has-a-problem)
8. [Calendar](#8-calendar)
9. [Holidays](#9-holidays)
10. [Reminders on your phone](#10-reminders-on-your-phone)
11. [Plants outside](#11-plants-outside)
12. [People, settings and backup](#12-people-settings-and-backup)
13. [Questions and answers](#13-questions-and-answers)
14. [German button names](#14-german-button-names)

## 1. How it works

**PlantHub asks you to check the soil, not to water blindly.** Too much water is the most common way to lose a houseplant. On the day a plant is due, you test the soil and tap what you found.

**It learns from your answers.** If the soil is often still moist, PlantHub waits a little longer next time. If it was far too dry, it asks sooner. Every plant learns its own interval, separately for the brighter and the darker months.

**It knows your seasons.** PlantHub calculates the length of the day where you live and moves smoothly between two intervals. The app names the months instead of "summer" and "winter": in Basel "März bis September" and "Oktober bis Februar", in Sydney "September bis April" and "Mai bis August". Near the equator, one interval covers the whole year.

**You find everything in the bar at the bottom:**

| Button | What it opens |
| --- | --- |
| **Heute** | What needs doing today |
| **Pflanzen** | All your plants |
| **Neu** | Add a plant |
| **Kalender** | The coming weeks and the care year |
| **Mehr** | Places, holidays, categories, fertilisers, settings |

## 2. First steps

### Choose your town

After you set the password, PlantHub asks where you live. Type your town, tap **Suchen** and pick the right one. PlantHub needs it for the seasons, the light at your windows, the time and the weather. Without internet, you can enter coordinates instead.

Moved? Change it under **Mehr → Ort und Wetter**. Your plants keep what they have learned.

<p align="center"><img src="docs/guide/town.png" width="240" alt="Choosing the town"></p>

### Create your places

A place is one exact spot, such as "Fensterbank, Wohnzimmer". Create two or three before your first plant, because the light there affects how often a plant needs water.

1. Open **Mehr → Plätze → Neuer Platz**.
2. Enter the room (**Raum**) and the spot (**Platz**).
3. Choose inside (**Drinnen**) or outside (**Draussen**), and tap the direction the window faces. The compass on your phone shows it.
4. For a room, choose the window size (**Normal** or **Grosse Front**, a window front from floor to ceiling and several metres wide). Enter the distance to the window, and tick a curtain or a radiator nearby.
5. Look at the light for each month. PlantHub estimates it from your entries. If a month is wrong, tap it to change it.
6. Tap **Platz speichern**.

The four levels are the words you find on plant labels:

| Level | In a room | Outside |
| --- | --- | --- |
| **Sonnig** (sunny) | A lot of direct sun, for example at a south window | More than about 6 hours of sun |
| **Hell** (bright) | Close to a window, little direct sun | Not used, half shade is enough |
| **Halbschattig** (half shade) | Some distance from the window, or at a north window | About 3 to 6 hours of sun |
| **Schattig** (shady) | Deep in the room | Less than about 3 hours of sun |

<p align="center"><img src="docs/guide/place.png" width="240" alt="Form for a new place"></p>

### Add a plant

Tap **Neu** and go through three short steps:

<table>
<tr>
<td align="center"><img src="docs/guide/new-1.png" width="230" alt="Step 1: photo, name and species"></td>
<td align="center"><img src="docs/guide/new-2.png" width="230" alt="Step 2: choose a category"></td>
<td align="center"><img src="docs/guide/new-3.png" width="230" alt="Step 3: place and last watering"></td>
</tr>
<tr>
<td valign="top"><b>1. Plant.</b> Take a photo and enter a name. If you know the species, choose it from the list of about 350. Other common names work too.</td>
<td valign="top"><b>2. Category.</b> For known species it is already selected. Otherwise pick the picture that fits, or <b>Weiss nicht</b> ("don't know").</td>
<td valign="top"><b>3. Place.</b> PlantHub suggests the best spots for this plant. Choose one, and enter when you last watered. Under <b>Topf und Herkunft</b> you can add pot size and material.</td>
</tr>
</table>

The **category** fills in watering, light and feeding with suitable starting values. There are 14, from tropical plants to balcony flowers. A small pot, a clay pot or a dark spot adjusts the first interval automatically. Known species also bring their own values, for example a higher minimum temperature.

## 3. The daily round

Open **Heute**. Your plants are grouped by room, and the small pot shows how deep to test the soil.

<table>
<tr>
<td align="center"><img src="docs/guide/today.png" width="230" alt="Plants to check today"></td>
<td align="center"><img src="docs/guide/answers.png" width="230" alt="More answers for one plant"></td>
<td align="center"><img src="docs/guide/undo.png" width="230" alt="Confirmation with undo button"></td>
</tr>
<tr>
<td valign="top">Test the soil, then tap one of the two buttons.</td>
<td valign="top">The three dots offer more answers.</td>
<td valign="top">Wrong tap? <b>Rückgängig</b> takes it back.</td>
</tr>
</table>

| What you find | Tap | What happens |
| --- | --- | --- |
| The soil was right and you watered | **Gegossen** | Next check after the normal interval |
| The soil is still moist, so you didn't water | **Noch feucht** | It asks again in a few days, and the interval grows by 10% |
| The soil was far too dry and you watered | **⋯ → Gegossen, war viel zu trocken** | The interval shrinks by 15% |
| You have no time today | **⋯ → Morgen wieder erinnern** | It asks again tomorrow; nothing else changes |

**Watering a whole room:** tap **Alle gegossen** next to the room name. Remove the tick from any plant you left out, then confirm.

<p align="center"><img src="docs/guide/room.png" width="240" alt="Several plants of one room ticked at once"></p>

**Looking ahead:** tap a day in the week strip at the top to see what is expected then.

**Below the plants** you find other tasks due today (**Ausserdem**), a tip, and everything you entered today. You can undo entries there too.

## 4. Your plants

**Pflanzen** shows all plants with a photo. The blue bar shows roughly how much time is left until the next check. Search by name, or tap a room to filter.

<table>
<tr>
<td align="center"><img src="docs/guide/plants.png" width="230" alt="All plants"></td>
<td align="center"><img src="docs/guide/plant.png" width="230" alt="Page of one plant"></td>
<td align="center"><img src="docs/guide/history.png" width="230" alt="History of one plant"></td>
</tr>
<tr>
<td valign="top">All plants, with search and room filter</td>
<td valign="top">One plant, with watering at the top</td>
<td valign="top">Everything that happened, and who did it</td>
</tr>
</table>

On a plant's page, five round buttons let you add something quickly:

| Button | Use it for |
| --- | --- |
| **Foto** | A new photo. One a month shows how the plant changes. |
| **Notiz** | Anything you noticed, such as a new leaf |
| **Umtopfen** | A new pot |
| **Problem** | Pests, yellow leaves and other trouble |
| **Weitere** | Your own task, a measured value, or a question for an AI |

The three tabs below hold the rest: **Pflege** (care plan and tips), **Verlauf** (photos and history) and **Steckbrief** (all details).

**Forgot to enter a watering?** Tap **Anderes Datum oder zu trocken** and choose the day.

**Change anything:** tap the pencil at the top right. You can set your own intervals there, move the plant to another place or change its category. **Startwerte neu laden** sets everything back to the values for its species.

**Gave a plant away, or it died?** Tap the pencil, then **Ins Archiv** at the bottom. It disappears from the daily list, but its photos and history stay.

### Ask an AI

**Weitere → KI fragen** prepares a question with all details of your plant. Copy it, paste it into any AI app and add what you want to know. PlantHub itself sends nothing.

<p align="center"><img src="docs/guide/ai.png" width="240" alt="Prepared question for an AI app"></p>

## 5. Feeding, repotting and other tasks

Each plant gets its own care plan from its category. Tasks appear on **Heute** only in the months that suit the plant.

<table>
<tr>
<td align="center"><img src="docs/guide/plan.png" width="230" alt="Care plan and tips of one plant"></td>
<td align="center"><img src="docs/guide/repot.png" width="230" alt="Entering a repotting"></td>
</tr>
<tr>
<td valign="top">Care plan with tips for this plant, place and season</td>
<td valign="top">Repotting with the new pot, soil and state of the roots</td>
</tr>
</table>

- **Feeding (Düngen)** is only suggested when the soil is moist. It pauses for 6 weeks after repotting, for 4 weeks after buying, and while a plant is sick.
- **Repotting (Umtopfen)** also resets what PlantHub learned about watering, because a new pot dries differently.
- **Pruning (Schneiden)** is a reminder to look. Only cut if it is needed.

When a task is due, tap **Erledigt** if you did it. Tap the task itself to postpone it by 3 days or to say that it isn't needed this time.

**Your own fertilisers:** enter them once under **Mehr → Dünger**, with the dose. Then choose one for a plant with the pencil, and the dose shows up in its feeding task.

**Your own tasks:** use **Weitere → Eigene Aufgabe**, for example "moisten the moss pole every 7 days".

**Rounds for all plants:** some jobs come once for the whole home instead of for each plant.

| Round | How often |
| --- | --- |
| Check for pests | Every 14 days |
| Take a photo of every plant | Every 30 days |
| Dust the leaves | Every 45 days |
| Flush the soil, if you feed a lot or have hard water | Every 120 days |

Change them or switch them off under **Mehr → Runden für alle Pflanzen**.

## 6. Finding the right place

PlantHub compares what a plant needs with the light at its spot, for every month. If the two don't match, it tells you why and shows better places in your home, if you have any.

<table>
<tr>
<td align="center"><img src="docs/guide/places.png" width="230" alt="All places with their plants"></td>
<td align="center"><img src="docs/guide/place-page.png" width="230" alt="One place with its light over the year"></td>
<td align="center"><img src="docs/guide/spot.png" width="230" alt="Warning that a spot is too sunny"></td>
<td align="center"><img src="docs/guide/better.png" width="230" alt="List of better places"></td>
</tr>
<tr>
<td valign="top"><b>Mehr → Plätze</b> shows who stands where. Orange means the place doesn't quite fit.</td>
<td valign="top">Tap a place to see its light for each month and what would grow well there.</td>
<td valign="top">The plant's page explains the reason. Tap it to see better places.</td>
<td valign="top">All better places, the best first.</td>
</tr>
</table>

**A plant in the wrong spot:** tap the warning on its page. You see every place in your home that would suit it better, the best first. Tap **Umstellen** once you have moved the pot, and the watering interval adjusts to the new light. **Rückgängig** takes it back.

**What fits here (Passt hierhin):** each place lists your own plants that would do better there, and separately a few ideas to buy.

The light is an estimate from the direction, the distance and the path of the sun. It does not know about a tree outside or a plant lamp. Tap **Monate anpassen** and set the months yourself: one tap on a month goes to the next level, and a tap on a level sets all months.

You can also change a plant's place at any time with the pencil.

## 7. When a plant has a problem

1. Open the plant and tap **Problem**.
2. Describe what you see. The usual pests and symptoms are suggested as you type.
3. Add the treatment and, if it needs repeating, every how many days.

<p align="center"><img src="docs/guide/problem.png" width="240" alt="Reporting a problem"></p>

The plant is now marked as sick and feeding pauses. PlantHub reminds you when to repeat the treatment. Tap **Gelöst** once it has recovered.

## 8. Calendar

<table>
<tr>
<td align="center"><img src="docs/guide/calendar.png" width="230" alt="Calendar grid with plants per day"></td>
<td align="center"><img src="docs/guide/year.png" width="230" alt="Care year with feeding, repotting and pruning"></td>
</tr>
<tr>
<td valign="top">Blue numbers are plants to check, green numbers are plants you watered. Orange dots are other tasks or entries.</td>
<td valign="top">Further down, the care year (<b>Pflegejahr</b>) shows the months for feeding, repotting and pruning.</td>
</tr>
</table>

- **See one day:** tap it. Tap it again, or tap **Ganzen Monat zeigen**, to see the whole month.
- **Change the month:** use the arrows. You can look 12 months ahead, and back to your first entry.

Future dates are a forecast. Your answers move them.

## 9. Holidays

1. Open **Mehr → Ferien** and enter your departure and return.
2. PlantHub shows what to water before you leave, and a list for whoever looks after your plants.
3. Tap **Drucken oder als PDF teilen** at the bottom.

<p align="center"><img src="docs/guide/holiday.png" width="240" alt="Watering plan for the holidays"></p>

The daily reminder pauses while you are away.

## 10. Reminders on your phone

PlantHub sends at most one summary a day, and only when something is due. Set it up once on each phone:

1. Install the free app **ntfy** from the App Store or Play Store.
2. In PlantHub, open **Mehr → Erinnerungen** and copy the topic (**Thema**).
3. In ntfy, tap **+**, paste the topic and subscribe.
4. Back in PlantHub, tap **Testnachricht senden**. The message should arrive on every phone you set up.

<p align="center"><img src="docs/guide/reminders.png" width="240" alt="Setting up reminders"></p>

You can change the time on the same page. Keep the topic to yourself, because anyone who knows it can read your reminders.

## 11. Plants outside

Create the place as **Draussen**, and tick **Regengeschützt** if no rain gets there. PlantHub uses the weather of your town.

| Weather | What PlantHub does |
| --- | --- |
| 5 mm of rain or more | Moves the check to the next day, unless the place is sheltered |
| 30 °C or more | Asks you to check the pots that day |
| Frost all day | Doesn't ask you to water |
| Too cold for a plant tonight | Sends a warning in the evening, from 18:00 |

Balcony flowers take a break in winter (**Winterpause**). The plant's page shows when it ends.

## 12. People, settings and backup

### People

PlantHub works for one person or as many as you like. Everyone uses the same password, and the history shows who did what.

- **Add someone:** open **Mehr → Personen**, enter the name and tap **Hinzufügen**.
- **Rename or remove someone:** tap the name. Entries in the history stay. At least one person always remains.
- **Choose who uses a phone:** tap your name at the top of **Mehr**. With only one person, there is nothing to choose.

<p align="center"><img src="docs/guide/people.png" width="240" alt="List of people with a field to add another"></p>

### Settings and backup

All settings are at the bottom of **Mehr**.

- **Recognise plants from a photo:** create a free account at [my.plantnet.org](https://my.plantnet.org), copy the API key and paste it under **Pflanzen erkennen**. A new button then appears when you add a plant. Your photo is sent to Pl@ntNet only when you tap it.
- **Backup:** runs every night, at first onto the Pi's own disk. The [README](README.md#backup-and-restore) shows how to use a USB stick instead. **Alles herunterladen** saves all plants and photos to your device.
- **Categories:** under **Mehr → Kategorien** you can change the starting values or copy a category to make your own. Plants you already have stay as they are.
- **Dark mode:** follows your phone's setting.

<p align="center">
<img src="docs/guide/categories.png" width="240" alt="Categories with their starting values">
<img src="docs/guide/dark.png" width="240" alt="Dark mode">
</p>

On a computer or tablet, the menu moves to the side:

<p align="center"><img src="docs/guide/desktop.png" width="700" alt="PlantHub on a wide screen"></p>

## 13. Questions and answers

**The dates seem wrong at first. Is that normal?**
Yes. The app starts with general values. After a few honest answers per plant, the dates fit your home better.

**I watered although the soil was still moist. What do I tap?**
**Gegossen**. The next check then follows after the normal interval.

**The feeding reminder doesn't appear. Why?**
It is probably outside the feeding months, or the plant is new, sick or freshly repotted. The plant's **Pflege** tab shows the reason for a pause and the next date.

**Can I set different intervals for each month?**
No, and you don't need to. The two values blend with the length of the day, and your answers correct the rest.

**A place far from a south window gets sun in winter but none in summer. Is that right?**
Yes. The winter sun is low and shines deep into the room. The summer sun is high and only reaches the floor near the window. The day is still much brighter in summer right at the window.

**I had plants before version 2. Do they get the new species values?**
Not by themselves, because their intervals are already learned. If you want them, tap the pencil and use **Startwerte neu laden**.

**Does it work when I'm not at home?**
Reminders do. The app itself opens only in your home network.

**Does it work without internet?**
Yes, except for reminders, weather and plant recognition.

**Can I rely on the "Giftig" (toxic) label?**
It is only a hint. If someone has eaten part of a plant, contact a poison centre right away. In Switzerland, call [Tox Info Suisse](https://www.toxinfo.ch/) on 145, day or night. If the person is unconscious or struggling to breathe, call 144.

**I forgot the password. What now?**
It can be reset on the Pi in a minute, and your plants stay. See [Reset the password](README.md#reset-the-password) in the README. If you still know it, change it under **Mehr → Passwort**.

**The page doesn't open.**
Check that your phone is on the home Wi-Fi. If `planthub.local` doesn't work, use the Pi's IP address instead (see the [README](README.md)).

## 14. German button names

| German | English |
| --- | --- |
| Heute | Today |
| Pflanzen | Plants |
| Neu | New |
| Mehr | More |
| Gegossen | Watered |
| Noch feucht | Still moist |
| Alle gegossen | All watered |
| Rückgängig | Undo |
| Erledigt | Done |
| Düngen | Feed |
| Umtopfen | Repot |
| Schneiden, Rückschnitt | Prune |
| Platz | Place |
| Ort | Town |
| Umstellen | Move |
| Pflege | Care |
| Verlauf | History |
| Steckbrief | Profile |
| Gelöst | Solved |
| Ferien | Holidays |
| Hinzufügen | Add |
| Erinnerungen | Reminders |
| Speichern | Save |

The plants in the screenshots are examples.
