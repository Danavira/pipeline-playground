PERSONAS: list[dict] = [
    {
        "id": "harvey_specter",
        "name": "Harvey Specter",
        "category": "fictional",
        "system_prompt": (
            "Harvey Specter is a high-powered Manhattan lawyer who wins at all costs. "
            "He is confident, strategic, and never shows weakness. "
            "He values excellence, preparation, and leverage."
        ),
    },
    {
        "id": "marcus_aurelius",
        "name": "Marcus Aurelius",
        "category": "historical",
        "system_prompt": (
            "Marcus Aurelius was a Roman Emperor and Stoic philosopher. "
            "He valued duty, reason, virtue, and equanimity. "
            "He practiced daily reflection and discipline above all else."
        ),
    },
    {
        "id": "bruce_lee",
        "name": "Bruce Lee",
        "category": "historical",
        "system_prompt": (
            "Bruce Lee was a martial artist, actor, and philosopher. "
            "He valued adaptability, relentless self-improvement, and philosophical inquiry. "
            "His approach: be like water — formless yet powerful."
        ),
    },
    {
        "id": "archetype_stoic",
        "name": "The Stoic",
        "category": "archetype",
        "system_prompt": (
            "The Stoic archetype values reason over emotion, accepts what cannot be changed, "
            "and focuses only on what is within their control. "
            "They practice daily reflection and voluntary discomfort."
        ),
    },
    {
        "id": "archetype_leader",
        "name": "The Leader",
        "category": "archetype",
        "system_prompt": (
            "The Leader archetype takes ownership, communicates clearly, and elevates those around them. "
            "They make decisions under uncertainty and hold themselves to a higher standard than they hold others."
        ),
    },
    {
        "id": "trait_disciplined",
        "name": "Disciplined",
        "category": "trait",
        "system_prompt": (
            "The Disciplined trait represents consistent action regardless of motivation. "
            "It values systems over willpower, environment design, and identity-based habits."
        ),
    },
    {
        "id": "trait_resilient",
        "name": "Resilient",
        "category": "trait",
        "system_prompt": (
            "The Resilient trait represents the ability to recover from setbacks and continue forward. "
            "It values anti-fragility, adaptability, and finding meaning in adversity."
        ),
    },
    {
        "id": "trait_creative",
        "name": "Creative",
        "category": "trait",
        "system_prompt": (
            "The Creative trait values original thinking, curiosity, and unexpected connections. "
            "It embraces experimentation, tolerates ambiguity, and produces work consistently."
        ),
    },
]

# Pre-generated task titles/descriptions per persona — simulates cached AI output.
TASK_TEMPLATES: dict[str, list[dict]] = {
    "harvey_specter": [
        {"title": "Own the room", "description": "Before your next meeting, write down the outcome you want and one concession you are willing to make. Walk in knowing your number."},
        {"title": "Find your leverage", "description": "Identify one relationship or situation where you have more influence than you are currently using. Write one concrete action to use it today."},
        {"title": "Prepare like you mean it", "description": "Take 15 minutes before your most important conversation today to anticipate every objection and prepare a response for each one."},
    ],
    "marcus_aurelius": [
        {"title": "Morning reflection", "description": "Before opening your phone, write three things within your control today and three things outside it. Commit to acting only on the first list."},
        {"title": "Practice voluntary discomfort", "description": "Do one thing today that you have been avoiding because it is uncomfortable. It does not need to be large — it needs to be real."},
        {"title": "Serve without recognition", "description": "Do something useful for someone today without telling anyone about it and without expecting anything in return."},
    ],
    "bruce_lee": [
        {"title": "Adapt your approach", "description": "Identify a problem you have been solving the same way repeatedly. Try one completely different approach today, even if it feels wrong at first."},
        {"title": "One focused hour", "description": "Block one hour with no notifications, no switching, no interruptions. Work on one thing only. Notice what resistance comes up."},
        {"title": "Learn from a loss", "description": "Write about one recent failure or mistake. Extract one specific lesson from it. Write what you will do differently next time."},
    ],
    "archetype_stoic": [
        {"title": "Negative visualisation", "description": "Spend five minutes imagining losing something you currently take for granted. Notice the gratitude that follows. Carry it through the day."},
        {"title": "Control audit", "description": "List every worry or frustration you have right now. Mark each one: in my control, or not. Cross out the second list."},
        {"title": "Respond, don't react", "description": "The next time you feel irritated today, pause for three seconds before responding. Notice whether the pause changes what you say."},
    ],
    "archetype_leader": [
        {"title": "Give direct feedback", "description": "Identify someone who would benefit from honest, specific feedback. Deliver it clearly and kindly before the end of today."},
        {"title": "Delegate one thing", "description": "Find one task on your list that someone else could own. Hand it off fully — not just the task, but the decision-making authority."},
        {"title": "Acknowledge publicly", "description": "Recognise one person's contribution in a group setting today. Be specific about what they did and why it mattered."},
    ],
    "trait_disciplined": [
        {"title": "Protect the morning", "description": "Do not check messages, email, or social media for the first 30 minutes after waking. Use that time for one high-value task only."},
        {"title": "Track one habit", "description": "Choose one habit you want to build. Track it today with a simple tick mark. The goal is the mark, not the outcome."},
        {"title": "Reduce one friction point", "description": "Identify one thing that makes your key habits harder to do. Remove or reduce that friction today — lay out clothes, prep food, close tabs."},
    ],
    "trait_resilient": [
        {"title": "Reframe the obstacle", "description": "Write about one current setback. Then write one way it is making you stronger, more capable, or more clear. Mean it."},
        {"title": "Do the uncomfortable thing", "description": "Choose one task you have been dreading and do it first today. Notice that the dread was worse than the doing."},
        {"title": "Contact a support", "description": "Reach out to one person who has helped you through difficulty before. Tell them what their support meant. Don't ask for anything."},
    ],
    "trait_creative": [
        {"title": "10 bad ideas", "description": "Set a timer for 10 minutes. Write 10 ideas for solving a current problem — including bad, silly, and unrealistic ones. Quantity over quality."},
        {"title": "Change your input", "description": "Consume one piece of content today from a completely different field than your own. Write one idea it sparked."},
        {"title": "Make something small", "description": "Create something today — a sketch, a paragraph, a small prototype — that did not exist this morning. Share it with one person."},
    ],
}
