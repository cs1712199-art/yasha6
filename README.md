# YashaBot v3

A Telegram bookkeeping bot supporting multi-chat, multi-currency ledgers.

### Commands
- /add [currency] [precision] → Add currency to current chat.
- /delete [currency] → Delete currency from current chat.
- /give → Show balances.
- /verified → Archive history.
- /[currency] [amount_expr] [comment] → Record transaction.

### Deployment
1. Set environment variable TELEGRAM_TOKEN.
2. Run `python yasha_bot_v3.py`.
3. Use Background Worker on Render or Railway.
