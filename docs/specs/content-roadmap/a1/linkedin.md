A language model knows a great deal about the world and nothing about your business.

RAG_Wright is the open-source Python engine I build at DreamAI for AI products that need to know it. It has three parts:

Knowledge: it turns your documents into a search index and a knowledge graph, organized by an ontology, a file that defines the terms of your field and the rules its facts must follow. A fact that breaks a strict rule stays out.

Answers: it shows the source, or says the documents don't cover the question. I asked two quality reports for a batch's moisture content, which they don't mention, and got: "The evidence does not state the moisture content of batch B-2002."

Agents: they plan and carry out work with the tools you give them, ask a person when they need to, and stop at the limits you set.

No industry is built in. A contracts product and a textiles product run on the same engine today.

It's still alpha, and it's too much for chatting with a few PDFs. Use it to build something whose results people will act on and need to check.

The full article, with the code: [Medium link]
