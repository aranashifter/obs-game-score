# OBS Live Scoreboard (Football & Cricket)

A free, TV-style score overlay for OBS Studio, controlled from your phone. It runs on your own laptop from a single Python file.

## Features

**Football**
- Compact score bar with flags, tournament logo, match stage and red cards
- Match clock with added time, extra time and penalty shootout
- Goal, card, substitution and offside popups with player photos
- Large scoreboard with goal scorers
- Line-ups with formations and drag-and-drop player positions
- Match stats and a removable event log

**Cricket**
- Runs, wickets, overs, extras and free hit
- Striker, non-striker and bowler tracking
- Dismissal types with fielder selection
- Batting card, bowling card, runs per over and target screens

**General**
- Live preview on the phone
- Team names, colors, logos, players and photos saved on the laptop

## Requirements

- Python 3 (no extra packages)
- OBS Studio
- A phone on the same Wi-Fi network as the laptop
- Internet is optional (only used to load the display font)

## Quick start

1. Run the server:
   ```
   python scoreboard_pro.py
   ```
2. In OBS, add **Sources → Browser**:
   - URL: `http://localhost:8000/`
   - Width: `1920`, Height: `1080`
3. On your phone, open the **Phone control** link shown in the terminal (ends with `/control`).
4. Choose Football or Cricket, set up your teams, and start scoring.

If Windows Firewall asks, allow access on **private networks**.

## Notes

- Match data is saved in `match_data.json` next to the script.
- There is no password. Anyone on the same network can open the control page, so use a trusted Wi-Fi.
- Video replay is not included. Use the OBS **Replay Buffer** for that.

## Disclaimer

This is an independent project. It is not affiliated with or endorsed by FIFA, UEFA, ICC or any league.
