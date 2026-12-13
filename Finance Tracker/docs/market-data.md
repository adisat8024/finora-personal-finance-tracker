# Free daily market data

WealthPulse's **Refresh Daily Prices** actions use public market-wide snapshots. The backend downloads one common dataset and matches symbols or scheme codes locally; it does not put a user's holdings into provider request URLs.

| Portfolio | Source | Data |
| --- | --- | --- |
| NSE stocks | NSE daily UDiFF bhavcopy | Most recent available trading-day closing price |
| Mutual funds | AMFI NAVAll report | Latest published NAV for each saved AMFI scheme code |
| NPS | NPSNAV public API | Latest NAV for the selected NPS scheme code |

The provider's latest daily value is saved on the holding and the backend skips another refresh for that holding on the same India calendar date. A user can refresh from the Stocks, Mutual Funds, or NPS pages. Refresh after the exchanges and funds publish their daily values; weekends and holidays use the latest available trading day. These feeds are free for personal use but are not guaranteed uptime or trading-grade services.

NPS accounts currently have a single selected scheme code. The displayed corpus is revalued using that scheme's NAV and the account's inferred units, so it is an estimate when an actual NPS account holds multiple E/C/G schemes. The app does not infer those component units from an allocation percentage.

## Source links

- [NSE UDiFF file formats](https://www.nseindia.in/static/resources/forms-formats-members)
- [AMFI NAV downloads and history](https://www.amfiindia.com/net-asset-value/nav-download)
- [NPSNAV API and usage terms](https://npsnav.in/api)
- [NPS Trust NAV disclosure requirements](https://npstrust.org.in/sites/default/files/act-and-regulations-documents/PFM2.pdf)
