# UPS monitoring

[NUT] UPS monitoring and notifications via Telegram notification or email or both.

## Use case
Connect your primary internet router to UPS (e.g., CyberPower) to protect your network internet connectivity (and internal WiFi, ZigBee) from power outage (e.g., accident or sabotage). You may have backup LTE modem installed should power outage disable the primary link.

With UPS backup your internal network keeps running. Commodity models of UPSs do not provide notification on status change so if you are not physically present on premise, you won't get notified of such event.

This package helps with that. It is supposed to be running on a PC (e.g., RPi) connected via USB to the UPS, powered by the UPS as well.
On the PC, [NUT] should be configured to monitor UPS state ([setup tutorial](https://www.howtoraspberry.com/2020/11/how-to-monitor-ups-with-raspberry-pi/)).

This package then collects events from [NUT] and continuously monitors UPSs state. For example, when UPS state changes, you get an email and Telegram notification about such event. Also, if UPS is running on battery, you get periodic heartbeat status message on Telegram so you know expected battery running time and to see that system is still operating.

```
                              ┌──────────┐
                    USB link  │    RPi   │
                  ┌───────────┤          │
                  │           └───┬────┬─┘
           ┌──────┴───────┐       │    │
┌──────┐   │              │       │
│Power ├───┤     UPS      ├───────┤    │
└──────┘   │              │       │     Eth
           └──────────────┘       │    │
                              ┌───┴────┴─┐
                              │   WiFi   │
                              │  router  │
                              └──────────┘
```

## Setup

- pip-install this package `pip install -U ph4-upsmonit`
- Configure `config.json` according to [assets/config-example.json](assets/config-example.json)
- Configure notification channels, either
  - [Telegram bot](https://www.teleme.io/articles/create_your_own_telegram_bot?hl=en)
  - or Email sender (e.g., [Gmail](https://www.lifewire.com/get-a-password-to-access-gmail-by-pop-imap-2-1171882)) or both
- Run `assets/install.sh` to install `ph4upsmon.service` systemd service
- Configure [NUT] to send events to `ph4upsmon` as install script instructs you
- Run `systemctl start ph4upsmon.service`

## Update

`tools/deploy.sh <ssh-host>` installs this checkout and `ph4-monitlib` next to it on a host that already runs the service.
It makes a backup, waits until the Telegram bot starts and prints the rollback command.

## Notification examples

```
✅ servers - on mains
Battery 100%, lasts 62 min
Load 20%, about 180 of 900 W
Input 232 V, output 232 V, battery 26.8 V
Self-test: No test initiated
Raw state OL, checked 12:50:03
```

Power failure, the message is updated while the UPS runs on battery:

```
🔋 servers - ON BATTERY, mains power is out
Battery 87%, 48 min left (low at 10% or 5 min)
Load 20%, about 180 of 900 W
Input 0 V, output 230 V, battery 24.1 V
Self-test: No test initiated
Raw state OB DISCHRG, checked 12:52:03
on battery for 2 min
```

| Icon | Meaning |
|---|---|
| ✅ | on mains |
| 🔋 | on battery |
| 🚨 | battery low or shutdown |
| ⚠️ | needs attention: replace the battery, overload, alarm, old data |
| ❌ | no data from the UPS |

If a UPS does not answer for 2 minutes, e.g., its host is down, you get one message, and another one when the data is back:

```
❌ ups - NO DATA from the UPS for 2 min
Error: timed out
Last known state: ✅ on mains
You will not get alerts about its power until the data is back.
```

Change the limit with `"no_data_alert_minutes"` in the config, `0` switches it off.

Three levels of detail:

| Command | Shows |
|---|---|
| `/status` | state and the main values, two lines per UPS |
| `/info` | all important values, as in the notifications |
| `/full_status` | everything the UPS reports, as JSON |

Telegram channel gets updated regularly until state of the UPS returns back to normal.

Telegram bot supports also several commands, e.g., `/status` and `/full_status`, to which it responds with current state. You can manually request status information and to check that system is responsive.

Note that Email notifier sends only state changes, while Telegram notifier sends also regular state updates when UPS is running on the battery.
If email user is empty, email notifier is not use. Likewise, if bot API key is empty, telegram is not used.

## Usage

Send `/help` message to the Telegram bot

```
Help:
/start - register
/stop - deregister
/help - this list
/status - brief status
/info - all important values
/full_status - all values of the UPS as JSON
/log - log of latest events
/noemail - disable email reporting
/doemail - enable email reporting
/mute_email <time> - mute email notifications, e.g. for 30s, 10m, 2h or 1d
/unmute_email - unmute email notifications
/mute_tel <time> - mute telegram notifications, UPS alerts too
/unmute_tel - unmute telegram notifications
/doedit <seconds> - edit the last status message for this long instead of sending a new one
/restart - restart the monitor
```

If the bot cannot start, e.g., the network is not up yet after a power failure, it keeps trying. Notifications from that
time are not sent later, use `/status` to see the current state.

## Troubleshooting

- `systemctl status ph4upsmon`, log: `/var/log/ph4upsmon.log`, events as JSON: `/var/log/ph4upsmon.json`
- `ssh <host> 'sudo python3 -' < tools/check_replies.py` shows unanswered commands and pauses in polling. Works only with
  logs of versions up to 0.1.1, newer ones do not log each request, because its URL contains the bot token.

## Dependencies
This project uses monitoring tool library https://github.com/ph4r05/ph4-monitlib

Similar project for monitoring network connections (SSH tunnels): https://github.com/ph4r05/ph4-connmon

## Development

Install pre-commit hooks defined by `.pre-commit-config.yaml`

```shell
pip3 install -U pre-commit
pre-commit install
```

Auto fix
```shell
pre-commit run --all-files
```

Plugin version update
```shell
pre-commit autoupdate
```


[NUT]: https://networkupstools.org
