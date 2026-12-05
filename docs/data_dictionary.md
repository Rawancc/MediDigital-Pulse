# Data dictionary — MediDigital Pulse

## Dataset grain

One row per `country_code` + `indicator_code` + `year`. The primary key is therefore the three-field combination. The source dataset is annual.

## Countries

| ISO-3 code | Country |
|---|---|
| EGY | Egypt |
| ITA | Italy |
| TUN | Tunisia |
| MAR | Morocco |
| LBY | Libya |

## Indicators

| Indicator code | Indicator | Unit | Underlying source |
|---|---|---|---|
| `IT.NET.USER.ZS` | Individuals using the Internet | % of population | International Telecommunication Union (ITU) |
| `IT.NET.BBND.P2` | Fixed broadband subscriptions | Subscriptions per 100 people | ITU |
| `IT.CEL.SETS.P2` | Mobile cellular subscriptions | Subscriptions per 100 people | ITU |
| `IT.NET.SECR.P6` | Secure Internet servers | Servers per 1 million people | Netcraft Secure Server Survey and World Bank population estimates |

## Normalized CSV fields

| Field | Meaning |
|---|---|
| `country_code` | ISO-3 country code |
| `country_name` | Country name returned by the API |
| `indicator_code` | World Bank indicator code |
| `indicator_name` | Human-readable indicator name |
| `year` | Observation year |
| `value` | Numeric value; blank means missing, not zero |
| `unit` | Measurement unit |
| `source_organization` | Underlying statistical producer/source |
| `observation_status` | Source/API observation status, when present |
| `retrieved_at_utc` | UTC time at which this extraction was run |
| `source_url` | World Bank indicator page / source attribution link |

## Important analytical caveats

- Latest available years can differ by country and indicator. Comparisons must use an explicit year or clearly display each observation's year.
- Blank observations must not be imputed as zero.
- Mobile subscriptions per 100 people can exceed 100 because one person may have multiple subscriptions; it is not the percentage of people who own a phone.
- Fixed broadband subscriptions per 100 people is also a subscription rate, not the percentage of households with access.
- Secure-server counts are normalized per million people and are not a direct measure of overall cybersecurity quality.
- Always retain the raw API JSON snapshots so transformed records can be traced back to the original response.
