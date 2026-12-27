# A business model around the engine: options and a recommendation

2026-12-28. Written for discussion; nothing here is decided. It answers the three models we described, adds four more,
and says what the choice means for the content plan (`docs/specs/content-roadmap/`).

**How far to trust the research.** It is web research done in one sitting. Most figures come from press, analysts and
vendors' own pages, not from audited accounts, and several sources disagree. Each figure below is marked with its source
at the end. Treat them as showing direction, not size.

## The recommendation in short

One business, with two kinds of customer served in a fixed order, and a third source of income that grows out of the first:

1. **Now: build AI-native systems for mid-size companies, on the engine, at a fixed price for each stage.** This is model 1,
   made narrower and turned into a repeatable offer. It is where companies are spending, and the engine is a real advantage
   in it.
2. **Alongside, at low cost: make the engine easy for other builders to adopt, free.** This is model 2, treated as a way to
   be known and trusted, not as income. Income from it comes later and is small: priority support, and a course run a few
   times a year (the workable part of model 3).
3. **As projects repeat in one field: turn the second or third into a product we own.** RuleWright and TexWright are the
   first two candidates. This is the part that can grow without adding people.

A paid community (model 3 as described) should wait until there is an audience to invite into it.

## What the engine gives us that others lack

From `positioning.md`, the points that matter commercially:

- **It runs in the customer's own cloud or data centre, on any model, including open ones on their own GPU.** Few
  delivery firms can offer this with working code on the first day.
- **The field's knowledge is a file, not code.** A new customer in a new field is an ontology pack and an extractor, so the
  second project in a field costs far less than the first.
- **The whole path exists**: ingestion, cited answers, agents, MCP with sign-in, views, evals, spend limits, deployment.
- **Nothing ties the customer to us**: open source, open standards (ARD, MCP, ATIF), a well-known base (LangChain,
  LangGraph, Deep Agents).
- **It gets better with use, and that needs people**: corrections, new terms, failed runs turned into tests. This is a
  natural monthly service after a build.

What we lack: outside users of the engine, a public audience, named customer stories, and people. All four shape the
choice below.

## The three models we described

### Model 1: building systems for companies (services)

**The case for it**

- This is where the money is going. In 2026 the model labs and cloud companies set up their own delivery arms with
  billions behind them, and specialist firms of this kind are valued above a billion dollars [1]. The term for it is
  forward-deployed engineering: engineers who work inside the customer's business until a system runs.
- Companies that work with an outside partner are reported to succeed about twice as often as those that build alone
  (67% against 33%), and mid-size firms are reported to go from pilot to production in about 90 days against nine months
  for large ones [2].
- For each dollar spent on software, about six are spent on services, by one widely quoted estimate [3].
- Demand for private deployment is real: in one survey 42% of companies had open models in production, and in another 91%
  preferred their own or private infrastructure for sensitive data [4].

**The case against it, and what to do**

| Problem | Answer |
|---|---|
| "All sized enterprises" is too wide to sell to | Choose mid-size companies (roughly 200 to 5,000 people) whose work runs on documents and rules and whose data must stay private. The largest accounts are where the labs' new delivery arms and the big consultancies compete (my inference from [1], not a measured fact) |
| Income is tied to hours worked | Sell stages at fixed prices, not hours, and add a monthly fee for running and improving the system |
| Long sales cycles | Start with a small paid first stage on the customer's own documents. Palantir's five-day "bootcamps" are the known example of this working [5] |
| A buyer worries about depending on a small firm | Open source, open standards, their own cloud, and skills that let their own engineers and coding agents maintain it |
| Each project is different | Keep what repeats: the ontology method, the eval method, the deployment recipes. Agree in each contract that we keep what is reusable and they own their data and their configuration |

**The offer, in three stages**

| Stage | Length | What the customer gets | Price |
|---|---|---|---|
| **Proof** | 2 to 4 weeks | Their documents ingested, a draft ontology reviewed with their experts, cited answers, one agent, and a score against their experts' own answers | fixed, small |
| **Build** | 8 to 12 weeks | The working system in their cloud: workflows, tools, screens or MCP apps, sign-in, limits, evals | fixed, by scope |
| **Run and improve** | monthly | Monitoring, corrections folded in, new terms, failed runs turned into tests, model changes | monthly fee |

Paying by result is talked about a great deal, but only about 18% of software firms building AI products use it, and
buyers find the bills hard to predict [6]. A fixed price for each stage is the safer start.

### Model 2: support and training for those who build on the engine

Our doubt about it is right, and the evidence agrees. Framework companies earn from hosted tools, not from the framework,
and modestly even at great reach: LangChain's revenue was reported at $16M for 2025 [7]. Tailwind is the clearest case of a
project whose income fell once AI tools read its documentation for people [8]. The engine also has no outside users yet,
so there is nobody to sell support to.

But it should not be dropped. It should be free, and judged by what it brings:

- **Trust.** A company's technical people will inspect the engine before signing a build. Good docs, examples and skills are
  part of the sale in model 1.
- **Reach.** Agencies and product teams that build on the engine carry it into fields we will never enter.
- **A bench.** People trained on the engine are who we hire or subcontract when projects outnumber us.

Income that can follow, in order of likelihood: a yearly priority-support agreement for teams with a product in
production; a list of trained partners; much later, paid additions for large companies (the open-core model, used by 43%
of commercial open-source firms [8]).

### Model 3: a paid community

The demand for this knowledge is real, with or without the engine. Paid AI engineering communities charge $89 to $200 a
month with a few hundred members, and courses taught to a group over four to six weeks sell at about $2,000 a seat [9].

Three things argue against starting with it:

- **It needs an audience first**, and our first article is not yet published.
- **It is a second full-time job.** Members who pay monthly expect something new every week, and leave when it stops.
- **It competes for the same hours** as delivery and the engine.

The part worth keeping is the **course**, not the monthly membership: a fixed length, a higher price, run two or three
times a year, built from material the articles and demos already produce. It also feeds the other two: companies send
engineers (leads for model 1) and agencies send theirs (partners for model 2). A free discussion space can sit beside it.

## Four more models

| Model | Who pays | Verdict |
|---|---|---|
| **4. Products we own, one per field** (RuleWright, TexWright made general) | Companies in that field, by subscription or by result | The largest upside, and the engine was designed for it. It needs focus on one field and a way to sell. Let model 1 pay for it and find it |
| **5. Agents sold by the call inside Claude and ChatGPT** | End users, through prepaid credits | The engine already supports it. The directories hold a few thousand apps, but neither has a way for developers to charge yet [10]. A cheap experiment for 2027, not a base |
| **6. A hosted engine** (what LangChain, LlamaIndex, Zep and Cognee sell [7][11]) | Developers, by usage | Not now. It needs funding and an operations team, and it works against our strongest point, which is running in the customer's own cloud |
| **7. Paid additions for large companies** (open core) | Large users of the engine | Only once there are users |

## Who we sell to

| | Customer A: the company that wants a system | Customer B: the builder |
|---|---|---|
| Who | Mid-size company; work that runs on documents and rules; private data | AI engineering firms, product teams, founders |
| Who decides | Head of operations, technology or the business unit | Lead engineer or founder |
| What they buy | A working system, then its upkeep | Nothing at first; later support and a course |
| What convinces them | A result on their own documents, in weeks, at a known price | Reading the code, running an example the same day |
| What worries them | Wasted money, data leaving, depending on us | Being tied in, the project being abandoned |

"AI-native" is now used by many: Y Combinator and Deloitte both use it for whole classes of company [3][6]. It works as
our heading, but a decision maker responds to the sentence under it. Ours is close to: **systems that know your field,
checked against your own experts, running in your own cloud.**

## What this means for the content

The plan in `topics.md` is written almost wholly for engineers: of its 50 topics, four are for founders. That fits
customer B. If customer A comes first, the plan needs a second track, not a replacement.

| | Proof track, for customer A | Craft track, for customer B |
|---|---|---|
| Question it answers | What would this do for my business, how soon, at what risk | How is it done, and what goes wrong |
| Unit | A demo framed as a business problem | A lesson with a measurement |
| Form | A 3 to 5 minute video, and a one-page write-up: the problem, what was built, how long, running cost, score against experts | Articles and longer videos, as planned |
| Tone | Plain, no terms of the trade, numbers a manager uses | As in `positioning.md` |
| Ends with | The Proof stage offer | A link to the code |

Each of the four or five demos should serve both tracks: one piece for the decision maker, and one or two for the
engineer on how it was built. A possible set, each on public data:

1. **Quality and test reports**: documents and spreadsheets in, rules enforced, a question answered with its source.
2. **Contracts and compliance**: obligations found, checked against a rule set, each finding cited.
3. **A desk over a database and documents**: an agent that computes answers and asks back when the question is unclear.
4. **The same agent inside Claude**, with a screen, sign-in and a spending limit.
5. **All of it on one GPU in a private cloud**, with an open model, and what it costs each month.

A1 would be rewritten to open with the business reader and hand the engineer on to the craft track. We would also need a
page describing the three stages, and one honest customer story as soon as a customer allows it.

## Risks in the recommendation

- **Too much for one small team.** Delivery, the engine and content all at once. The order of work has to be strict:
  a paying project first, engine changes that the project needs second, content drawn from both third.
- **Services can swallow the engine.** Every project must leave the engine or a pack better; if it only adds custom code, we
  have become an ordinary agency.
- **The evidence is thin in places.** Partner success rates, bootcamp conversion and community income all come from
  secondary sources.

## Open questions for us

1. Which two or three fields do we name first? Where we already have a product or a customer is the obvious start.
2. Which regions do we sell to, and in which is "your own cloud" the strongest argument?
3. Do the contracts with present customers let us reuse what was built?
4. What is the price of the Proof stage?

## Sources

1. Forward-deployed engineering in 2026: [Plank](https://joinplank.com/state-of-fde), [Ortelian](https://ortelian.com/notes/forward-deployed-ai-companies/), [Beyond Elevation](https://beyondelevation.com/insights/forward-deployed-engineer-as-a-service), [GoGloby](https://gogloby.com/insights/best-forward-deployed-engineering-companies/) (vendor pages; they disagree on some dates)
2. MIT's 2025 study, as reported: [Yahoo Finance](https://finance.yahoo.com/news/mit-report-95-generative-ai-105412686.html), [Fast Company](https://www.fastcompany.com/91402410/why-most-in-house-ai-pilots-fail), [Chains of Thoughts](https://chainsofthoughts.substack.com/p/five-takeaways-from-mits-state-of)
3. Selling work, not software: [Avesta Labs](https://avestalabs.ai/blog/ai-native-services-firms-sell-the-work-not-the-software), [DEV Community](https://dev.to/psi_01/the-ai-native-services-company-when-services-become-software-2i80), [Explorium](https://www.explorium.ai/blog/data-for-gtm/ai-native-services-2026/)
4. Private and open-model deployment: [Techstrong](https://techstrong.ai/features/best-of-2026-open-weight-ai-models-expected-to-capture-41-of-enterprise-token-usage/), [Cloudian](https://cloudian.com/press/enterprise-repatriating-ai-workloads/), [Cohere](https://cohere.com/reports/state-of-sovereign-ai-adoption-2026), [Futurum](https://futurumgroup.com/wp-content/uploads/2026/10/Enterprises-Embrace-Open-Weights-but-Infrastructure-Sellers-Profit-Most_AIONP202610.pdf) (the last found open models at only 5% of metered use)
5. Palantir's bootcamps: [Constellation Research](https://www.constellationr.com/blog-news/insights/palantirs-commercial-business-scales-help-ai-boot-camps), [Nasdaq](https://www.nasdaq.com/articles/palantirs-commercial-strategy-finally-paying)
6. Paying by result: [Deloitte, 2027 predictions](https://www.deloitte.com/global/en/insights/industry/technology/technology-media-and-telecom-predictions/2027/ai-agents-in-enterprise-software.html)
7. Framework companies: [Sacra on LangChain](https://sacra.com/c/langchain/), [GetLatka](https://getlatka.com/companies/langchain), [Tech Insider](https://tech-insider.org/langchain-vs-llamaindex-vs-crewai-2026/)
8. Open source as a business: [Linux Foundation, November 2026](https://www.linuxfoundation.org/press/new-linux-foundation-research-at-web-summit-72-of-commercial-open-source-companies-report-net-positive-ai-impact-brand-and-trust-not-code-ranks-as-top-comp-1793987251744), [LeadDev on Tailwind](https://leaddev.com/ai/what-tailwind-teaches-us-about-open-source-in-the-age-of-ai)
9. Communities and courses: [Skool](https://www.skool.com/ai-engineer-lab), [Maven](https://maven.com/aimakerspace/ai-eng-bootcamp), [Indie Hackers](https://www.indiehackers.com/post/creators/hitting-six-figures-within-three-months-of-launching-an-ai-bootcamp-D1vOtvrH8IpAVgx1PwTD) (prices and member counts only; no verified income)
10. App directories: [Gaintage](https://gaintage.com/blog/state-of-ai-app-stores), [MCP apps census](https://www.nicolassitter.com/research/mcp-apps-census-2026), [Truthifi](https://truthifi.com/education/state-of-mcp-2026-ai-agents-custom-connectors)
11. Knowledge-graph memory companies: [Vectorize](https://vectorize.io/articles/zep-vs-cognee), [DEV Community](https://dev.to/kapilanspec/graphiti-vs-lightrag-vs-cognee-in-2026-which-knowledge-graph-memory-fits-your-ai-agent-3n96)
12. Partner programmes: [n8n](https://blog.n8n.io/partner-ecosystem-2026), [Dify](https://dify.ai/partners), [LangChain](https://langchain.com/partners)
