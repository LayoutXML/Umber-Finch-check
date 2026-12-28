# umber-finch-check

Did Claude Desktop's hidden device check run on your computer?

*Made by [Rokas](https://rokas.dev), who is also making [Nopular](https://nopular.com), a free daily game launching on 10 January.*

In December 2026, [LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report) found an encrypted module called Umber Finch inside Claude Desktop. Anthropic's servers could unlock it after you signed in, and it could then collect details about your computer. An Anthropic engineer [said](https://x.com/addyosmani/status/2137276318526148657) it was a test on some accounts to catch account farms and resellers, that it didn't read chats, and that it has been turned off. Version 20.3155.2 removed it.

This script reads the records Claude Desktop saved on your computer and searches its logs for the line written when the module starts. It then tells you how far the check got: no trace, started, activated, or report accepted by the server. It also lists which affected versions appear in your logs, and when.

## Usage

These commands download the script to the current folder and run it. You need Python 3.9 or newer.

macOS and Linux:

```
curl -fsSLO https://raw.githubusercontent.com/LayoutXML/Umber-Finch-check/main/umber_finch_check.py && python3 umber_finch_check.py
```

Windows (PowerShell):

```
curl.exe -fsSLO https://raw.githubusercontent.com/LayoutXML/Umber-Finch-check/main/umber_finch_check.py; py umber_finch_check.py
```

The script only reads files and doesn't use the network.

## What it looks for

The app keeps small records in its data folder and writes a log line when it starts the module. The data folder is:

- **macOS:** `~/Library/Application Support/Claude`
- **Windows:** `%LOCALAPPDATA%\Claude-Data` or `%APPDATA%\Claude`, depending on the version
- **Linux:** `~/.config/Claude`

| Trace | When it's written | Result |
|---|---|---|
| `umber-finch.json` | Just before the first request to the server, if the check is switched on for your account | Started |
| `[umber-finch] worker forked` in the logs | When the module starts, which needs a key from the server | Activated |
| `umber-finch-2.json` | At the Apple attestation step, after the server has sent the key (macOS) | Activated |
| `umber-finch-3.json` | After the server accepts a report | Ran |

These come from the JavaScript in the official macOS build of 20.3155.1. The only code that starts the module is behind the check for the server's key. The third record is only saved once the final request succeeds.

The script also shows the last saved value of the remote switch (`4002574122`), which the app keeps in a file called `fcache`. This is only for information and doesn't affect the result, because Claude overwrites the file and it only shows the most recent value. The script finds out whether the switch was on for you in the past by checking `umber-finch.json`, which the app only writes when the switch is on for your account.

## Results

Finding nothing isn't proof that nothing happened. Logs get rotated and records can be deleted. The server also doesn't always ask for the values stored in the second and third records, so a missing file doesn't rule out a report.

The app logs the same "worker forked" line for its other helpers. If your logs cover an affected version and show other helpers starting in that period, but not this one, it probably didn't run then. The script tells you whether your logs are good enough to say that.

## How this was verified

I downloaded the macOS build of 20.3155.1 from Anthropic's server and used Claude to read the code in `app.asar`, without running the app.

- **Download:** [`Claude-36341367c8cb1f07dc05a61b28902830e86018f4.zip`](https://downloads.claude.ai/releases/darwin/universal/20.3155.1/Claude-36341367c8cb1f07dc05a61b28902830e86018f4.zip)
- **SHA-256:** `0b9b6cd05c500d56c5bb2ac48a2fdbd3e13206d7e8577eb3d49cef2da717bea4`, which matches the hash listed by [Uptodown](https://claude.en.uptodown.com/mac) and a [GitHub mirror](https://github.com/aikeyword/claude-desktop-here/releases/tag/claude-desktop-v20.3155.1)

The code shows:

- the names of the three records, where they're saved, and when each one is written
- that only one place starts the module, and it stops early if the server hasn't sent a key
- that starting the module logs `[umber-finch] worker forked`, using the same code that logs the app's other helpers
- that `umber-finch-3.json` is only saved after the final request succeeds
- that the remote switch is saved in `fcache`, and which value the app reads to decide if it's on

On my Mac, the logs did show other helpers starting while I had an affected version, so that kind of line does get logged in practice.

## Limitations

- I've only run it on my own Mac, where it found no trace. It hasn't been confirmed on a computer where the check definitely ran.
- I didn't run the old app or watch it create these records. What they mean comes from reading the code.
- It hasn't been run on Windows or Linux. The folders it checks there come from reading the app's code. On Windows it may say the installed app was not found, which doesn't affect the result.
- I only checked the code of 20.3155.1. The 19.39161.x versions may behave differently.
- It can't tell you what was in a report.

If it finds something on your computer, please open an issue with the output. Remove your username from the paths first, and **don't post the record files themselves**, because they can contain keys and a hash of your account ID.

## Tests

```
python3 -m unittest
```

The tests use made-up files.

## Credits

This script builds on other people's research:

- **[LiteLoaderCC](https://github.com/LiteLoaderCC/claude-risk-control-report)** and **[WildVariable](https://x.com/WildVariable01)** found the check, decrypted the module and made it public. Their [detailed report](https://github.com/LiteLoaderCC/LiteloaderCC/blob/main/docs/device-check-umber-finch-conclusions.md) also describes some of the local records and the remote switch.
- **[B1anYu](https://github.com/B1anYu/claude-telemetry-audit)** audited the app's telemetry and described all three local records.
- **[Kingy AI](https://kingy.ai/blog/claude-desktop-umber-finch-mac/)** matched the module on a Mac to the Windows one, and looked for signs that it had run there.
- **[Sulat](https://news.sulat.com/2026/12/28/claude-desktop-device-check/)** traced the module back to a Linux release from 15 December.

If I've missed someone, please open an issue.

## News coverage

- [BleepingComputer](https://www.bleepingcomputer.com/news/security/anthropic-removes-claude-app-system-scanner-after-backlash/): Anthropic removes Claude app system scanner after privacy backlash
- [Tom's Hardware](https://www.tomshardware.com/tech-industry/artificial-intelligence/anthropic-disables-hidden-claude-desktop-device-inspection-test-following-spyware-accusations-umber-finch-component-could-tally-keypresses-check-open-ports-and-scan-hardware-to-detect-misuse): Anthropic disables hidden Claude Desktop device-inspection test
- [The Next Web](https://thenextweb.com/news/claude-desktop-hidden-device-check-umber-finch-anthropic): Anthropic removes a hidden Claude check that scanned some computers
- [Decrypt](https://decrypt.co/385700/claude-desktop-spyware-keystrokes-scan-pc-anthropic): Users find 'spyware' in Claude Desktop. Anthropic calls it a test
- [XDA](https://www.xda-developers.com/people-are-accusing-claude-of-spying-on-their-computers-as-anthropic-removes-test-code-to-catch-resellers/): People are accusing Claude of spying on their computers
- [Hacker News discussion](https://news.ycombinator.com/item?id=51080837)

This project isn't affiliated with Anthropic.

## Also by me: Nopular

<a href="https://nopular.com"><img src="nopular-banner.png" alt="Nopular: a daily game of outthinking the crowd. Launching Sunday 10 January. Get early access." width="100%"></a>

Everyone gets the same daily question. Give a popular answer and you're out, so you dodge the obvious one. So does everyone else.

It's free and launches on Sunday 10 January. **[Get early access](https://nopular.com)** to play before then.
