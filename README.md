# Screenshot Organizer

> **Mac only for now.** Needs macOS 13 or later. There is no Windows or Linux version.

A small Mac menu bar app that sorts screenshots into one folder per day:

```
~/Desktop/Screenshots/
  Screenshots 2026-12-21/
  Screenshots 2026-12-22/
    Screenshot 2026-12-22 at 9.41.00 AM.png
```

It handles loose screenshots directly in Desktop, Documents and Downloads. Subfolders and screen recordings are left alone. The day comes from the file name, or from the file's creation date if the name has none. Nothing is deleted or overwritten: if a name is already used that day, the file gets a number.

## Install

1. Download [Screenshot-Organizer.zip](https://github.com/realanshuman/screenshot-organizer/releases/latest/download/Screenshot-Organizer.zip) and open it to unzip. It works on Apple silicon and Intel Macs.
2. Drag **Screenshot Organizer** to your `Applications` folder.
3. Open it. macOS will block it the first time, because the app is not notarized by Apple. Go to **System Settings > Privacy & Security**, scroll down and click **Open Anyway**. (On macOS 13 and 14 you can also right-click the app and choose **Open**.)
4. Look for the photos icon in the menu bar. If macOS asks for access to your Desktop, Documents or Downloads, click Allow.

The app uses the Python that comes with Apple's Command Line Tools. If you don't have them, macOS offers to install them, or you can run `xcode-select --install`.

The daily run is off until you click **Organize Daily** in the menu.

## Build it yourself

Needs Apple's Command Line Tools.

```bash
./build.sh
mkdir -p ~/Applications
ditto "build/Screenshot Organizer.app" ~/Applications/"Screenshot Organizer.app"
open ~/Applications/"Screenshot Organizer.app"
```

macOS may ask for folder access again after a rebuild.

## Menu

| Item | What it does |
|---|---|
| Organize Now | Files all loose screenshots, including today's |
| Undo Last Run… | Puts the last run's files back, after confirming |
| Open Screenshots Folder | Opens the sorted folder |
| Organize Daily | Runs at 12:05 AM, or on wake, and leaves the current day's screenshots alone |
| Open at Login | Shows the icon after a restart; the daily run works either way |

## Command line

`organize_screenshots.py` does all the file work and also runs on its own:

```bash
python3 organize_screenshots.py preview                   # changes nothing
python3 organize_screenshots.py run
python3 organize_screenshots.py run --from ~/Some/Folder  # include another folder
python3 organize_screenshots.py undo
python3 organize_screenshots.py uninstall                 # removes the app and daily run
```

Undo logs are kept in `~/Library/Application Support/Screenshot Organizer`.

## Files

- `main.swift`: the menu bar app
- `organize_screenshots.py`: finding, moving, undo and the daily schedule
- `build.sh`: builds the app and the download zip into `build/`

## License

[MIT](LICENSE)
