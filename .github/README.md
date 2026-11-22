![Sortovia](https://akaguyver.github.io/kodi-repo/assets/sortovia-logo-horizontal.png)

[![Tests](https://github.com/sortovia/sortovia/actions/workflows/tests.yml/badge.svg)](https://github.com/sortovia/sortovia/actions/workflows/tests.yml)
[![Latest version](https://img.shields.io/github/v/release/sortovia/sortovia?label=latest&color=2EC4B6)](https://github.com/sortovia/sortovia/releases/latest)
[![Kodi 19+](https://img.shields.io/badge/Kodi-19%2B-17B2E7?logo=kodi&logoColor=white)](https://akaguyver.github.io/kodi-repo/)
[![License: MIT](https://img.shields.io/badge/license-MIT-B79CED)](../LICENSE)

# Sortovia

*Your library, on the right path.*

**Kodi Sorter is now called Sortovia.** Source code and bug reports: github.com/sortovia/sortovia

Sortovia is a free add-on for Kodi that turns a pile of downloads into the folders Kodi understands, so its
library recognises everything. It began as a tool for Kodi on an Xbox, with a phone as the hotspot, and it's now capable of much more.


```
E:\
├── TV\Show Name (Year)\Season 01\Show Name (Year) S01E02.mkv
├── Movies\Movie Name (Year)\Movie Name (Year).mkv
├── Comics\Series\<original file>.cbz
├── Music\Artist\Album\03 - Title.mp3
└── Tutorials\AutoCAD\<original file>.mp4
```

**You always see the plan first.** Nothing moves until you say so, and nothing is overwritten without your OK.

---

## Before you start

You need:
- **Kodi 19 or newer**, with an internet connection for the install.
- **Your files on a drive Kodi can see**, and enough free space on the drive they're going to.

That's all. A phone, a TMDb key and Real-Debrid are optional extras, and you can ignore them to begin with.

**New to Kodi on an Xbox?**
- Kodi is free in the **Microsoft Store** on the Xbox. Install it and open it once before you start.
- Plug your USB drive into the Xbox. Use a drive formatted as **exFAT** or **NTFS**. Kodi can't see a drive the Xbox
  wants to format for games, so if the Xbox offers to format it, say no.
- On the controller: **A** selects, **B** goes back, and the **Menu** button (three lines) opens extra options on the
  highlighted item. When Kodi asks you to type, an on-screen keyboard appears; a USB keyboard plugged into the Xbox works too.
- Kodi's **Settings** is the gear icon at the top left of Kodi's home screen.

Sortovia is built and tested on **Kodi 21 on an Xbox One S**. It uses Kodi's own file functions, so it should work on
other devices, but they haven't been tested yet. Try it on a few files first.

---

## Install it (about 5 minutes)

1. In Kodi, go to **Settings → System → Add-ons** and turn on **Unknown sources**. Choose **Yes** at the warning.
   (If you only see a few settings, change the level at the bottom left of that screen from *Basic* to *Standard*.)
2. Go back to **Settings → File manager → Add source**. Select the box that says `<None>`, type this address exactly,
   and choose **OK**:

   ```
   https://akaguyver.github.io/kodi-repo/
   ```

   In the box below it, name it `kodirepo`, then choose **OK** again.
3. Go back to **Settings → Add-ons → Install from zip file**. If a warning appears, choose **Yes**. Pick **kodirepo**, then
   the file that starts with **`script.kodisorter-`** (for example `script.kodisorter-2.3.20.zip`). Wait for the
   "Add-on installed" message in the top right.
4. Recommended: in the same Add-ons screen, choose **Install from repository → Kodi Add-on repository → VFS add-ons →
   Archive support → Install**. Without it, `.rar` and `.7z` files can't be unpacked.
5. Go back to Kodi's home screen and open **Add-ons → Program add-ons → Sortovia**. The welcome screen starts.

From then on, Sortovia offers its own updates when it opens. You can turn that off in its settings.

---

## Your first sort

The first time it opens, a welcome screen asks a few short questions: what device this is, what you want to sort, your
language, whether you already have library folders, and whether you want to use a phone. If you say yes to the phone, it
shows a QR code for the free **Sortovia Helper** phone app (see *Optional: use a phone* below). You can change every answer
later in **Settings → Help → Welcome screen**, and the QR code is in **Settings → Help → Get the phone app**.

**Getting around.** A side bar on the left is always there: **Home**, **Search**, **Downloads**, **Transfer / sort**,
**Music**, **Library** and **Settings**. Press Left to reach it and Right to go back to the page. **Y** opens Search and
**X** opens Downloads from anywhere; **B** goes back. A mouse and keyboard work too. Home shows the search box, what's
downloading, what just arrived in your library, and the switch that moves finished downloads by themselves.

Then:

1. Open **Transfer / sort → Choose folders and choices**.
2. **Where are the downloads?** Pick a folder or drive.
3. **Where do they go?** Pick the drive that holds your library (for example `E:\`), or your Movies or TV folder.
4. Answer the questions about better copies, audio language, NFOs, subtitles and leftovers. If you're unsure, the first
   option is the safe one.
5. Read the preview. It lists every move, everything it will skip and why, and anything worth checking.
6. Choose **Move now**. You can run it in the background and keep using Kodi.

### Then show Kodi the new folders

Kodi only lists folders you've added as sources. Add **each folder on its own**. In Sortovia,
**Settings → Help → Add your folders to Kodi** has the steps for your device.

| Folder | Where to add it | "This directory contains" |
|---|---|---|
| `TV` | Videos → Files → Add videos | TV shows |
| `Movies` | Videos → Files → Add videos | Movies |
| `Tutorials` | Videos → Files → Add videos | None |
| `Comics` | Pictures | (not asked) |
| `Music` | Music → Files → Add music | (not asked) |

> **Don't add a whole drive (such as `E:\`) as one source with a content type.** It overrides the folders inside it, and
> Kodi can remove your shows from the library and scan them as movies.

**On an Xbox**, Kodi's Add source browser doesn't list external drives, so type the path into the `<None>` box instead, for example:

```
win-lib://removable/E:\TV\
```

**If your drive's letter changes** (for example, plugging in or removing a USB stick turns `E:` into `D:`), your files are safe and don't need downloading again. Don't run Clean library. Instead, open **Library → Drive letter changed? Fix the library**. Sortovia checks your files really are on the new letter, saves a library backup for each letter in `_Kodi library backups`, and points Kodi's video and music libraries and Sortovia at the new letter. Then restart Kodi. Run it again whenever the letter changes.

---

## Settings

Open **Settings**.

| Setting | What it does | Starts as |
|---|---|---|
| Check for updates | Looks for a new version each time Sortovia opens | On |
| Daily library backup | Saves Kodi's library to your library drive once a day, only if the library has changed | On |
| Skip videos under 50 MB | Treats short videos as samples. Turn it off to sort short films and clips too | On |
| Rename movie titles to your language | Renames a movie named in another language. Needs a TMDb key | On |
| Use a phone as a download source | Shows the options for importing from your phone, and YouTube | Your welcome-screen answer |
| Copy logs to the phone | Saves Kodi's logs to the phone's `Download/SortoviaLogs` folder for your own records | On, once a phone is set up |
| Protect with a passcode | Encrypts your saved passwords and keys | Off |
| TMDb | Your free key, country and streaming services | Not set |

---

## Already have a library?

You can point each kind of file at your own folders, with any name on any drive (for example `D:\My Shows`, `F:\Films`).
New files are added there, and nothing already there is moved. Sortovia reuses your existing show, season and movie
folders: "Sams Sandwiches S15E01" goes into your `Sam's Sandwiches\Season 15`, not a new near-duplicate folder.

When you pick an existing TV or Movies folder, Sortovia checks whether Kodi's library can read it:
- how many of its videos are already in the library,
- whether the folder is set up as a Kodi video source,
- which files have names Kodi can't read.

If something's wrong, it tells you how to fix it and offers to reorganize the folder in place. You see the full list before
anything moves.

---

## Optional: use a phone as a download source

Sortovia can import files directly from your phone over a Wi-Fi connection, and copy Kodi's logs to it. Your Kodi device and the phone
must be on the same Wi-Fi, or your Kodi device must be on the phone's hotspot. Sortovia finds the phone by itself and asks for its
password once.

| | Android app | Android Termux | iPhone |
|---|---|---|---|
| Import files from the phone | Yes | Yes | Experimental |
| Copy logs to the phone | Yes | Yes | Experimental |
| Download from YouTube | Yes | Yes | No |
| Setup | Install one app | Paste one command | Terminal app |

### Android: the Sortovia Helper app (easiest)

Sortovia Helper is a free Android app. It shares the phone's **Download** folder with Kodi, with no commands to type.
It isn't on the Play Store, so Android asks you to allow it once.

**Install it**

1. On the phone, open this address in the browser (or, in Sortovia, open **Settings → Help → Get the phone app** and
   point the phone's camera at the QR code on the TV):

   ```
   akaguyver.github.io/kodi-repo/app
   ```

2. Tap **Download the app**. When it finishes, tap the downloaded file (or find it in **My Files → Downloads**).
3. If Android says it can't install apps from this source, tap **Settings**, turn on **Allow from this source**, then go back
   and tap **Install**.
4. On a **Samsung** phone, if it's blocked by **Auto Blocker**, turn that off in **Settings → Security and privacy → Auto
   Blocker**, install, then turn it back on.
5. If **Play Protect** warns about an unknown app, tap **More details → Install anyway**. It warns because the app isn't
   from the Play Store.

**Use it**

1. Open **Sortovia Helper**. Under **Phone settings**, tap each one and allow it: access to all files (so Kodi can see your
   Download folder), notifications, and running in the background (so copies don't stop).
2. Put the Xbox and the phone on the **same Wi-Fi**. Or turn on the phone's **Mobile hotspot** and connect the Xbox to it
   (Xbox **Settings → General → Network settings**).
3. Tap **Start sharing**. The app shows a password. The user name is always `kodi`.
4. In Sortovia, choose **Transfer / sort → Choose folders and choices**. At *Where are the downloads?* choose
   **My phone over Wi-Fi**, and type the password from the app. Sortovia finds the phone by itself and remembers the password.

Anything you put in the phone's **Download** folder can now be sorted straight into your library. Leave the app sharing
while files copy. The app updates itself: it offers new versions when they come out.

### Android: Termux (also gives you YouTube downloads)

1. Install **Termux** from **F-Droid** (f-droid.org/packages/com.termux). The Play Store version is outdated and doesn't work.
2. Open Termux and type this line, then tap **Allow** when Android asks about storage:

   ```
   pkg install -y curl && curl -fsSL https://akaguyver.github.io/kodi-repo/phone/install.sh | bash
   ```

   It takes a few minutes the first time. Run the same line again any time to update.
3. **To start Kodi Share,** open Termux and type:

   ```
   kodi-share
   ```

   It shows your password, then keeps running. Leave Termux open in the background while you use it.
4. In Sortovia, choose **My phone over Wi-Fi** and type the password.

To stop it, type `kodi-share stop` in Termux. To see the password again, type `kodi-share password`. Use only one share at a time:
stop `kodi-share` before using the Sortovia Helper app.

For a USB drive plugged into an Android phone, use the *primitive ftpd* app from F-Droid, and choose "USB drive on the phone" in Sortovia.

### iPhone: use a terminal app until there's an iOS app (experimental)

There's no iPhone app yet. These steps run the same kind of share in the free iSH terminal app. **They haven't been tested yet**,
and iSH is slow. iOS can also pause apps in the background, so keep iSH open on screen, with the screen on, while files copy.

1. Install **iSH Shell** from the App Store and open it.
2. Type these lines one at a time. The second line lets you pick a folder from the Files app, so choose the one holding your downloads:

   ```
   apk add rclone
   mount -t ios . /mnt
   ```

3. **To start Kodi Share,** type this, replacing `yourpassword` with a password you choose (letters and numbers are easiest to type on a TV):

   ```
   rclone serve webdav /mnt --addr :8080 --user kodi --pass yourpassword
   ```

4. Turn on **Personal Hotspot** and connect your Kodi device to it, or put both on the same Wi-Fi.
5. In Sortovia, choose **My phone over Wi-Fi** and type your password. Press Ctrl+C in iSH to stop.

If it doesn't work, please send a problem report so it can be fixed.

### Download from YouTube

YouTube downloads work with the Sortovia Helper app or the Android Termux setup above. Only download videos you're allowed to keep: your own, or ones the
creator permits. YouTube only allows downloads from a signed-in browser, so this needs your browser's cookies.

> **Your cookies file works like a password for your Google account.** Consider using a spare account. Automated downloading
> may be against YouTube's terms, and using it is at your own risk.

**Get the cookie extension.** Use the one called **cookies.txt, version 1.0**. It's marked for Firefox on Android, and other cookie extensions may not appear after installing:

1. In Firefox on the phone, open **akaguyver.github.io/kodi-repo/phone**.
2. **Press and hold** the file link and choose **Download link**. Tapping it normally may be blocked.
3. In Firefox, go to **Settings → About Firefox** and tap the Firefox logo **5 times** to turn on the debug menu.
4. Go back to **Settings**, choose **Install extension from file**, and pick `cookies-txt.xpi` from your Download folder. It's 87 KB.
5. Go to **Extensions → cookies.txt → Settings** and turn on *Run in private browsing*.

**Export your cookies.**

1. Open a **private tab**, sign in to youtube.com, and use the extension to export the cookies for that site, in Netscape format, into **Download**.
2. Close the tab without signing out.
3. **With Sortovia Helper:** keep sharing on. The app finds the cookies file the next time Sortovia talks to it, and moves it
   out of the shared folder to keep it private. **With Termux:** start Kodi Share by typing `kodi-share`. If it's already
   running, type `kodi-share stop` first.

Repeat this export if downloads start failing.

**Download.** In Sortovia, open **Search**, choose **YouTube** or **Both**, and tick the videos you want, then **Download the
ticked**. A YouTube link or playlist works too: paste it in the search box or use **Paste a link**. Follow them in
**Downloads**. Quality and cookies are in **Settings → YouTube**. Finished videos move into your library by themselves when
**Move finished downloads** is on, or choose **Downloads → Move finished to library**.

---

## If something goes wrong

**"Couldn't connect" when adding the install address, or the zip isn't listed.** Check you typed `https://akaguyver.github.io/kodi-repo/`
exactly, including the `https://` and the last `/`, and that your Kodi device is online.

**The drive doesn't appear in the Add source browser (Xbox).** Type the `win-lib://removable/...` path shown above instead
of browsing.

**My shows disappeared from the library or appeared as movies.** A source probably covers the whole drive. Remove that source,
add `TV` and `Movies` separately with the right content types, and scan again. **Library → Clean the library → Movies** removes
TV episodes wrongly listed as movies. Sortovia never deletes your video files for this.

**Kodi closed in the middle of a sort.** Open Sortovia and choose **Resume**.

**The Sortovia Helper app won't install.** Follow the steps under *Install it* in the phone section: allow installing from
your browser (or My Files), turn off Samsung's Auto Blocker for a moment, and choose **More details → Install anyway** if Play
Protect warns.

**Sortovia can't find the phone.** Check the share is running on the phone and that both devices are on the same Wi-Fi or
hotspot. A VPN on the phone can get in the way. If it still can't find it, type the phone's address when asked.

**A file was skipped.** The preview says why. Common reasons: it's under 50 MB (treated as a sample; you can turn that off in Settings),
it has no audio in your language, or a better copy already exists.

**The Firefox extension won't install.** Use the exact steps under *Download from YouTube*, including **Download link** and
**Install extension from file**.

**Something else.** Use **Settings → Help → Send a problem report**. Sortovia removes passwords, keys and addresses from
Kodi's log, shows you exactly what's in it, and only sends it if you agree. It goes on paste.kodi.tv, Kodi's public log site, and can include
file and folder names. Then scan the QR code with your phone to send the developer the link, which needs a free GitHub account.

---

## What it connects to

Sortovia has no accounts of its own, no ads and no analytics. It connects only to:

| Service | When | What it sends |
|---|---|---|
| GitHub | Update checks and updates | A normal web request |
| TVmaze | *Find missing episodes* | Show names |
| TMDb | Movie titles, *Where to watch*, if you add a key | Titles and your key |
| paste.kodi.tv | Only when you send a problem report | The cleaned log, after you've agreed |
| Real-Debrid | Only if you sign in | Your links and sign-in token |
| Sites whose feeds you add | When you open *My releases* | A normal web request to the address you added |
| Your phone | Only if you set one up | Files and logs, on your own network |
| YouTube | Only from the phone, if you use YouTube downloads | Your searches, links and cookies |

When the phone is set up, Sortovia looks for it by briefly checking the addresses on your local network.

**Your passwords and keys** stay on your own device, in Kodi's add-on data. To encrypt them, turn on **Settings → Protect saved
passwords and keys with a passcode**. You type the passcode once each time Kodi starts. It can't be recovered: if you forget it, you erase those
saved details and enter them again, and your files aren't affected. Without a passcode, they're stored as plain text.

---

## All the features

**Sorting and naming**
- TV episodes (`S01E02`, `1x02`, fansub `Show - 07`, double episodes) go to `TV\Show\Season NN\`.
- Movies (a title plus a year) go to `Movies\Title (Year)\`. With a TMDb key, a movie named in another
  language can be renamed to your language, including Russian titles written in Latin letters. You can turn this off in Settings.
- OVAs, specials, and opening/ending credits clips go to Season 00, which is Kodi's Specials.
- Music (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.opus` and more) goes to `Music\Artist\Album\`, named from the file's tags, then its folders. Albums by several artists go under `Various Artists`, and cover art moves with the album. Songs already in folders inside an artist's folder, podcasts, audiobooks, recordings and songs with no artist are left alone. Add `Music` to Kodi under **Music → Files → Add music**.
- **Fix music tags (MP3)**, in **Music**, updates tags to ID3v2.4 and gives each album one album artist and each collaboration an `ARTISTS` tag. Then Kodi shows one album, listed under each artist if **Settings → Media → Music → Show song and album artists** is on. You see every change first, and can undo it. **Music → Cover and artist art → Set album art from folders** uses the picture in an album's folder when Kodi shows no art.
- **Find genres (dry run)**, in **Music**, looks up tracks on Discogs and Last.fm, then lets you choose from your own genre list for each artist or single track. Orange came from Discogs, teal from Last.fm, and half of each from both, which start on. Your choices are saved and the report shows what each track would get. It changes no music files. Add your Discogs token, Last.fm key and genre list in Settings > Music genres.
- Comics (`.cbz/.cbr/.cb7/.cbt`, plus PDFs/EPUBs inside a "Comics" or "Manga" folder) go to `Comics\Series\`.
  `.cbr` comics become `.cbz`, which Kodi opens much faster. **Library → Comics** converts the ones already there and
  can turn pages for a monitor stood on its side.
- **Tutorials** go to `Tutorials\<program>\` and keep their original names. A video counts as a tutorial when its name says so
  ("tutorial", "full course", "for beginners" and similar), when it sits in a `Tutorials\<program>` folder, or when it comes
  from a YouTube download folder and names a known program. Anything else goes to `Other`.
- Subtitles go to `Subs\` next to their video, with a language tag. You can keep only the languages you choose.
- Separate audio tracks (`.mka/.ac3/.eac3/.dts`) are placed next to their video when the video has no audio in your language.
- Download-site prefixes, release tags and junk words are stripped. Names are made safe for NTFS and exFAT.

**Choosing between copies**
- Duplicates: keeps the better copy. Audio in your language wins first, then the higher resolution, then the bigger file.
  You choose whether it asks you, always replaces, or never replaces.
- Audio language check: videos with no audio in your language can be skipped, moved to a `_No <language>` folder, or deleted.
- Samples (videos named "sample", and videos under 50 MB unless you turn that off) are left alone. Tutorials are exempt from the size limit.

**Archives and leftovers**
- Videos inside `.zip`, `.rar` and `.7z` archives are unpacked.
- Release `.nfo` files become Kodi `.nfo` files using their IMDb links, and you can add quality tags to movie `.nfo` files.
- Replaced copies go to `_Replaced` and release leftovers go to `_Unpacked`, so you can delete them later. Exact duplicates and
  empty folders are removed, and `.nomedia` files keep Kodi's scan out of those folders.

**While it runs**
- Moves run in the background with progress for each file. Kodi stays usable.
- You can stop now or after the current file. If Kodi quits, it offers to **Resume**, and half copies are cleaned up.
- It can sort a drive in place, leaving files already in their place untouched.

**Real-Debrid** (optional, needs a premium account)
- Sign in with a QR code or a code on your phone. **Search** finds torrents and YouTube together; ticked torrents go to
  Real-Debrid. **Paste a link** takes a magnet link, a file-host link or a web page of links. Your Real-Debrid torrents, feeds and
  recent downloads are in **Downloads → Real-Debrid lists**. Finished files move into your library by themselves, or with
  **Downloads → Move finished to library**.
- **Automatic downloads:** anything you send to Real-Debrid downloads by itself as soon as it's ready. It works in the
  background, and carries on the next time you open Sortovia if Kodi was closed. Home and Downloads show its progress; select it there to pause or stop.
- **My releases:** add the RSS, Atom or JSON feed of your own uploads from any site you use, then tick releases to get them.
  Sortovia includes no sites and sends no searches: it reads only the feeds you add and filters them on your device. Feed
  addresses often contain a private key, so treat them like passwords. Only fetch what you have the right to download, and check
  your site's rules, because some private trackers don't allow debrid services.

**Library extras**
- *Library → Maintenance → Back up now*: Kodi's library export (with watched marks) plus its database file, saved on the library drive
  (`_Kodi library backups`) and your phone if you use one. Sortovia only backs up the library when changes have been made to it. It warns you if the library suddenly shrinks. *Restore the video library* gets one
  ready for Kodi's Import library.
- *Library → Clean the library* (TV, Movies or Music): removes entries that are in the wrong library, never files.
- *Find missing episodes*: compares your TV library with TVmaze and lists aired episodes you don't have.
- *Where to watch*: says per season whether a show is on your services, free with ads, on another subscription, or available to
  buy or rent. It uses TMDb's data and needs a free TMDb key.
- *Transfer / sort → Free up space*: shows what's using the device's storage and clears leftovers.
- *View a text / NFO file*: reads old DOS-style NFO art correctly.

---

## Version history

In Sortovia: **Settings → Help → Version history**.

## How it's built

See the [engineering notes](../DEVELOPMENT.md) for the code layout, tests and design decisions.

## Licence and credits

Sortovia is free software under the [MIT licence](../LICENSE.txt), and comes with no warranty. It moves and deletes files when you
approve it, so keep a backup of anything you can't replace. Only use it with content you have the right to keep.

The Sortovia name and logo aren't covered by the MIT licence; see the licence file for details.

Sortovia isn't affiliated with or endorsed by Kodi or the XBMC Foundation, Microsoft, YouTube or Real-Debrid.

QR codes are drawn with the [QR Code generator library](https://www.nayuki.io/page/qr-code-generator-library) by Project Nayuki
(MIT licence), included as `qrcodegen.py`.
