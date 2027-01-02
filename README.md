# umber-finch-check

Did Umber Finch, Glistening Summit or Sift run in Claude Desktop on your computer?

*Made by [Rokas](https://rokas.dev), who is also making [Nopular](https://nopular.com), a free daily game launching on 10 January.*

In December 2026, people found that Claude Desktop had been checking users' computers in ways they hadn't been clearly told about. `umber_finch_check.py`, the script in this repo, looks for what three of those checks leave behind.

`umber_finch_check.py` only reads files on your computer, doesn't use the network, and never prints your account ID, chat titles or keys.

*Last updated 31 December 2026. This project isn't affiliated with Anthropic.*

## What the three checks do

- **[Umber Finch](#umber-finch)** was Anthropic's hidden check of your computer. Anthropic [says](https://support.claude.com/en/articles/19289096-removing-a-fraud-prevention-test-from-claude) it collected hashed device identifiers, hardware details, disk encryption and antivirus status, whether you used a VPN or proxy, your region, and whether certain tools were present. It says it didn't collect chats, documents or anything typed. [LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report) found that the code could also look at usernames, open ports and running sessions, and count key presses and mouse events for five seconds, without reading which keys.
- **[Glistening Summit](#glistening-summit)** was Anthropic's check in Claude's web code. According to [LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report), it could read browser and device details, such as your graphics card, memory, processor and languages, and draw a hidden test image that helps tell devices apart. Nobody has shown that it sent this from a real computer.
- **[Sift](#sift)** is code from an outside fraud-detection company. LiteLoaderCC [recorded](https://github.com/LiteLoaderCC/claude-risk-control-report) it sending your account ID, the page's title and address, screen and time zone details, whether you use an ad blocker or private window, and fingerprints based on how your computer draws images and plays sound. The title can be a [chat title](#sift).

All three are described as fraud prevention, by Anthropic or in its own code.

| | Is it in the app? | What `umber_finch_check.py` can tell you |
|---|---|---|
| **Umber Finch** | Removed in 20.3155.2 ([Anthropic](https://support.claude.com/en/articles/19289096-removing-a-fraud-prevention-test-from-claude), [LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report)) | Whether it started, was activated, or had a report accepted |
| **Glistening Summit** | In 20.3155.2, but gone from 20.10192.1 ([LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report), and my own copy) | Whether it started |
| **Sift** | Still in 20.10192.1 ([LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report), and my own copy) | Whether it ran, and whether the requests still saved on your computer include chat titles |

20.10192.1 is the version I have installed, from 29 December. Someone with 20.12914.0 on Windows [got the same result](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8264407746). Newer versions may be different.

## Usage

**Run it soon, and before you clear Claude's cache, reinstall or uninstall it.** Claude clears old logs and cached requests over time, and then the script can't find them.

Download `umber_finch_check.py`, read it, then run it with Python 3.9 or newer:

```
python3 umber_finch_check.py
```

On Windows, use `py` instead of `python3`, and quit Claude completely first. Windows locks its cache while it's open, so the Sift check can't read it. That check can take a minute if Claude's cache is large.

This only applies to the Claude Desktop app. It doesn't check claude.ai in your browser, the phone apps, or Claude Code in a terminal.

## Reading the results

Each check gets its own result. Finding nothing for one says nothing about the other two. These are the results from my Mac:

```
RESULT: UMBER FINCH
   NO TRACE FOUND. Your logs cover the affected versions you had and show other
   helpers starting, so it probably did not run in that period.

RESULT: GLISTENING SUMMIT
   IT STARTED, next run planned for 2026-12-28 14:17
   This doesn't show whether the server accepted a report.

RESULT: SIFT
   IT RAN. Requests to Sift still in Claude's cache: 50
      with your account ID: 50
      with the title of a chat, project or similar: 0
      with the address of a chat, project or similar: 0
   Claude clears older requests, so there may have been more.
```

| Check | Result | What it means |
|---|---|---|
| **Umber Finch** | It started | Claude asked the server whether to run it. On its own, this doesn't mean it ran |
| | It was activated | The server sent the key that unlocks it |
| | It ran | The server accepted a report from your computer |
| **Glistening Summit** | It started | It got as far as contacting the server, or was about to |
| | It prepared a report | A report was about to be sent. This is only recorded after a single sign-on login |
| **Sift** | It was loaded | Sift's code is in the cache, but no requests are |
| | It ran | Requests were sent to Sift. The script counts how many include your account ID, or the title or address of a chat or project |

**Finding nothing isn't proof that nothing happened.** Logs get rotated, records can be deleted, and Claude clears its cache.

`INSTALLED APP` at the top shows which of the three are in the version you have now, not whether they ran. Claude also loads newer web code from its website, so Glistening Summit and Sift can run without being in the installed app.

If you use the script in another script, the exit code is 0 if it found at least one of the three, 1 if it checked all three and found nothing, and 2 if it found nothing but couldn't check at least one. Most people will probably get 0, because Sift is common.

## What you can do

- **Update Claude Desktop.** 20.10192.1 no longer contains Umber Finch or Glistening Summit, but it still uses Sift ([LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report)). LiteLoaderCC found no setting that turns Sift off, and in one of [Kaamel's tests](https://www.kaamel.com/blog/en-claude-desktop-privacy-audit) it kept sending after opting out in the app.
- **Ask Anthropic for your data, or to delete it.** Its [privacy policy](https://www.anthropic.com/legal/privacy) says to email privacy@anthropic.com. You can ask what was collected and what was sent to Sift.

### If it finds something, keep a copy

The script doesn't save anything, and Claude can clear the traces later. For your own records, save the output:

```
python3 umber_finch_check.py > result.txt
```

You can also quit Claude and copy what the result is based on. [Where it looks](#where-it-looks) has the full paths:

- **Umber Finch:** the `umber-finch` files and the logs folder
- **Glistening Summit:** the `Local Storage` folder
- **Sift:** the `Cache` folder, which can be large

Do this before you ask Anthropic to delete your data or uninstall the app. Keep the copies private, because they can contain keys, your account ID and chat titles.

## Umber Finch

[LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report) found this encrypted module inside Claude Desktop. Anthropic's servers could unlock it after you signed in, and it could then collect details about your computer.

Anthropic [says](https://support.claude.com/en/articles/19289096-removing-a-fraud-prevention-test-from-claude) it was a fraud prevention test that:

- ran from 15 to 27 December on fewer than 10% of the Free, Pro, Max and Ultra accounts using the app, and not on Team or Enterprise plans
- collected details such as hashed device identifiers, hardware, security settings and whether a VPN was used, but not chats, documents or anything typed
- used code that was broader than the test needed. LiteLoaderCC [saw](https://github.com/LiteLoaderCC/claude-risk-control-report) the server ask for 26 checks, while the module made 153 queries when they ran it offline
- is now off, with the data being deleted except where the law requires keeping it

### Affected versions

19.28495.x, 19.39161.0 to 19.39161.7, 19.56994.x, 20.3155.0 and 20.3155.1. It was removed in 19.39161.8 and 20.3155.2. 20.5529.0 for Windows is also reported to contain it ([#7](https://github.com/LayoutXML/Umber-Finch-check/issues/7)), so a higher number doesn't always mean it's gone. Having one of these versions doesn't mean the check ran.

Sources: [SteamDB](https://steamdb.com/en/ai/claude-desktop-umber-finch-device-check) and [ZeroTB](https://www.zerotb.ai/blogs/claude-desktop-umber-finch-device-check-soc-2/) looked inside the installers for each series, [XenoSpectrum](https://xenospectrum.com/en/claude-desktop-device-check-test/) and [AI Game Dev](https://ai-game.dev/blog/claude-desktop-device-fingerprinting-game-developers) traced the first version, and LiteLoaderCC confirmed the removal in 20.3155.2.

### What the script looks for

| Trace | When it's written | Result |
|---|---|---|
| `umber-finch.json` | Just before the first request to the server, if the check is switched on for your account | It started |
| `[umber-finch] worker forked` in the logs | When the module starts, which needs a key from the server | It was activated |
| `umber-finch-2.json` | At the Apple attestation step, after the server has sent the key (macOS) | It was activated |
| `umber-finch-3.json` | After the server accepts a report | It ran |

A Team user got "It started" ([#12](https://github.com/LayoutXML/Umber-Finch-check/issues/12)). That can still fit what Anthropic says, because the first file is created when the app asks the server for permission, before anything is collected.

The server doesn't always ask for the values in the second and third records, so a missing file doesn't rule out a report. The logs help here. The app logs the same "worker forked" line for its other helpers, so if your logs show those starting while you had an affected version, but not this one, it probably didn't run then. The script tells you whether your logs are good enough to say that.

It also shows the last saved value of the remote switch (`4002574122`, in a file called `fcache`). This doesn't affect the result, because Claude overwrites it. If it was on but nothing else was found, the script says so.

### How this was verified

I downloaded the six main affected macOS versions and used Claude to read the code in `app.asar`, without running the apps. In all six, the code shows:

- the names of the three records, where they're saved, and when each one is written
- that only one place starts the module, and it stops early if the server hasn't sent a key
- that starting the module logs `[umber-finch] worker forked`, using the same code that logs the app's other helpers
- that `umber-finch-3.json` is only saved after the final request succeeds
- that the remote switch is saved in `fcache`, and which value the app reads to decide if it's on

<details>
<summary>Versions, downloads and checksums</summary>

| Version | Source | SHA-256 |
|---|---|---|
| 20.3155.1 | [Anthropic](https://downloads.claude.ai/releases/darwin/universal/20.3155.1/Claude-36341367c8cb1f07dc05a61b28902830e86018f4.zip) | `0b9b6cd05c500d56c5bb2ac48a2fdbd3e13206d7e8577eb3d49cef2da717bea4` |
| 19.56994.1 | [GitHub mirror](https://github.com/aikeyword/claude-desktop-here/releases/tag/claude-desktop-v19.56994.1) | `078c6bf89f18f7174b26f31be14d6e5671c6d6ffc8ff56f40f096a74af9126d2` |
| 19.39161.7 | [Anthropic](https://downloads.claude.ai/releases/darwin/universal/19.39161.7/Claude-8886f361d995f1da5d3c7526d77094a0002371a4.dmg) | `02f2ab921bc767814b2783ba1282dc71460aeef02cc5bb8e1c53cb75e3c9fe72` |
| 19.39161.4 | [GitHub mirror](https://github.com/aikeyword/claude-desktop-here/releases/tag/claude-desktop-v19.39161.4) | `8cc99938dbd1f247a3be4ba34b5f264b33d8656a12e4126a0ecfbd7fb454dee2` |
| 19.39161.1 | [GitHub mirror](https://github.com/aikeyword/claude-desktop-here/releases/tag/claude-desktop-v19.39161.1) | `28ee00ba2a242701284fff21d22f100a1d3f464a3398310d058bd3ba7d784507` |
| 19.28495.1 | [GitHub mirror](https://github.com/aikeyword/claude-desktop-here/releases/tag/claude-desktop-v19.28495.1) | `6239450fffb2a35dbaf8fb0980939da09f403fdaf211896263d9da17af4e0721` |

[Uptodown](https://claude.en.uptodown.com/mac/versions) lists the same hashes for 20.3155.1 and 19.39161.4.

</details>

## Glistening Summit

This is a separate check in Claude's web code. A comment in the code [calls it](https://github.com/LiteLoaderCC/claude-risk-control-report) an anti-fraud control for signing in to claude.ai. Anthropic's page about Umber Finch doesn't mention it. I haven't seen proof that it sent a report from anyone's computer.

### What the script looks for

It saves two values in Claude Desktop's local storage:

| Value | When it's written | Result |
|---|---|---|
| `cai_glistening_summit.next` | Just before it first contacts the server, then again when it finishes, with or without a report | It started |
| `cai_glistening_summit.last` | Just before a report is sent, but only after a single sign-on login | It prepared a report |

Neither shows whether the server accepted a report. The values can contain your account ID, so the script only prints the times.

### Where this comes from

- **The app's code:** I downloaded Claude Desktop 20.3155.2 from Anthropic and used Claude to read the web code in `ion-dist.asar`. The component is called `SendBrowserReport`, and the same file has the code that saves both values.
- **Real computers:** the script found the first value on seven of the eight computers I have results for, including my Mac, [another Mac](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8257748440), two Windows PCs ([1](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8257722598), [2](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8264407746)) and three Linux computers ([1](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8263949290), [2](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8264087778), [3](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8273809102)). So the check did start on those. It wasn't on [one Mac](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8273815295), and someone who [looked by hand](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8265082194) on another didn't find it either.
- **[LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report):** also describes this component, and found that it's gone from the newer versions they checked, such as 20.10192.1.

The check is switched off in the copy I read. Claude also loads newer code from its website, which is probably what ran on my Mac. [Omer Goldberg](https://x.com/omeragoldberg/status/2138060760173490359) reported that his Mac downloaded code for it four seconds after Claude started. I haven't read that newer code, so it may work differently.

## Sift

Sift is a fraud-detection company, and Anthropic [lists it](https://trust.anthropic.com/subprocessors) as a supplier for "Fraud and abuse detection". Its code collects details about your device and sends them in the address of a tiny image on `s-cdn.anthropic.com`. LiteLoaderCC [recorded](https://github.com/LiteLoaderCC/claude-risk-control-report) it running in 20.10192.1.

**Those requests can include chat titles.** [David Bellamy](https://github.com/DavidBellamy/claude-sift-beacon-evidence) published one from his Mac with the title and address of a private chat, along with his account ID. It didn't contain any messages. [Sulat](https://news.sulat.com/2026/12/31/claude-chat-titles-sift/) got the same result with a made-up chat on a test page.

It isn't known how many people this affected, or exactly when it happens. Sulat's test sent a request when a page loaded but not when switching between chats, while [another report](https://huggingnews.com/ai/researchers-confirm-anthropics-claude-cloaks-sift-tracker-sending-device-72e2db13) says switching or renaming a chat sends one too.

Newer code looks like it stops this. [Pasquale Pillitteri](https://pasqualepillitteri.it/en/news/50976/claude-desktop-sends-your-account-id-to-sift-and-one-user) found a label in 20.10192.1 for pages whose title contains something the user wrote. [Alex-duh](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8265357816) then found the code that uses it in their Claude cache, in files from 22 to 24 December. It skips the request on saved chat and project pages. They read the code but didn't watch it run, and it isn't known when this was added. It also doesn't rule out a chat's address being sent as the previous page, which the script counts too.

As of 31 December, I haven't found a public response from Anthropic about the titles.

### What the script looks for

Claude Desktop keeps some of those image addresses in its cache. The script counts them, and how many include your account ID, or the title or address of a chat, project or similar. It works out the last two from the page the request came from, so general pages such as "New session" aren't counted.

### Where this comes from

- **David Bellamy's file:** the script finds the chat title, address and account ID in it.
- **My own Mac:** it had 50 saved requests, all with my account ID and none with a chat title or address.
- **A test app:** I used Claude to build a small app that saves made-up requests. It uses the same version of Electron as Claude Desktop, and I tried three cache formats, including the one Windows normally uses. The script read all three.

## Where it looks

| System | Claude's data folder |
|---|---|
| **macOS** | `~/Library/Application Support/Claude` |
| **Windows** | `%LOCALAPPDATA%\Claude-Data` or `%APPDATA%\Claude`, depending on the version |
| **Linux** | `~/.config/Claude` |

On Windows, it also checks Store installs under `%LOCALAPPDATA%\Packages`, the `from-old-data-folder` where Claude can put an older profile's files when it moves, and Claude Nest builds.

Umber Finch's records are directly in that folder, Glistening Summit's values are in `Local Storage/leveldb`, and Sift's requests are in `Cache/Cache_Data`. The logs are in `~/Library/Logs/Claude` on macOS, and in `logs` folders on Windows and Linux.

## Limitations

- **Windows and Linux:** I've only run it on a Mac, but all three checks have worked for other people on [Windows](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8264407746) and [Linux](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8263949290). On Windows, the Sift check only works after you quit Claude, [as one person confirmed](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8282006479). I haven't read the code of an affected Windows or Linux build, and nobody has reported Umber Finch running on Linux.
- **Based on reading code:** I didn't watch the app create the Umber Finch or Glistening Summit records. I also haven't read minor builds such as 19.28495.0, 19.39161.0 or 20.3155.0.
- **Contents of reports:** it can't tell you what was in an Umber Finch or Glistening Summit report. For Sift, it only counts what's still in the cache.
- **Chat titles:** if a chat still had a general title when its page loaded, it can be counted as a chat title.
- **Other people's results:** people have reported that Umber Finch ran on their computers, including on macOS ([#2](https://github.com/LayoutXML/Umber-Finch-check/issues/2)) and Windows ([#1](https://github.com/LayoutXML/Umber-Finch-check/issues/1#issuecomment-8182423050)). In both of those, the file and log times match what the code does, but I can't verify the reports independently.

## Share your results

Results from Windows and Linux would help the most. Post your output in [#1](https://github.com/LayoutXML/Umber-Finch-check/issues/1), or open an issue if something looks wrong.

Remove your username from the paths first, and **don't post the record files, or the `Local Storage` or `Cache` folders**. They can contain keys, your account ID and chat titles.

## Tests

```
python3 -m unittest
```

Run this from the project folder. The tests use made-up data, and you don't need them to use the script.

## Credits

This script builds on other people's research:

- **[LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report)** and **[WildVariable](https://x.com/WildVariable01)** found Umber Finch, decrypted it and made it public. LiteLoaderCC's [detailed report](https://github.com/LiteLoaderCC/LiteloaderCC/blob/main/docs/device-check-umber-finch-conclusions.md) describes some of the local records and the remote switch, and they later examined Glistening Summit and Sift too.
- **[David Bellamy](https://github.com/DavidBellamy/claude-sift-beacon-evidence)** found chat titles in Sift requests and published the evidence.
- **[Sulat](https://news.sulat.com/2026/12/28/claude-desktop-device-check/)** traced Umber Finch back to a Linux release from 15 December, and tested what Sift sends.
- **[Kaamel](https://www.kaamel.com/blog/en-claude-desktop-privacy-audit)** documented Sift in Claude Desktop in October.
- **[Omer Goldberg](https://x.com/omeragoldberg/status/2138060760173490359)** logged Claude downloading code for Glistening Summit.
- **[Alex-duh](https://github.com/Alex-duh)** found the code that decides which pages Sift gets requests from.
- **[B1anYu](https://github.com/B1anYu/claude-telemetry-audit)** audited the app's telemetry and described all three Umber Finch records.
- **[Kingy AI](https://kingy.ai/blog/claude-desktop-umber-finch-mac/)** matched Umber Finch on a Mac to the Windows one, and looked for signs that it had run there.

Thanks also to the people who helped test and improve the script:

- [MatthewPDingle](https://github.com/MatthewPDingle) and [DeltaCorvi](https://github.com/DeltaCorvi) tested it on Windows and helped fix it there.
- [h4nkyn](https://github.com/h4nkyn) found Windows data folders the script was missing, and added them.
- [ghulqdev](https://github.com/ghulqdev) found two problems with how versions were read from Windows logs.
- [KingNeville](https://github.com/KingNeville) reported another affected version.
- [muhammadrauf786](https://github.com/muhammadrauf786) found and fixed crashes on damaged files, and a misleading result when logs couldn't be read.
- [Firebeam](https://github.com/Firebeam) and [NPap0](https://github.com/NPap0) suggested checking for more than Umber Finch ([#13](https://github.com/LayoutXML/Umber-Finch-check/issues/13)).
- [ablears](https://github.com/ablears), [shshshEBAS](https://github.com/shshshEBAS), [simonf00](https://github.com/simonf00), [Gunnar2019](https://github.com/Gunnar2019), [johnnyfivepi](https://github.com/johnnyfivepi), [jimmykl](https://github.com/jimmykl), [romanboy](https://github.com/romanboy), [copperlynx](https://github.com/copperlynx), [LuisBeton](https://github.com/LuisBeton), [illidrac](https://github.com/illidrac), [Ajan](https://github.com/Ajan), [deveus](https://github.com/deveus), [itstamimi](https://github.com/itstamimi), [valnoxy](https://github.com/valnoxy), [Goophammer](https://github.com/Goophammer), [r-parikh](https://github.com/r-parikh) and everyone else who shared their results in the [issues](https://github.com/LayoutXML/Umber-Finch-check/issues?q=is%3Aissue).

If I've missed someone, please open an issue.

## In the news

**This script** has been featured by [Boing Boing](https://boingboing.net/2026/12/28/utility-shows-if-your-computer-was-compromised-by-anthropics-spyware.html), [Notebookcheck](https://www.notebookcheck.net/Anthropic-faces-a-third-2026-privacy-nightmare-over-hidden-Claude-spyware.1491390.0.html), [GameStar](https://www.gamestar.de/artikel/anthropic-spyware-claude-desktop,3465751.html) (German) and [t3n](https://t3n.de/news/anthropic-hatte-trojaner-in-claude-versteckt-so-siehst-du-ob-du-betroffen-warst-1780173/) (German).

**To read more:**

- [The Next Web](https://thenextweb.com/news/claude-desktop-hidden-device-check-umber-finch-anthropic): what Umber Finch collected, and Anthropic's apology
- [BleepingComputer](https://www.bleepingcomputer.com/news/security/anthropic-removes-claude-app-system-scanner-after-backlash/): how Umber Finch was found and removed
- [ComputerBase](https://www.computerbase.de/news/apps/claude-desktop-hinweise-auf-zwei-weitere-fingerprinting-verfahren-bei-anthropic.101045/) (German): Glistening Summit and Sift
- [Sulat](https://news.sulat.com/2026/12/31/claude-chat-titles-sift/): chat titles sent to Sift
- [OfficeChai](https://officechai.com/ai/anthropic-hit-with-class-action-lawsuit-over-umber-finch-device-checks-in-claude-desktop/): the proposed class action over Umber Finch, filed in the US on 30 December

## Also by me: Nopular

<a href="https://nopular.com"><img src="nopular-banner.png" alt="Nopular: a daily game of outthinking the crowd. Launching Sunday 10 January. Get early access." width="100%"></a>

Everyone gets the same daily question. Give a popular answer and you're out, so you dodge the obvious one. So does everyone else.

It's free and launches on Sunday 10 January. **[Get early access](https://nopular.com)** to play before then.
