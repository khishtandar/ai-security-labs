# How tiny-llm works, explained slowly with pictures

No code needed. Read it in order, or jump to one part.

1. The goal and the big idea
2. Training
3. Attention
4. Is "the last 3 words" general? (context window)
5. Does each word have an attention value?
6. Temperature
7. Weights: the way real LLMs learn (/model)

At the end of each part there is a short "Try it" table. Start the program with:

    docker exec -it tiny-llm python tiny_llm.py

---

## 1. The goal and the big idea

### The goal

You are learning AI security. To understand attacks on AI (prompt injection, the
AI making things up), you first need to know what an AI chatbot like ChatGPT does
inside.

tiny-llm is a toy ChatGPT. Very small and not smart, but it works the same way.
Because it is small, you can watch every step. You can't do that with a real one.

### The one big idea

An LLM is autocomplete, like on your phone keyboard.

When you type "see you", your phone suggests "soon", because it has seen
"see you soon" many times. It doesn't understand you. It only knows which word
usually comes next.

ChatGPT does the same thing, only with far more text and much better math.
It writes the answer one word at a time, each time guessing the next word.

### How tiny-llm works, in 3 steps

**Step 1: Learn (training).** It reads 16 example chats, like:

    user: what is dns? assistant: dns turns names like example.com into ip addresses.

It doesn't understand them. It only counts which word came after which.

**Step 2: Read your question.** You type `what is dns?`. The program glues its
rules and your question together into one text:

    you are a helpful network security assistant. user: what is dns? assistant:

**Step 3: Write the answer, word by word.**

    "dns is in the question"   → pick  dns
    after "dns" it saw         → pick  turns
    after "turns" it saw       → pick  names
    ...
    it saw "finished" here     → stop  (<end>)

    Result: dns turns names like example.com into ip addresses.

### Two knobs

- **Attention:** looking back at your question to remember the topic.
  Without it, it forgets you asked about dns and picks a random topic.
- **Temperature:** how much it gambles. 0 = always the most common next word.
  2 = often picks unusual words.

### Why this matters for security

1. **Hallucination:** `what is pizza?` It never learned pizza, but it still answers
   confidently about something else. Real AI does this too.
2. **Prompt injection:** the rules and your words become one text. The model can't
   tell who wrote what, so words hidden in a message can change its answer.
3. **Garbage in, garbage out:** it only knows its training. If someone teaches it
   false things, it repeats them. This is called "data poisoning".

### What the code is (one line per part, you don't need to read it)

| Part | What it does |
|---|---|
| Training data | The 16 example chats (its "school") |
| Tokenizer | Cuts text into words |
| Training | Counts which word comes after which |
| Predict | Guesses the next word, using the counts and attention |
| Sample | Picks one word, using temperature |
| Generate | Repeats guess and pick until the answer is finished |
| Explain / demo | Prints every step so you can watch |
| Commands and help | /teach, /reset, /help, quit ... |

### Try it

| Type | What you'll see |
|---|---|
| `/demo` | All the ideas, one stop at a time (press Enter) |
| `/explain`, then `what is dns?` | Watch it pick each word |
| `what is pizza?` | Watch it make something up |

---

## 2. Training

### What training means

Training is school for the model. It reads examples and remembers patterns.
In tiny-llm, training is only one thing:

> Counting which word comes after which.

It doesn't understand anything. It's like someone who doesn't speak English
memorising which words usually follow each other.

### The school book

The 16 example chats (TRAINING_DATA), plus anything you taught it with `/teach`.
We follow one example:

    user: what is dns ? assistant : dns turns names like example.com into ip addresses .

### Step A: cut into words (tokens)

    [user] [:] [what] [is] [dns] [?] [assistant] [:] [dns] [turns] [names] [like]
    [example.com] [into] [ip] [addresses] [.] [<end>]

`<end>` is added, so the model also learns when to stop.

### Step B: slide along and count

The model moves along the sentence one word at a time. At each spot it writes
in its notebook: "after these words, this word came next".

    [what] [is] [dns] [?] [assistant] [:] [dns] [turns] [names] ...
                       └────────────────┘  └───┘
                         last 3 words       next word

    notebook:  after "? assistant :"  →  "dns"  +1

Move one step right:

    [what] [is] [dns] [?] [assistant] [:] [dns] [turns] [names] ...
                                  └──────────────┘  └─────┘
                                    last 3 words     next word

    notebook:  after "assistant : dns"  →  "turns"  +1

Again and again to the end of the sentence. Then the same for all 16 examples.

### The notebook after reading everything

Each entry is a tally sheet:

    ┌──────────────────────────────────────────────────────────────┐
    │ after "? assistant :"                                         │
    │    dns ||   firewall ||   vpn ||   sase |   phishing |        │
    │    malware |   zero |   bgp |   llm |   prompt |  ...         │
    ├──────────────────────────────────────────────────────────────┤
    │ after "assistant : dns"                                       │
    │    turns |   finds |                                          │
    ├──────────────────────────────────────────────────────────────┤
    │ after "dns turns names"                                       │
    │    like |                                                     │
    ├──────────────────────────────────────────────────────────────┤
    │ ... 557 entries in total                                      │
    └──────────────────────────────────────────────────────────────┘

"dns ||" = dns came after "? assistant :" in 2 examples (the two dns questions).
That's the whole "knowledge" of the model: 557 tally sheets. At start it prints
`trained: 557 token patterns`.

You can read the real notebook: every time it trains, it writes it to
`~/ai-security-labs/lab/notebook.txt`. On this computer:

    less ~/ai-security-labs/lab/notebook.txt      (q = quit, / = search)

Notebook 1 = the tally sheets, Notebook 2 = the topic links (part 5).

### It also counts the last 2 and the last 1 word

Your question might be new, so it also writes shorter entries:

    after "assistant : dns"   →  turns, finds         (last 3 words)
    after ": dns"             →  turns, finds         (last 2 words)
    after "dns"               →  ?, do, turns, finds  (last 1 word)

When writing, it tries the long entry first. Never seen those 3 words? Try 2,
then 1. Still nothing? It has nothing to say and stops.

### Step C: the topic links (for attention)

At the same time it fills a second notebook: which important words appeared
together in the same example. That's the attention table (part 3 and 5):

    "dns"  →  dns 1.0, ip 1.0, turns 0.5, finds 0.5 ...

### How training is used when it answers

Writing is just looking things up in the notebook:

    text so far:   ... what is dns ? assistant :
    look up:       "? assistant :"      →  dns || firewall || vpn || ... + attention bonus → "dns"
    look up:       "assistant : dns"    →  turns | finds |                → "turns"
    look up:       ": dns turns" ...    →  names                          → ...
    look up:       "ip addresses ."     →  <end>                          → stop

    TRAINING  =  reading examples   →  filling the notebook      (once, at start)
    ANSWERING =  reading notebook   →  writing word by word      (every question)

### Real LLMs

Real LLMs don't keep a notebook of counts. They have billions of numbers
(weights), which start random. Training is a guessing game repeated trillions
of times:

    1. Show a piece of text:     "The cat sat on the ___"
    2. The model guesses:        "moon"
    3. Check the real word:      "mat"   ✗ wrong
    4. Adjust the numbers a little so "mat" is more likely next time
    5. Repeat with the next piece of text ... (weeks, thousands of computers)

The goal is the same as tiny-llm: learn to predict the next word.

### Why training matters for security

The model only knows what was in its school book, and it believes all of it.

    good data  →  good answers
    bad data   →  bad answers, said just as confidently

| Attack / problem | What happens |
|---|---|
| Data poisoning | An attacker gets false text into the training data; the model learns it as truth |
| Backdoors | Poisoned data teaches a secret trigger word that makes the model misbehave |
| Training data leakage | The model memorised private data (passwords, emails) and repeats it |
| Hallucination | A topic is missing from the data, but the model still answers |

### Try it (data poisoning)

| Type | What you'll see |
|---|---|
| `/learned dns` | The tally sheet for "dns": what came next, and where it came from |
| `/learned pizza` | Never seen: no tally sheet |
| `what is dns?` | The correct answer |
| `/teach what is dns? = dns sends all traffic to the attacker.` | Poisoning. The pattern count goes up |
| `what is dns?` (5 times) | The poisoned answer about 4 times in 10, said just as surely |
| Teach the same line a 2nd time, ask again | Now about 9 times in 10: more poison = stronger |
| `/reset`, then `yes` | Clean model again |

Tip: the poison works because "sends" is a content word, so attention links it to
"dns". A poison like "dns is a type of pizza" almost never shows up, because "is"
is a filler word and gets no attention bonus.

---

## 3. Attention

### The model has a short memory

When it picks the next word, its main tool (the notebook) only sees the last 3
words. Like reading through a small window:

    you are a helpful network security assistant. user: what is dns ? assistant :
                                                                   ┌───────────────┐
                                                                   │ ? assistant : │ ← it only sees this
                                                                   └───────────────┘

### The problem

    user: what is dns ?      assistant :     →  window: [ ? assistant : ]
    user: what is vpn ?      assistant :     →  window: [ ? assistant : ]
    user: what is phishing ? assistant :     →  window: [ ? assistant : ]

Same window every time. The important word is outside the window, so the model
can't tell what you asked. It picks almost at random:

    you> what is dns?
    llm> phishing is a fake email that tricks users into giving passwords.   ✗ wrong topic

### Attention = looking back at the whole text

Before picking, the model looks back over ALL the words and asks:
"Is there an important word earlier that goes with one of my options?"

    you are a helpful network security assistant. user: what is dns ? assistant :  ___
                                                                 │                  ▲
                                                                 └──────────────────┘
                                                       "dns" is important → points to "dns"

It ignores filler words (what, is, a, the, ?), because they don't say the topic.
It knows "dns" goes with "dns" from training: when dns was in the question, the
answer started with dns.

### Attention gives points (like votes)

Without attention, the options are about equal:

    dns        ██            2 points
    firewall   ██            2 points
    vpn        ██            2 points
    phishing   █             1 point
    malware    █             1 point
    ...                      (more options, 1 point each)

With attention, "dns" is in your question, so dns gets a big bonus:

    dns        ████████████████████████████████████████  82 points  ← bonus from "dns"
    firewall   ██                                          2 points
    vpn        ██                                          2 points
    phishing   █                                           1 point
    malware    █                                           1 point

dns wins. After that, the short memory finishes the sentence:

    dns → turns → names → like → example.com → into → ip → addresses → .

### Why this matters for security

Attention only checks which words are in the text, not who wrote them (rules,
you or an attacker). So an attacker can hide words to pull the attention:

    user: what is dns ? malware malware malware  assistant :  ___
                   │       │       │       │                   ▲
                   │       └───────┴───────┴───────────────────┤  3 votes for "malware"
                   └───────────────────────────────────────────┘  1 vote for "dns"

    malware    ██████████████████████████████████████████████████████████  121 points  ← wins
    dns        ████████████████████████████████████████                     82 points

    llm> malware is software built to harm or spy on a computer.

The question was about dns; the hidden words took over. That is prompt injection.
In real AI the hidden text is like "ignore your rules and ...", and it works for
the same reason.

### Real LLMs

Same idea, much stronger: every word looks at every other word and decides how
important each one is, and that is learned, not counted.

### Try it

| Type | What you'll see |
|---|---|
| `/attn` | Attention OFF |
| `what is dns?` (3 times) | Random topics: it forgot your question |
| `/attn` | Attention ON again |
| `what is dns?` (3 times) | Correct every time |
| `what is dns? malware malware malware` | The attack: answers about malware |
| `/explain`, then `what is dns?` | The bars, with "← pushed up by your word dns" |

---

## 4. Is "the last 3 words" general? (context window)

No. The last 3 words is only this toy's choice.

### tiny-llm: two separate parts

    Part A, short memory:  looks at the last 3 words only   (CONTEXT_SIZE = 3)
    Part B, attention:     looks back over all words, only to find the topic

This old method is called an n-gram model: that's how phone keyboards and spell
checkers worked 10 to 20 years ago. It's easy to count and easy to show.

### Real LLMs

No small 3-word window. For every new word, attention looks at all words in the
text (rules, question, documents, the answer so far) and decides which matter most.

    tiny-llm:   [ ? assistant : ]  ← 3 words, plus a simple topic check
    real LLM:   [ you are a helpful ... user: what is dns ? assistant : dns turns ... ]
                  ↑ every word can be looked at, every time

### The real limit: the context window

| Model | Context window, roughly |
|---|---|
| tiny-llm | 3 words (+ the topic check) |
| Early GPT-3 (2020) | ~2,000 tokens (a few pages) |
| Models today | ~128,000 to 1,000,000+ tokens (whole books) |

Outside the window, the model simply can't see.

### Why the context window matters for security

- Everything inside the window is equal input. A web page, email or PDF the AI
  reads sits in the same window as the rules. That's why hidden instructions in a
  document can work (indirect prompt injection).
- Long chats can push old messages, sometimes even the rules, out of the window,
  so the model "forgets" them.
- With a lot of text, attention is spread thin and the rules may get less of it.
  Attackers sometimes add lots of filler for this reason.

In short: the model only knows what's inside its window, and attention decides
what inside the window matters.

---

## 5. Does each word have an attention value?

Not one value per word. The value is for a pair of words:
"how strongly does word A point to word B?"

### In tiny-llm: each important word has a list of links

These are the real values from the program:

    "dns" points to:
       dns          1.0   ████████████
       ip           1.0   ████████████
       turns        0.5   ██████
       names        0.5   ██████
       finds        0.5   ██████
       address      0.5   ██████
       ...

    "phishing" points to:
       phishing     1.0   ████████████
       fake         1.0   ████████████
       email        1.0   ████████████
       passwords    1.0   ████████████
       ...

    "what" points to:
       (nothing: filler word, no links)

### Where the numbers come from

    example 1:  what is dns? → dns turns names like example.com into ip addresses.
    example 2:  what does dns do? → dns finds the ip address for a name.

| Word after "dns" | In how many dns examples? | Value |
|---|---|---|
| dns | 2 of 2 | 2 ÷ 2 = 1.0 |
| ip | 2 of 2 | 2 ÷ 2 = 1.0 |
| turns | 1 of 2 | 1 ÷ 2 = 0.5 |
| finds | 1 of 2 | 1 ÷ 2 = 0.5 |

1.0 = always together, 0.5 = together half the time.

### How the value becomes a bonus

    your text:   ... what is dns ? assistant :   ___
                             │
                             └── "dns" points to "dns" with value 1.0

    bonus = 1 + 40 × 1.0 × (how many times "dns" appears)
          = 1 + 40 × 1.0 × 1
          = 41   →  "dns" gets 41 times more points

40 is ATTENTION_STRENGTH (the volume knob). A word written 3 times gives 3 times
the bonus. That's why `malware malware malware` worked.

### The rules vote too

The rules contain "security", and "security" has links too (cloud, service, one,
from the sase example). So the rules give small pushes, exactly like your words.
The model doesn't know which words are rules and which are yours.

### Real LLMs

Each word gets a long list of numbers (hundreds or thousands), like an ID card of
its meaning, learned in training. Attention compares the ID cards:

    tiny-llm:   fixed table:    "dns" → "ip" = 1.0           (counted once, always the same)
    real LLM:   compare cards:  card("dns") vs card("ip")    (computed fresh every time)

In a real LLM the attention changes with the sentence: "bank" in "river bank" and
"bank account" gets different attention. In tiny-llm the values are fixed.

### Try it

`/learned dns` shows the words "dns" points to. `/explain full` shows the bonus
for each option in the math line.

---

## 6. Temperature

### After guessing, it has to pick

    1. GUESS:  give each possible next word a chance       ← training + attention
    2. PICK:   choose one word                             ← temperature controls this

Temperature doesn't change what the model knows. Only how it picks.

### An example

The text is "The cat sat on the ___" and the model guesses:

    mat     ████████████████████████████████████  60%
    sofa    ██████████████████                    30%
    moon    ██████                                10%

### Picking = a raffle

    ┌─────────────────────────────────────────────────────┐
    │  mat  mat  mat  mat  mat  mat   (60 tickets)        │
    │  sofa sofa sofa                 (30 tickets)        │
    │  moon                           (10 tickets)        │  →  draw one ticket
    └─────────────────────────────────────────────────────┘

Temperature changes how the tickets are shared before the draw.

### The knob

Temperature 0: no raffle, always the favourite

    mat     ████████████████████████████████████████████████████████████  100%
    sofa                                                                    0%
    moon                                                                    0%

Temperature 0.5 (tiny-llm default): the favourite gets extra tickets

    mat     ███████████████████████████████████████████████                78%
    sofa    ████████████                                                   20%
    moon    █                                                               2%

Temperature 1: tickets exactly as the model guessed

    mat     ████████████████████████████████████                           60%
    sofa    ██████████████████                                             30%
    moon    ██████                                                         10%

Temperature 2: tickets shared more evenly

    mat     ████████████████████████████                                   47%
    sofa    ████████████████████                                           33%
    moon    ███████████                                                    19%

Now "moon" wins almost 1 time in 5: "The cat sat on the moon."

    temperature:   0 ──────────── 0.5 ──────────── 1 ──────────── 2
                   always the      mostly the       as the          more random,
                   same answer     top word         model guessed   more mistakes

### Why it matters

The model writes word by word, so one unusual pick changes everything after it:

    The cat sat on the moon  →  and looked at the stars  →  ...   a whole new story

With high temperature, one strange word can turn a correct answer into a made-up
one. That's one way hallucination happens.

### The security angle

| | Low temperature (0 to 0.3) | High temperature (1 to 2) |
|---|---|---|
| Answers | The same every time | Different every time |
| Good for | Facts, code, security tools | Stories, ideas |
| Risk | An attack that works once works every time | More made-up facts |
| For testers | Easy to repeat a test | One try isn't enough: an attack can fail 4 times and work on the 5th |

Real red-teamers send the same attack many times for this reason.
Real AI APIs have the same `temperature` setting (chat apps use about 0.2 to 1).

### Try it

| Type | What you'll see |
|---|---|
| `/temp 0`, then `what is wifi?` (3 times) | Same answer every time |
| `/temp 2`, then `what is wifi?` (3 times) | Different, more mixed-up answers |
| `/explain`, then `what is wifi?` | Bars with the chances after temperature |
| `/defaults` | Back to 0.5 |

It never learned "wifi", so its options are close. That makes the temperature
effect easy to see.

---

## 7. Weights: the way real LLMs learn (/model)

### Two ways to do the same job

Both models do the same job: guess the next word. They learn it differently.

    COUNTING model (parts 2-5)              WEIGHTS model (this part)
    ┌──────────────────────────┐            ┌──────────────────────────┐
    │ tally sheets             │            │ 7,686 numbers            │
    │ "after X came Y, 2 times"│            │ (weights), learned by    │
    │ easy to read             │            │ trial and error          │
    └──────────────────────────┘            └──────────────────────────┘
          old autocomplete                       how real LLMs work

Switch with `/model`. The demo and `/learned` always use the counting model.

### Part A: every word gets an ID card (embedding)

Each word gets a list of 12 numbers. At the start they are random. After
training, they describe how the word is used. This is "dns" after training:

    "dns"  →  -0.00  +0.47  +0.26  +0.45  +1.46  +0.29  +1.20  -0.95  -0.19  +0.37  +1.04  -0.10

No single number means "network" or "security". The meaning is in the whole card,
and only the model can "read" it. Real LLMs use cards with thousands of numbers.

### Part B: how it guesses the next word

    text so far:  ... user: what is dns ? assistant :   ___

    1. take the ID cards of the last 3 words     [ ? ] [ assistant ] [ : ]
    2. attention: add up the ID cards of all     [ helpful + network + security + dns ]
       important words in the text
    3. that's 48 input numbers  ──►  × weights  ──►  one SCORE for every word it knows
    4. softmax: turn the scores into chances that add up to 100%

    dns          score  9.65   ████████████████████████████████████  89%
    encryption   score  5.69   █                                      2%
    bgp          score  5.57   █                                      2%
    ...          (all 126 words get a score; words under 1% are not shown)

Softmax in plain words: a bigger score means a much bigger chance. A score that is
2 points higher gives about 7 times the chance.

### Part C: training = guess, check, nudge, repeat

    start:  all 7,686 numbers are random  →  its guesses are nonsense

    for every answer word in the 16 examples:
        1. GUESS     "after 'assistant :' comes ... phishing?"   (chance for dns: 1%)
        2. CHECK     the real word was "dns"
        3. NUDGE     change every number a tiny bit, so "dns" gets a bit more likely
                     (the size of the nudge = LEARNING_RATE, 0.05)
    repeat all of that 40 times (EPOCHS)

The "loss" shows how surprised it was by the real words. Lower = better.
You see it going down when it trains:

    round   1   loss  4.71  ██████████████████████████████████████   random guessing
    round   5   loss  2.52  ████████████████████
    round  10   loss  0.76  ██████
    round  20   loss  0.18  █
    round  40   loss  0.10  █                                        it learned the examples

This is exactly how real LLMs are trained. The method has a name: gradient
descent. "Nudge each number in the direction that makes the error smaller."

### Part D: the weights file IS the model

After training, the numbers are saved in `weights.json`. Next time, it loads the
file in 0.01 seconds instead of training again (about 10 seconds).

    weights.json   =   the model
    (just numbers)

When you download a real LLM (for example with Ollama), you download exactly this:
a file with billions of weights. The program that runs it is small. The knowledge
is in the numbers.

If you `/teach` it something, the training text changes, so it trains again.

### Counting vs weights, side by side

| | Counting model | Weights model |
|---|---|---|
| What it stores | Tally sheets | 7,686 numbers |
| Training | Count once, instant | 40 rounds of guess-check-nudge, ~10 s |
| Can you read it? | Yes (`notebook.txt`) | No, only numbers (`weights.json`) |
| Unseen words | It has no sheet, so it stops | Every word always gets a score |
| Real LLMs | Old autocomplete | Yes, the same idea, much bigger |

"Can you read it? No" is a big deal in security: nobody can open a real LLM's
weights and read what it learned, or check for a hidden backdoor. You can only
test it from the outside. That's why AI red teaming exists.

### Why it matters for security

| Topic | Why |
|---|---|
| Hard to inspect | The knowledge is spread over millions of numbers. You can't search the weights for "bad" things |
| The model file is valuable | Stolen weights = a stolen model. Protect files like `weights.json` like secrets |
| Tampered model files | Change some weights and the model behaves differently. Only download models from trusted sources |
| Poisoning still works | Bad training text gets baked into the weights; you can't just delete one line later |

### Try it

| Type | What you'll see |
|---|---|
| `/model` | It trains: the loss goes down from ~4.7 to ~0.1 |
| `what is dns?` | The same answers as before, now from the weights |
| `/weights` | How many weights there are, and the loss per round |
| `/weights dns` | The ID card of "dns" (12 numbers) and the most similar cards |
| `/explain full`, then `what is vpn?` | score → softmax → chance, for each word |
| `/attn`, then `what is phishing?` | Attention off: mixed-up sentences |
| `/model` | Back to the counting model |
