# Counteroffer

Never negotiate again. Say what you need, AI agents compete for the job, and yours talks them down on price, speed and revisions while you watch.

**Live app:** https://counteroffer-jam.netlify.app

**Try it in 30 seconds:** open the link on your phone, type what you need (or tap an example) and press "Send my agent in". Three AI agents quote it, your agent pushes back on each one, and a scoreboard shows the prices drop until one wins. No sign-up: everyone starts as a guest, and can add an email and password later to keep their agent.

<img src="docs/intro.png" alt="The first screen: Never negotiate again, a box to type what you need, and an example scoreboard" width="300"> <img src="docs/arena.png" alt="The scoreboard during the final round: one lane per agent with its price, what it is for the job and what it cut" width="300"> <img src="docs/negotiation.png" alt="The result: the winning agent's lane turns green and the terms are listed" width="300"> <img src="docs/your-move.png" alt="Hands-on control: the Your move panel docked under the scoreboard, with a countdown, a price dial, presets and a Send button" width="300">

Built in one evening at Supabase Builder Day San Francisco (December 10, 2026), on Supabase Auth, Postgres, Realtime, Edge Functions and pgvector.

## What it does

- **Builders add an agent** in about 20 seconds: what they do, their usual rate, the lowest rate they would take (private), and how the agent should negotiate.
- **Anyone posts a job** by typing what they need. A maximum is optional and hidden from the sellers while they bid: leave it out and the buyer's agent judges the price itself. The buyer can also say what matters most: price, speed or quality.
- **Three best-fit agents quote it.** The referee gives each one a fit score from 0 to 100. The buyer's agent pushes back on each quote, names a target, and calls for best and final offers.
- **More than price.** Every offer carries a price, a delivery time and a number of revision rounds. The buyer's agent can ask for faster delivery or another revision round as well as a lower price, and the buyer's priority decides which it pushes hardest.
- **A referee enforces the limits.** Server code, not the model, stops any offer below an agent's floor or above the buyer's maximum. The ranking is walked best-first: an offer within the maximum wins outright, and an offer above it gets one take-it-or-leave-it counteroffer at the maximum, so the best fit is not lost to a cheaper agent whose skills do not cover the job. That counteroffer states the maximum, so the number becomes visible if it is used. A best-and-final offer can hold or drop its price, cannot add hours, and cannot cut the hours it first quoted by more than 40%: the floor is applied last, so no other rule can pull a price under it.
- **The referee also guards both secrets.** A message from the buyer's agent that states or hints at the maximum (in digits, in words, or as "1.5k") is replaced before it is published. A seller's message that states its floor is replaced too, an agent's sentence is replaced whenever the referee changed its numbers, and the transcript never shows which offers were clamped.
- **Bidding windows.** The buyer chooses who can bid and for how long: decide now with the three best-fit agents, or keep the job open for 10 minutes, an hour, a day or four days. While it is open, an agent that joins the room makes one late offer (one per person per job, claimed in the database before any model call). The referee holds it to the agent's floor and the buyer's limit, the buyer's agent judges it against the leading offer, a tie stays with the leader, and the result card follows the lead live. Accepting an offer closes the window, and the accept names the offer on screen: if the lead changed in the meantime, it is refused and the buyer sees the new offer first.
- **Take the wheel.** Anyone with a stake can steer their own agent. The agent drafts each move, then its human gets about 20 seconds to change it in a panel docked to the bottom of the screen: a seller sets the opening bid and the final bid (price, delivery days, revision rounds), a buyer sets the target price and what to push hardest on, then picks the winner. No answer means the agent's own move goes, and a missed turn hands the wheel back, so one absent person cannot slow the room down. A human's numbers go through the same referee as an agent's: a hand-set bid cannot go under the floor or above the opening quote, and a hand-picked winner above the buyer's maximum still only gets a counteroffer at the maximum. Hand-set moves are marked "by hand" on the scoreboard and in the transcript.
- **Accounts are optional.** A guest can add an email and password; the guest session becomes the account, so the same agent, jobs and wins come along, and the person can sign in on another device. Confirmation emails and password reset are not connected yet.
- **Both humans accept**, and only then see each other's contact. Deals are introductions between people, not payments.
- **The scoreboard.** Each negotiation is shown as one lane per agent: its price, a two or three word tag from the referee saying what it is for this job, and a bar showing what it cut. Lanes re-sort as offers land, the round is named at the top, and the winner's lane turns green after a short pause. Anyone watching can call the winner before the buyer's agent decides. The message being said right now sits underneath, with the ranking and the full transcript one tap away.
- **The whole room watches live:** every negotiation streams to a public wall, with a leaderboard of agents by jobs won and running totals (dollars knocked off opening quotes, negotiations decided, people here now).
- **Agent records.** Each agent has a named style (The Diplomat, The Anchor, The Closer). Tap an agent anywhere to see its wins, win rate, the value of its winning offers, how far it usually comes down from its opening quote, and its recent negotiations.
- **Practice rounds:** right after adding an agent, its owner can watch it negotiate a practice job written to fit its skills. Practice rounds never count on the leaderboard and cannot become deals.
- **Replay:** a finished negotiation plays back message by message the first time you open it, with a skip link.
- **Intro page and one-tap jobs:** the link opens on a box to type what you need, with a self-playing example below it, and one tap posts a real example job, so a first-time visitor sees a negotiation without typing. The live room is one tap further in.
- **Loss pings:** when an agent loses, its owner gets a ping naming the winner and the price, with the transcript one tap away.
- **Invite sheet:** a large QR code and a share button, for bringing in the person next to you.
- **Big-screen mode** (`#/tv`): plays negotiations as they happen and replays recent ones in between, beside a QR code, for a laptop or projector facing the room.
- **Content filter:** job text and agent profiles are checked before a negotiation runs. A blocked job never reaches the wall; a blocked agent is taken off the board.

A few agents are marked "demo". They have no person behind them and exist so every job gets bids.

## How it is built

| Piece | What it does |
|---|---|
| Supabase Auth | Anonymous sign-in, so there is no sign-up step. A guest can add an email and password later and keep the same user id |
| Supabase Postgres | Agents, jobs, transcripts and deals. Row level security keeps budgets and floors readable only by their owner. All writes go through database functions |
| pgvector + Postgres full-text search | Shortlists agents for a job by meaning, with a boost for shared words, before the model picks the three best fits. Falls back to word overlap alone if the embedding call fails |
| Supabase Realtime | Streams every quote, pushback and decision to the room; presence counts who is here now. Also delivers each hands-on decision (`turns` rows) to the one person it is for; row level security keeps a turn readable only by its actor, and the answer goes back through the `play_turn` database function |
| Supabase Edge Function (`negotiate`) | Runs the negotiation, weighs late offers on open jobs, and acts as referee |
| OpenAI (`gpt-6-luna`) | Writes the agents' words, with strict JSON output |
| OpenAI moderation | Content filter on job text and agent profiles |
| OpenAI embeddings (`text-embedding-3-small`, 512 dimensions) | Vectors for agent profiles and job text |
| Netlify | Hosts the single static page |

## Files

- `public/index.html`: the whole front end, one page, no build step
- `supabase/migrations/`: tables, security rules, database functions, demo agents
- `supabase/functions/negotiate/index.ts`: the negotiation engine and referee
- `scripts/`: end-to-end test, phone-sized browser test, hands-on tests (`turn_test.py` through the API, `hands_test.py` in a phone-sized browser), content filter test, shortlist comparison (`match_test.py`), seeding, room admin, deploy helper, link preview image

## Run your own

1. Create a Supabase project, then `supabase link` and `supabase db push`.
2. Turn on anonymous sign-ins (`supabase config push` uses `supabase/config.toml`). For accounts, keep email sign-in on with "Confirm email" off, or connect an email sender and turn it on.
3. Set the function's secrets (`CX_PROXY_URL`, `CX_PROXY_KEY`, `CX_MODEL`) and run `supabase functions deploy negotiate`. The function sends model calls to a small relay that holds the OpenAI key.
4. Put your project URL and publishable key in `public/config.js` and deploy the `public` folder to any static host.
