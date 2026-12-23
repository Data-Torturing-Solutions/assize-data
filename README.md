# assize-data

Little-known UK public datasets, in Python and for AI assistants. [Assize Data](https://assizedata.co.uk/projects/)
collects them from the publishers on a schedule and keeps them up to date. This is the client for its free, read-only
[API](https://assizedata.co.uk/projects/api/): no key, no sign-up, no dependencies.

```bash
pip install assize-data            # or: pip install "assize-data[pandas]"
```

```python
import assize_data as ad

ad.projects()                                                   # what there is
ad.describe("uk-earthquakes")                                   # tables, columns, licence, credit
quakes = ad.query("uk-earthquakes", "events", min={"mag": 5}, order="-mag", limit=10)
for q in quakes:
    print(q["date"], q["mag"], q["place"])
print(quakes.credit)                                            # the credit to give

df = ad.table("level-crossings", "crossings").to_pandas()       # a whole table
ad.search("dorset")                                             # every project at once
```

On the command line:

```bash
assize-data projects
assize-data describe protected-wrecks
assize-data get protected-wrecks wrecks > wrecks.csv
```

## MCP server

AI assistants can read the same data through a hosted MCP server (Streamable HTTP, read only, no sign-in):

```
https://assizedata.co.uk/projects/api/mcp
```

In Claude, add it under Settings, Connectors, Add custom connector. In Claude Code:

```bash
claude mcp add --transport http assize-data https://assizedata.co.uk/projects/api/mcp
```

Its tools are `list_projects`, `describe_project`, `query_table` and `search`.

## The data

| Dataset | Project | What it is |
|---|---|---|
| [1862 Land Registry](https://assizedata.co.uk/projects/land-registry-1862/) | `land-registry-1862` | England's first land register, set up under the Land Registry Act 1862: every title, its Victorian owners, parish and county. |
| [Britons in trouble abroad](https://assizedata.co.uk/projects/consular-assistance/) | `consular-assistance` | How often the Foreign Office helped British nationals after a death, arrest, hospital stay or crime abroad, country by country, every year since 2016. |
| [Common land](https://assizedata.co.uk/projects/common-land/) | `common-land` | Every register unit of common land in England on Natural England's conclusive maps, by registration authority, with area and location. |
| [Crime since 1898](https://assizedata.co.uk/projects/historical-crime/) | `historical-crime` | Crimes recorded by the police in England and Wales every year from 1898, offence by offence, with police force areas from 1990 and rates per 100,000 people. |
| [Exam malpractice](https://assizedata.co.uk/projects/exam-malpractice/) | `exam-malpractice` | Cheating and rule-breaking in GCSE, AS and A level exams: offences, penalties and exam boards, every year since 2009, from Ofqual. |
| [Forensic pathologists](https://assizedata.co.uk/projects/forensic-pathologists/) | `forensic-pathologists` | Every Home Office registered forensic pathologist, the group practice they work in and the police forces it serves, with joiners and leavers since 2013. |
| [Government Art Collection](https://assizedata.co.uk/projects/government-art-collection/) | `government-art-collection` | Where the Government's works of art hang: every embassy, residence and ministry building, by country, artist and year acquired. |
| [Icelandic bank deposits](https://assizedata.co.uk/projects/icelandic-bank-deposits/) | `icelandic-bank-deposits` | The £929 million that 125 English councils, police and fire authorities had in four Icelandic banks at the end of 2008, authority by authority. |
| [King's Awards for Enterprise](https://assizedata.co.uk/projects/kings-award-for-enterprise/) | `kings-award-for-enterprise` | Every King's and Queen's Award for Enterprise given to a UK business since 1966, by year, place and category, with repeat winners. |
| [Level crossings](https://assizedata.co.uk/projects/level-crossings/) | `level-crossings` | All of Network Rail's level crossings in England, Wales and Scotland, with each one's type, last risk assessment and risk rating. |
| [Military land byelaws](https://assizedata.co.uk/projects/military-byelaws/) | `military-byelaws` | Every Ministry of Defence byelaw for ranges, camps and training areas listed on GOV.UK, by county and site, with its status and a link to the copy. |
| [Private bill witnesses](https://assizedata.co.uk/projects/private-bill-witnesses/) | `private-bill-witnesses` | Every witness, petitioner, counsel and agent indexed in Parliament's private bill evidence, 1771-1917: engineers, landowners, merchants and townspeople. |
| [Protected wrecks](https://assizedata.co.uk/projects/protected-wrecks/) | `protected-wrecks` | The 57 wreck sites protected under the Protection of Wrecks Act 1973 in English waters, from Historic England's National Heritage List. |
| [Radio licences (Wireless Telegraphy Register)](https://assizedata.co.uk/projects/wireless-telegraphy-register/) | `wireless-telegraphy-register` | Every live licence on Ofcom's Wireless Telegraphy Register: business radio, microwave fixed links, coastal and ship radio, by holder, council area and frequency band. |
| [Scottish sewer overflows](https://assizedata.co.uk/projects/scottish-water-overflows/) | `scottish-water-overflows` | The live status of every monitored Scottish Water sewer overflow: spilling now, recent spills, by river, council and postcode. |
| [Treasure finds](https://assizedata.co.uk/projects/treasure-finds/) | `treasure-finds` | Every reported Treasure Act find by county since 1998, with periods, how finds were made and which museums acquired them. |
| [UK earthquakes](https://assizedata.co.uk/projects/uk-earthquakes/) | `uk-earthquakes` | Every earthquake in and around the UK in the British Geological Survey's catalogue, from 1382 to yesterday. |
| [Unregistered schools](https://assizedata.co.uk/projects/unregistered-schools/) | `unregistered-schools` | Ofsted's investigations, inspections, warning notices and prosecutions of suspected illegal schools in England, by region, type of setting and year. |
| [Wedding venues](https://assizedata.co.uk/projects/wedding-venues/) | `wedding-venues` | Every venue licensed for civil weddings, and every place of worship registered for marriage, from the General Register Office. |

`describe()` lists the tables each one offers. Tables about named people are not offered here, though some have pages on
the site. Some sole traders and partnerships in the business tables trade under their owners' names.

## Credit and licences

The code is MIT licensed. **The data is not ours**: it belongs to its publishers, and most of it is under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), which lets you
reuse it for any purpose if you credit the source. Every answer has a `credit` line to use and a `page` to link to.

Please keep to about 120 requests a minute (the client waits and retries if you go over). For a whole table, `table()`
takes one download rather than many pages.

Something wrong with the data, or an entry that names you? [Tell us](https://assizedata.co.uk/projects/about/#objections).
