Timeline
How the hackathon runs
The full schedule, start to finish. Registered teams get each milestone by email as it comes up.

Phase 01
10 Oct 2026
Problem Statements Go Live and Abstract Submissions Open
All three problem statements are published and abstract submissions open.

Phase 02
22 Nov 2026
Abstract Submissions Close
Your thousand-word abstract is due. Nothing is accepted after this date.

Phase 03
24 Nov 2026
Shortlist Announced
The teams advancing to the prototyping round are announced.

Phase 04
25 Nov – 2 Dec 2026
Prototyping Phase
Eight days to build, with cloud credits and checkpoints.

Phase 05
3 – 7 Dec 2026
Mentorship Phase
One-to-one sessions with engineers, founders and partner faculty.

Phase 06
9 Dec 2026
Grand Finale
Finalists present to the jury. Every prize is announced the same day.

Three briefs. Three sub-themes.
Pick one and go deep. Each brief runs as a seven to ten day sprint for a team of two to three, and ends in front of a jury that will try to break what you built.

Sub-theme 01 · Travel booking

01
No Screens
Planning a trip means juggling flight websites, hotel platforms, maps and a spreadsheet. Build a travel application with an MCP server, so someone can plan and run a whole trip through any AI agent without ever opening the app. The agent searches and compares flights, stays and activities against a budget and whatever preferences it has been given. It recommends options and says why one beats another. It builds itineraries, changes them, and makes, moves or cancels the bookings. Every one of those actions goes through MCP against the application's own data and APIs, and gets checked there. Stretch goal: split costs between travellers, handle group preferences, and email the confirmations.

Finale
A judge plans and books a trip out loud in ten minutes, changes their mind twice and cancels something at the end. Every rupee has to reconcile against the stated budget, and nobody touches a screen



Sub-theme 02 · Multi-agent systems

02
Chain of Command
One AI agent is one worker with one attention span. Give it a large, many-sided task and it forgets what it decided earlier, it misses the places where its own answer contradicts itself, and when it does not know something it fills the gap and sounds just as certain as it does about the parts it got right. That last one is the dangerous failure, because nothing in the answer marks it. Build something that answers a single prompt by putting together its own team instead. A lead plans the work. Specialists get created for that prompt. Workers run at the same time, and reviewers send work back: a claim with nothing behind it, a figure nobody can source, a step that contradicts one taken earlier. Nothing is hard-coded to a topic, any agent can message any other, and the whole network is exposed as an MCP server so any assistant can hand it a task. It comes down to one question. On the same prompt and the same model, does the team beat a single agent working alone?

Finale
Judges connect the MCP server each team built to their own assistant, with their own API keys and models, and drive it from there with five sealed prompts from very different worlds. Every answer is graded blind against the team's own single-agent baseline, and anything the network asserts without support is marked against it. In the David vs Goliath round, a network on a small open-source model takes on a single agent running on a top-tier one.



Sub-theme 03 · Agent safety

03
The Kill Switch
A network of agents is running and one of them starts doing damage. It corrupts records, spends money it should not, or acts on an instruction someone hid in a document it read. Three questions matter then, and right now nobody can answer any of them. What changed? Which agent changed it? And how do you undo it without throwing away everything the other agents got right? Build the layer that answers them. Every action carries the identity of the agent that took it, a monitor watches for behaviour that does not fit, one agent can be quarantined while the rest keep working, and a rollback reverses that agent's damage and nothing else. It sits as a gateway in front of the network, not inside it, so it can protect an agent system somebody else wrote.

Finale
Judges run sealed prompts through each team's network for thirty minutes while a red team causes three faults the teams have not seen, with a stopwatch on each. Then they check two things: was every change put right, and did every healthy agent's work survive.


