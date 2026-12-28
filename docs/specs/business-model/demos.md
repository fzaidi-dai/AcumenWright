# Five domains for the demos

Date: 2026-12-28. Status: the five domains are agreed (2026-12-28). We say "domain", never "field", because "field" already means a field of a schema or a database.

## What a domain must have

We are a small team, so a domain qualifies only if all of these hold:

1. **Public documents** we can download in bulk and show on screen.
2. **A seed ontology** that already exists and is free to use, so the pack starts from something.
3. **A way to check answers without an expert.** Either a public set of questions with answers, or official decisions we can
   compare against, or answers a careful reader can check against the document.
4. **A buyer in a mid-size company**, so the demo speaks to the customer we chose.
5. **A different shape from the other four**, so that together the demos show all five parts of the engine (knowledge,
   answers, agents, connection, improvement) and different kinds of document.

## The shape every demo takes

Decided 2026-12-28. Each demo is a working prototype in the style of a product, kept as a reference pack, with content made
about it from top to bottom.

1. **A capability pack**, registered in ARD and served over MCP.
2. **The agent harness is the main way to use it.** The user talks to the agent; views appear inside the chat as an MCP app.
3. **Ontology editing happens in the chat too**, as MCP app views, because it needs a lot of back and forth with the user.
   We have not built these views before.
4. **It also works from other people's assistants.** Each demo is shown at least once or twice from an outside assistant
   such as Claude.ai or ChatGPT, which connects to the pack over MCP and shows the same views in its own chat.
5. **The product's own screens stay small:** users, workspaces for working together, perhaps bulk import of documents, and
   the chat itself for when the product is used on its own and not through another agent.

## The five

### 1. Contracts and compliance (built afresh)

- Documents: the public commercial contracts (CUAD, ACORD), and public regulations.
- Seed ontology: the public legal and rights ontologies (FOLIO, ODRL).
- Checking: the public gold sets for those documents.
- Shows: knowledge from long documents, rules checked with reasons, cited answers.
- Not the old reference pack as it stands, and not modelled on the earlier compliance product. The engine has changed a
  great deal since that pack was separated, so this demo is designed afresh on the engine as it is now. Pieces of the
  separated project may be reused where they fit.

### 2. Company financial filings

- Documents: annual and quarterly reports from the US regulator's public archive (EDGAR), free in bulk.
- Seed ontology: FIBO, the finance industry's ontology, under the MIT licence, in Turtle.
- Checking: FinanceBench has 150 public questions with answers and the evidence page for each. Its listing carries a
  non-commercial licence tag, so we use it only to measure, and confirm the terms first.
- Shows: tables and numbers, questions that need a calculation, spreadsheets next to PDFs, every figure cited.
- Buyer: finance teams, lenders, analysts.

### 3. Security questionnaires and controls

- Documents: a company's security policies, and the questionnaires customers send it. The Cloud Security Alliance publishes
  its questionnaire (CAIQ) and control list (CCM), and a public registry holds questionnaires that real providers filled in.
- Seed ontology: MITRE D3FEND (OWL and Turtle), and NIST's control catalogue SP 800-53 in machine-readable form (OSCAL).
- Checking: the filled-in questionnaires in the registry are the answers. No public benchmark exists for this exact task, so
  we build a small gold set from them. We can judge the answers ourselves, because this domain is our own.
- Shows: an agent that fills in a long form from the company's own documents, cites each answer, and asks a person when the
  documents do not say. This is the clearest demo of agents with a human check.
- Buyer: almost every mid-size software or services company answers these, and it is slow manual work today.
- To confirm: the reuse terms of the alliance's files and of D3FEND.

### 4. Customs classification of goods

- Documents: the US tariff schedule, and the customs service's public database of binding rulings (CROSS).
- Seed ontology: the tariff schedule is itself a hierarchy with written rules of interpretation. We derive the pack from it;
  there is no ready OWL file, so this is the one domain where the ontology derivation is part of the demo.
- Checking: ATLAS, a public benchmark of 18,731 rulings over 2,992 codes. The best model in its paper reached 40% at the
  full ten digits, so the task is hard and unsolved.
- Shows: a decision made by rules and a classifier with the ruling cited, asking back for a missing fact (material, use),
  and improvement measured over time. It is close to what we learned in textiles.
- Buyer: mid-size importers, exporters, and brokers.
- Risk: we should promise the six-digit level with reasons, and report the ten-digit number as it is.

### 5. Public tenders

- Documents: EU tender notices, free in bulk as daily and monthly packages (TED), and US federal opportunities (SAM.gov).
- Seed ontology: the EU's eProcurement Ontology (ePO), in OWL and Turtle, under CC BY 4.0.
- Checking: no public gold set. A requirement either is in the tender or is not, so a careful reader can check it; we write
  a small gold set ourselves.
- Shows: pulling every requirement out of a tender into a table, matching it against the company's own past bids and
  capabilities, a bid or no-bid recommendation with reasons.
- Buyer: any mid-size company that sells to governments or large buyers.
- Note: this is the seed of the tender product we already plan.

## Considered and left out

- **Industrial maintenance** (reserve). Seed ontology and data exist under MIT (IOF-Maint, MaintIE), plus public aviation
  directives and a benchmark (CAMB). Left out because judging the answers needs a maintenance engineer. It is the first
  substitute if a manufacturing customer appears.
- **Drug labels and health.** The documents are public in bulk, but a wrong answer can hurt someone, judging needs a
  clinician, and the licence listings disagree.
- **Regulations on their own.** The US regulations are public in XML, but there is no gold set, and the domain overlaps the
  first demo.

## Suggested order

1. Contracts and compliance: the documents, ontologies and gold sets are already in hand.
2. Security questionnaires: we are our own experts, and the seed data is already machine-readable.
3. Financial filings.
4. Customs classification.
5. Public tenders.

## Sources

- Finance: [FinanceBench paper](https://arxiv.org/abs/2311.11944v1), [FinanceBench on Hugging Face](https://huggingface.co/api/datasets/PatronusAI/financebench), [FIBO in OWL](https://spec.edmcouncil.org/fibo/page/owl), [FIBO ontology guide](https://www.github.com/edmcouncil/fibo/blob/master/ONTOLOGY_GUIDE.md)
- Security: [CSA STAR registry](https://cloudsecurityalliance.org/star/), [NIST OSCAL catalogues](https://pages.nist.gov/OSCAL/learn/concepts/layer/control/catalog), [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), [D3FEND ontology resources](https://d3fend.mitre.org/resources/ontology), [D3FEND terms of use](https://d3fend.mitre.org/tou)
- Customs: [ATLAS benchmark](https://arxiv.org/abs/2509.18400), [CROSS rulings](https://rulings.cbp.gov/home), [CROSS on data.gov](https://catalog.data.gov/dataset/cbp-customs-rulings-online-search-system-cross)
- Tenders: [eProcurement Ontology](https://ted.europa.eu/en/simap/eprocurement-ontology), [ePO on GitHub](https://github.com/eprocurementontology/eprocurementontology), [TED bulk XML download](https://docs.ted.europa.eu/reuse/download-xml.html), [TED data reuse](https://ted.europa.eu/en/help/data-reuse), [SAM.gov contract opportunities](https://catalog.data.gov/dataset/contract-opportunities-from-sam-gov)
- Maintenance: [IOF maintenance ontology](https://spec.industrialontologies.org/portal/release/202601/maintenance.html), [IOF-Maint paper](https://arxiv.org/abs/2404.05224), [MaintIE paper](https://aclanthology.org/2024.lrec-main.954.pdf), [CAMB benchmark](https://arxiv.org/abs/2508.20420), [FAA airworthiness directives](https://www.faa.gov/aircraft/air_cert/continued_operation/ad/issue_pub)
- Health and regulations: [DailyMed label downloads](https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-drug-labels.cfm), [US regulations in XML](https://www.govinfo.gov/bulkdata/CFR/2025/)
