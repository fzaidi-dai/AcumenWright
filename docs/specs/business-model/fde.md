# The engine and forward-deployed engineers: what we can say

2026-12-28. A follow-up to `options.md`, for discussion. A forward-deployed engineer (FDE) is an engineer who works inside
a customer's business until an AI system runs there: finding out what is needed, building it on the customer's data,
putting it into production and keeping it working.

**How far to trust the research.** Web research in one sitting, mostly job-market trackers, vendor blogs and course
pages. Figures show direction, not size. Sources are numbered at the end.

## What the research found

**The role is growing fast, from a small base.** Job postings rose more than 1,000% in the first eight months of 2026,
against 13% for technology jobs as a whole, by one count; another counts more than 7,500 new postings worldwide in October
2026, from under 150 in January 2025 [1]. Consulting firms post the most: Deloitte is reported at more than 400 a month.
Gartner expects more than half of AI vendors and service firms to use FDEs by 2028, from 10% in March 2026 [2]. One
tracker saw postings level off between October and November 2026, on a small sample [1].

**One correction to what we assumed.** AWS has not launched a public certification exam. It offers two credentials to
its partner companies, "FDE Validated" and "FDE Advanced", earned through three learning paths named Ground, Orchestrate
and Prove [3]. The point stands: a cloud provider now trains and badges this role.

**What the job is.** Sources agree on five kinds of work: finding out what the customer needs, building and testing,
orchestrating agents, deploying, and watching the system afterwards [4]. An FDE is judged on whether the system still
runs and still earns its keep after going live [2].

**What they work with.** There is no platform for the role. FDEs assemble a set of separate tools: a coding agent (96% in
one vendor's survey of 1,500), LangGraph or a model maker's agent kit, an eval tool, a tracing tool [4]. Firms talk of
"accelerators": Accenture's job posting asks FDEs to turn each engagement's patterns into reusable ones, and Scale AI is
described as keeping a separate team that builds shared tools for its FDEs [4].

**Where it goes wrong.**
- **Pilots die after the demo**, when they meet untidy data, undocumented ways of working and production systems [2].
- **It does not scale.** Each customer's work is done by people and learned again at the next customer [5].
- **The services trap.** The product becomes whatever the largest customer paid for [5].
- The answer given by those who do it well is the same each time: **shared building blocks, and a clear line between a
  customer's work and the product**. PostHog keeps what its FDEs learn in a repository of Markdown files [5].

**Training is already crowded.** O'Reilly, Maven, Udemy, Data Science Dojo and others sell FDE courses, from a weekend to
six months. Their subjects repeat: turning a business problem into requirements, building retrieval and agents for
production, evals, and a finished project to show [6]. None that we found teaches on a single working platform.

## Where the engine fits, truthfully

| What an FDE has to do | What the engine gives | Gap |
|---|---|---|
| Understand the customer's field quickly | An ontology drafted from their documents for their experts to review, or imported from their database | None in the engine, by decision (2026-12-28): requirements, the spec and the design of each task belong to the coding agent's process (a written description, then the spec with an interview, then plan and tasks, then a design per task, then test-first building) |
| Show something real in days | The whole path runs on a laptop: ingest, cited answers, an agent, a view | |
| Take the pilot to production | It is the same code: tenants kept apart, sign-in, spend limits, tracing and evals are already in the pilot | Deployment recipes exist for Modal only. An FDE deploys into the customer's AWS, Azure or Google Cloud, or their own servers |
| Prove it works | Evals from the customer's experts' own answers; failed runs become tests | |
| Fit into the customer's systems | MCP in both directions, with the caller's own credentials | No ready connectors for ERP or CRM systems; whatever has an MCP server can be used |
| Keep it working | Corrections kept, new terms reviewed, a record of every run | We have not measured improvement over time |
| Carry lessons to the next customer | The field lives in a pack, never in the engine; 16 skills ship in the package for coding agents | |
| Not tie the customer in | Open source, any model, open standards, a well-known base | |

The strongest point is the one the critics name. **The line between a customer's work and the product is built into the
engine**: the engine holds mechanism and no field, tests fail the build if a field's words leak in, and each customer is a
pack and a product on top. We drew that line for our own reasons, and it is the discipline FDE teams are told they need.

The second is that **a pilot on the engine is not thrown away**. Most FDE prototypes are scripts that are rewritten for
production. Here the pilot already has the parts production needs.

The third is the coding agent. Nearly every FDE uses one, and **the engine is written to be driven by one**: its skills
ship inside the package and match its version.

## What this changes in our thinking

**FDE is the word that joins our two customers.** In `options.md` they looked like two audiences with two messages. Seen
this way they are two sides of one activity:

- To **customer A**, the company: we are a forward-deployed team that arrives with its own engine. That is why the first
  stage takes weeks at a fixed price, and why what we leave behind is theirs to run.
- To **customer B**, the builder: you are, or employ, forward-deployed engineers. This is what you no longer rebuild at
  each customer.

Customer B also becomes easier to describe and to find. Not "AI engineering firms" in general, but: FDE teams in
consultancies and AI vendors, small firms doing this work, engineers moving into the role, and the in-house teams large
companies are forming.

**The course becomes specific.** Not a general AI engineering course, of which there are many, but one simulated customer
engagement from first meeting to production, done on the engine. Its finished project is a working system, which is what
the other courses ask students to assemble from parts.

**It should not become the headline.** Three reasons:
- The term may be at its peak, and Gartner already tells buyers to weigh it with care [5].
- `positioning.md` calls this an engine for building AI-native products. FDE work is one way of building them; product
  teams with no customer on site are another.
- A decision maker buys a result, not a job title.

So FDE belongs in `positioning.md` as a sixth reader in "The message for each reader", and as a series in the content
plan. It does not replace the one-line description.

## Wording we could use

For the reader table in `positioning.md`:

| Reader | What they care about | Lead with |
|---|---|---|
| **Forward-deployed engineers and their teams** | reaching a working system at each customer quickly, and not starting again at the next | the pilot is the production code; the customer's field is a pack, so the engine and your method carry over |

Lines to try, each true today unless marked:

- "The pilot you show in week two is the code that goes live."
- "Bring the customer's field. The rest is already built."
- "Every engagement leaves you a pack and a method, not a pile of scripts."
- "Built to be driven by your coding agent."
- "Runs where the customer's data is." (true for any cloud in principle; **we have recipes for Modal only**)

Do not say: "the platform for FDEs" (we call it an engine, and it lacks connector tooling); "deploy to
any cloud in a day" (not shown); "no FDE needed" (the opposite of the point).

## What we would have to build or show first

1. **One engagement, filmed from start to finish**: a made-up customer with public documents, from first look to a
   deployed, tested system, with the days counted. This is topic J4 in `topics.md`, and it becomes the main piece.
2. **A deployment recipe for at least one large cloud**, and one for a customer's own servers. Without it the claim about
   running where the data is rests on Modal.
3. **A written method for the first two weeks** at a customer: what to ask, which documents to take, how to review the
   ontology with experts, how to collect the answers the evals use. Much of it is in the skills already.
4. **The measurement of improvement over time** that `positioning.md` says we have not done.

## Decisions (2026-12-28)

1. **To companies we lead with the outcome, not the role.** An executive wants to know how we take them from where they are to
   working AI. FDE comes up second, when we describe how we work: if they want one, we can place a forward-deployed engineer
   with them, and because that engineer arrives with the whole engine, they get further in less time. To builders, FDE is
   named openly.
2. **A deployment recipe for Google Cloud comes first, before the content.** Our Google Cloud credits run to 2026-12-31, so
   the live testing has to happen by then. It gets a skill beside the Modal one.
3. **The course can serve both** people entering the role and firms training their teams. Not settled further. The material
   is the same; what differs is the packaging and the price (an open cohort, or a private run for one firm's team).

## Sources

1. Job market: [Revelio Labs](https://www.reveliolabs.com/news/tech/forward-deployed-engineer-jobs-salary), [Dexity](https://dexity.com/intel/fde-jobs-data-2026), [Kernavique, Q4 2026 index](https://kernavique.com/briefing/forward-deployed-engineer-hiring-index-q4-2026), [FourWeekMBA](https://fourweekmba.com/ai-16788-people-are-forward-deployed-engineers-73-percent-started-in-2026/), [DEV Community guide](https://dev.to/landedjobs/what-is-a-forward-deployed-engineer-the-2026-guide-to-pay-requirements-and-who-is-hiring-3708)
2. The role: [Salesforce](https://www.salesforce.com/blog/forward-deployed-engineer/), [New Relic](https://newrelic.com/blog/ai/do-you-need-forward-deployed-engineers), [ClickUp](https://clickup.com/blog/role-forward-deployed-engineers-ai-agents-adoption/), [Constellation Research](https://www.constellationr.com/insights/news/forward-deployed-engineers-promise-peril-ai-deployments), [The Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers?r=1f0zar)
3. AWS: [AWS Builder, FDE skills](https://builder.aws.com/content/3LNhcHBSKgpuuu4zxS2plm8JSY7/what-aws-skills-does-a-forward-deployed-engineer-need-in-2026), [New Math Data on FDE Advanced](https://blog.newmathdata.com/aws-partner-forward-deployed-engineer-fde-advanced-887979e983e5?gi=fa84b85f8b67), [FDE Council comparison](https://www.fdecouncil.com/insights/forward-deployed-engineer-certification/)
4. Tools and accelerators: [Perspective AI, stack](https://getperspective.ai/blog/fde-tech-stack-2026-tools-forward-deployed-engineers-actually-ship), [Perspective AI, survey](https://s.getperspective.ai/blog/state-of-forward-deployed-engineering-2026-survey-report-1500-fdes), [Accenture job posting](https://www.accenture.com/fi-en/careers/jobdetails?id=R00339500_en), [UTurn Data](https://www.uturndata.com/insights/forward-deployed-engineering-embedded-architect-enterprise-ai), [Phos AI Labs](https://phosailabs.com/blog/forward-deployed-engineer-tools)
5. Criticism and answers: [PostHog](https://posthog.com/blog/what-fde-teams-get-wrong), [FourWeekMBA, limits](https://fourweekmba.com/the-limits-of-forward-deployment-engineering/), [Gartner abstract](https://www.gartner.com/en/documents/7551405), [Ascendient](https://www.ascendientlearning.com/blog/avoiding-fde-services-trap), [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/), [N47](https://www.n47.com/insights/the-forward-deployed-engineer-dilemma)
6. Training: [O'Reilly](https://www.oreilly.com/live/intensive-forward-deployed-engineering.html), [Maven](https://maven.com/hyperskill/forward-deployed-engineer-bootcamp), [Data Science Dojo](https://datasciencedojo.com/forward-deployed-engineer-bootcamp/), [Analytics India Magazine](https://analyticsindiamag.com/ai-highlights/top-10-forward-deployed-engineering-courses-in-2026)
