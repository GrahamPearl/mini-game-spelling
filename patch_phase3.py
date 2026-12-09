#!/usr/bin/env python3
"""
patch_phase3.py - CAPS Reading Quest, Phase 3 (items 3.1 to 3.4)

  3.1 Teacher-led running record: miscue types (substitution / omission / insertion /
      self-corrected), retell and expression scores, saved per record, 6 new graded passages,
      miscue guide.  Patched into web/teacher.html (server mode) and web/index.html (local mode).
  3.2 Matching pairs  (type "match"): two columns, tap to pair, marked by pair set.
  3.3 Word sort       (type "sort"):  same UI as 3.2 with 2 or 3 buckets.
  3.4 Poetry          : 12 original poems x 4 questions; a literal backslash-n is allowed in passages.

It patches three files and writes one bank file:
    web/index.html    learner app        (originals saved as *.pre_phase3.bak)
    web/teacher.html  teacher dashboard
    server.py         bank loader, marking, assessment builder, assessment start, fluency records
    banks/bank_phase3.txt   113 items; the server loads every .txt in banks/ at startup

Usage (run from the project folder that contains server.py and web/):
    python patch_phase3.py             # patch everything
    python patch_phase3.py --dry-run   # check every anchor and the new server.py syntax, write nothing
    python patch_phase3.py --no-server # only the two html files and the bank file
    python patch_phase3.py --web DIR --server FILE --banks DIR   # if your layout differs

All-or-nothing: every file is patched in memory first, and nothing is written unless every anchor
matches exactly once and the new server.py compiles. Line endings (CRLF or LF) are preserved.
The script is idempotent: running it twice does nothing the second time.
After patching: stop and restart server.py, then hard-refresh the learner and teacher pages.
The assessment builder lists "match" and "sort" but leaves them UNTICKED by default.
"""
import argparse, json, os, random, shutil, sys

MARK = "/* PHASE3-APPLIED */"

# ------------------------------------------------------------------ CONTENT
HINT_WM = "Match the words you are sure of first. Then use what is left."
HINT_PX = "Split the word into prefix, root and suffix. What does each part mean?"
HINT_CE = "Ask: what happened first, and what happened because of it?"

# (level, prompt, "left>right;left>right...")
MATCH = [
 # word-meaning (14)
 (5, "Match each word to its meaning.", "enormous>very big;tiny>very small;ancient>very old;swift>very fast", HINT_WM),
 (5, "Match each feeling word to its meaning.", "gloomy>sad and dark;cheerful>happy and bright;furious>very angry;nervous>worried and shaky", HINT_WM),
 (6, "Match each word to its meaning.", "reluctant>unwilling;abundant>more than enough;fragile>easily broken;vacant>empty;genuine>real", HINT_WM),
 (6, "Match each nature word to its meaning.", "drought>a long time without rain;habitat>the place where an animal lives;predator>an animal that hunts others;nectar>the sweet liquid in flowers;harvest>the gathering of ripe crops", HINT_WM),
 (6, "Match each word to a word with the same meaning.", "huge>enormous;begin>commence;rapid>quick;silent>quiet", HINT_WM),
 (6, "Match each word to its opposite.", "ancient>modern;generous>mean;calm>stormy;brave>cowardly", HINT_WM),
 (6, "Match each describing word to its meaning.", "timid>shy and fearful;courteous>polite;exhausted>very tired;hungry>needing food", HINT_WM),
 (7, "Match each science word to its meaning.", "evaporate>change from liquid to gas;condense>change from gas to liquid;absorb>soak up;filter>remove the unwanted bits", HINT_WM),
 (7, "Match each geography word to its meaning.", "continent>a very large landmass;peninsula>land almost surrounded by water;estuary>where a river meets the sea;plateau>high flat land", HINT_WM),
 (8, "Match each idiom to what it means.", "raining cats and dogs>raining very heavily;a piece of cake>very easy;under the weather>feeling ill;break the ice>start a friendly conversation", "Idioms are not literal. Think about the situation where you would say it."),
 (8, "Match each simile to what it suggests.", "as quiet as a mouse>very quiet;as strong as an ox>very strong;as light as a feather>weighs very little;as cold as ice>freezing", "A simile compares two things. What quality do they share?"),
 (9, "Match each informal word to its formal word.", "kids>children;cop>police officer;buddy>friend;grub>food", "Formal words are used in reports and letters."),
 (9, "Match each word to its meaning.", "their>belonging to them;there>in that place;weather>conditions of the sky;whether>if", "These words sound alike. Check how each one is used in a sentence."),
 (4, "Match each worker to the job they do.", "baker>makes bread;farmer>grows crops;doctor>treats sick people;teacher>helps learners learn", HINT_WM),
 # prefix-root (13)
 (5, "Match each prefix to its meaning.", "un->not;re->again;pre->before;mis->wrongly", HINT_PX),
 (5, "Match each prefix to its meaning.", "dis->the opposite of;over->too much;sub->under;inter->between", HINT_PX),
 (5, "Match each suffix to its meaning.", "-ful>full of;-less>without;-ly>in a way that is;-er>one who does", HINT_PX),
 (5, "Match each word to its meaning.", "unsafe>not safe;replay>play again;preview>see before;misspell>spell wrongly", HINT_PX),
 (5, "Match each suffix to its meaning.", "-ness>the state of being;-able>can be done;-ment>the result of;-ish>somewhat", HINT_PX),
 (9, "Match each Greek root to its meaning.", "bio>life;geo>earth;graph>write;phone>sound;tele>far", HINT_PX),
 (9, "Match each Latin root to its meaning.", "spect>look;port>carry;dict>say;aud>hear;scrib>write", HINT_PX),
 (9, "Match each word to its meaning.", "biology>the study of life;geography>describing the earth;telephone>sound from afar;audience>people who hear", HINT_PX),
 (9, "Match each word to its meaning.", "inspect>look at closely;export>carry out;dictate>say aloud for writing;audible>able to be heard", HINT_PX),
 (9, "Match each number prefix to its meaning.", "uni->one;bi->two;tri->three;quad->four", HINT_PX),
 (9, "Match each prefix to its meaning.", "micro->small;macro->large;mega->huge;semi->half", HINT_PX),
 (9, "Match each prefix to its meaning.", "anti->against;trans->across;super->above;sub->below;ex->out", HINT_PX),
 (9, "Match each word to its meaning.", "bicycle>two wheels;triangle>three sides;unicycle>one wheel;quartet>group of four", HINT_PX),
 # cause-effect (13)
 (11, "Match each cause to its effect.", "heavy rain>rivers overflow;no rain for months>dams run dry;strong wind>branches break;very hot sun>skin burns", HINT_CE),
 (11, "Match each cause to its effect.", "skipping breakfast>feeling hungry in class;studying hard>passing the test;staying up late>being tired;exercising often>getting fit", HINT_CE),
 (11, "Match each cause to its effect.", "plastic in storm drains>street flooding;litter on the beach>animals get hurt;planting trees>more shade;recycling>less waste", HINT_CE),
 (11, "Match each cause to its effect.", "load shedding>no power for the fridge;a flat tyre>the taxi stops;a broken window>the room gets cold;an empty petrol tank>the car stops", HINT_CE),
 (11, "Match each cause to its effect.", "forgetting a raincoat>getting wet;touching a hot pot>burning a finger;not charging a phone>it switches off;overwatering a plant>its roots rot", HINT_CE),
 (11, "Match each cause to its effect.", "cutting down forests>soil washes away;overfishing>fewer fish;pollution>dirty rivers;drought>crops fail", HINT_CE),
 (11, "Match each cause to its effect.", "vaccination>fewer people get ill;washing hands>fewer germs spread;enough sleep>better concentration;a balanced diet>more energy", HINT_CE),
 (11, "Match each cause to its effect.", "the bridge collapsed>traffic was diverted;the shop ran out of bread>people queued at the bakery;the bell rang>learners went to class;the referee blew the whistle>the game stopped", HINT_CE),
 (12, "Match each cause to its effect.", "a sale is advertised>more shoppers arrive;a song goes viral>the singer becomes famous;prices rise>fewer people buy;a good review>sales go up", HINT_CE),
 (11, "Match each cause to its effect.", "an earthquake>buildings shake;lightning>thunder follows;high tide>the beach is covered;a volcano erupts>ash fills the sky", HINT_CE),
 (11, "Match each cause to its effect.", "a kind word>someone smiles;a loud noise>the baby wakes up;a good joke>everyone laughs;a surprise party>the guest is shocked", HINT_CE),
 (10, "Match each event in nature to what follows.", "bees visit flowers>plants make seeds;a veld fire>new grass grows;rain on a dry field>seeds sprout;winter cold>some animals hibernate", HINT_CE),
 (12, "Match each cause to its effect.", "lack of sleep>poor concentration;screens before bed>hard to fall asleep;skipping exercise>less fitness;stress>headaches", HINT_CE),
]

HINT_FO = "A fact can be checked or measured. An opinion uses belief words like best, worst, should."
HINT_FI = "Formal language is used with teachers, in letters and in reports. Informal language is for friends."
HINT_LF = "Literal means exactly what the words say. Figurative means something more is meant."
HINT_CS = "A cause makes something happen. An effect is what happens next."
HINT_PS = "Nouns name things, verbs show action, adjectives describe."
# (level, skill, prompt, "Bucket:a~b~c;Bucket:d~e~f", hint)
SORT = [
 (7, "fact", "Sort each sentence into Fact or Opinion.", "Fact:Cape Town is in the Western Cape~Water boils at 100 degrees Celsius~A week has seven days;Opinion:Durban has the best beaches~Maths is the hardest subject~Pizza tastes better than pap", HINT_FO),
 (7, "fact", "Sort each sentence into Fact or Opinion.", "Fact:The Kruger National Park was proclaimed in 1926~A spider has eight legs~The sun rises in the east~Johannesburg is in Gauteng;Opinion:Lions are the most beautiful animals~Winter is the worst season~Soccer is boring", HINT_FO),
 (7, "fact", "Sort each sentence into Fact or Opinion.", "Fact:Table Mountain is 1085 metres high~Rooibos grows in the Cederberg~Penguins are birds~Mandela became president in 1994;Opinion:Rooibos is the tastiest drink~The beach is better than the mountains~Grade 5 is the best year at school", HINT_FO),
 (7, "fact", "Sort each sentence into Fact or Opinion.", "Fact:The human body has 206 bones~Plants need sunlight to grow~Rain falls from clouds~Gold is a metal;Opinion:Science is the most interesting subject~Spiders are scary~Winter mornings are miserable", HINT_FO),
 (7, "fact", "Sort each sentence into Fact or Opinion.", "Fact:A soccer team has eleven players on the field~The Springboks play rugby~A netball team has seven players~The Comrades Marathon runs between Durban and Pietermaritzburg;Opinion:Rugby is more exciting than cricket~Netball is the best sport for girls~Marathon runners are crazy", HINT_FO),
 (8, "fact", "Sort each sentence into Fact or Opinion. Watch for words like best, worst and should.", "Fact:The school has 600 learners~Break starts at 10:00~The library opens at 07:30~The sports field has two goalposts;Opinion:The school is the best in the district~Break is too short~The library should be bigger~Our team is certainly the best", HINT_FO),
 (8, "fact", "Sort each sentence from a news report into Fact or Opinion.", "Fact:The dam is at 40 percent~The town introduced water restrictions~Rain fell on Monday;Opinion:The restrictions are unfair~People waste too much water~The mayor should resign", HINT_FO),
 (8, "fact", "Sort each sentence from an advertisement into Fact or Opinion.", "Fact:The phone has a 6 inch screen~The battery lasts 12 hours~The phone comes in blue;Opinion:It is the best phone ever made~Everyone will love it~It is a bargain at any price", HINT_FO),
 (10, "fact", "Sort each sentence about wetlands into Fact or Opinion.", "Fact:Wetlands filter pollutants from water~Wetlands absorb storm water~Wetlands shelter amphibians;Opinion:Wetlands are the most important ecosystem~Everyone should visit a wetland~Wetlands are beautiful in the morning", HINT_FO),
 (10, "fact", "Sort each sentence about recycling into Fact or Opinion.", "Fact:Recycling reduces landfill waste~Plastic can take hundreds of years to break down~Glass can be melted and reused;Opinion:Recycling is boring~Nobody cares about litter~Plastic bags should be banned tomorrow", HINT_FO),
 (9, "register", "Sort each sentence into Formal or Informal.", "Formal:Good morning, how may I assist you?~I would like to request an extension~Thank you for your prompt reply~Please accept my apologies;Informal:Hey, what is up?~Gonna grab some food~Thanks a bunch~Sorry about that, mate", HINT_FI),
 (9, "register", "Sort each sentence into Formal or Informal.", "Formal:I am writing to enquire about the vacancy~We regret to inform you~Kindly confirm your attendance~I look forward to your response;Informal:Hi! Wanna come over?~See ya later~No worries, it is cool~Cannot wait to hear back", HINT_FI),
 (9, "register", "Sort each word or phrase into Formal or Informal.", "Formal:children~purchase~assist~commence;Informal:kids~grab~chill~awesome", HINT_FI),
 (9, "register", "Sort each phrase into Formal or Informal.", "Formal:Dear Principal~Yours faithfully~I am writing regarding~Learners are required to attend;Informal:Hiya!~Cheers, Thabo~LOL that was funny~OMG", HINT_FI),
 (9, "register", "Sort each sentence into Formal (science report) or Informal (chat).", "Formal:The learners examined the water sample~The results indicate a rise in temperature~It was observed that the plant grew taller;Informal:We checked out the water stuff~It got way hotter~The plant shot up like crazy", HINT_FI),
 (9, "register", "Sort each sentence into Formal or Informal.", "Formal:Please be seated~Excuse me, may I leave the room?~I appreciate your help;Informal:Sit down, guys~Hey, can I go out?~Thanks heaps", HINT_FI),
 (8, "figurative", "Sort each sentence into Literal or Figurative.", "Literal:The dog is sleeping in the garden~She poured water into the glass~The bus leaves at eight~He ate two sandwiches;Figurative:It is raining cats and dogs~He has a heart of gold~The classroom was a zoo~Time flies", HINT_LF),
 (8, "figurative", "Sort each sentence into Literal or Figurative.", "Literal:The river is wide and deep~She bruised her knee when she fell~The baby is crying~Dad is cooking supper;Figurative:My heart skipped a beat~He is as brave as a lion~The wind whispered through the trees~I am so hungry I could eat a horse", HINT_LF),
 (8, "figurative", "Sort each sentence into Literal or Figurative.", "Literal:The tap is dripping~The car is out of petrol~I broke my pencil~We walked to the shop;Figurative:I am over the moon~She was drowning in homework~Her words cut like a knife~He is a night owl", HINT_LF),
 (8, "figurative", "Sort each sentence into Literal or Figurative.", "Literal:Her eyes are blue~The snow melted~He kicked the ball hard~The tea is hot;Figurative:The stars winked at us~Life is a roller coaster~She has a green thumb~Break a leg", HINT_LF),
 (11, "cause", "Sort the sentences from this flood story into Cause and Effect.", "Cause:Heavy rain fell all night~The drain was blocked with plastic~The river burst its banks;Effect:The street was flooded~Learners could not get to school~Cars were stuck in the water", HINT_CS),
 (11, "cause", "Sort the sentences from this drought story into Cause and Effect.", "Cause:Little rain fell for two years~The farmers used too much water~The dam was not repaired;Effect:The dam levels dropped~The crops dried up~The town introduced water restrictions", HINT_CS),
 (11, "cause", "Sort the sentences from this load shedding story into Cause and Effect.", "Cause:The power station could not meet demand~Cables were stolen~A transformer broke down;Effect:The lights went out~The fridge stopped working~Learners studied by candlelight", HINT_CS),
 (5, "grammar", "Sort each word into Noun, Verb or Adjective.", "Noun:river~teacher~elephant;Verb:whisper~build;Adjective:slippery~enormous~gentle", HINT_PS),
 (5, "grammar", "Sort each word into Noun, Verb or Adjective.", "Noun:taxi~mountain~Gogo;Verb:climb~laugh~bake;Adjective:crunchy~tiny", HINT_PS),
]

# (level, title, poem lines, [ (skill, question, correct, wrong1, wrong2, hint) x4 ])
POEMS = [
 (6, "THE TAXI RANK AT DAWN",
  "Before the sun climbs over the hill,\nthe taxi rank is wide awake.\nEngines cough, then hum and purr,\nlike lions stretching on the grass.\nConductors shout the names of towns,\nand sleepy workers stumble on.",
  [("literal", "Where is this poem set?", "At a taxi rank early in the morning", "At a school in winter", "On a farm at night", "Look at the first two lines."),
   ("figurative", "Which phrase is a simile?", "like lions stretching on the grass", "Engines cough", "the taxi rank is wide awake", "A simile uses 'like' or 'as'."),
   ("main", "What is the mood of the poem?", "Busy and lively", "Sad and lonely", "Quiet and peaceful", "Think about the sounds and the shouting."),
   ("literal", "Who shouts the names of towns?", "The conductors", "The lions", "The workers", "Read the fifth line.")]),
 (6, "RAIN ON THE TIN ROOF",
  "Rain taps its fingers on our tin roof,\na drumbeat for the sleepy house.\nThe gutter gurgles, the puddles giggle,\nand Gogo hums along.\nTomorrow the garden will be green,\nbut tonight the rain is music.",
  [("figurative", "Which line gives human actions to something that is not human?", "The puddles giggle", "Gogo hums along", "Tomorrow the garden will be green", "Giggling is something people do."),
   ("literal", "What will happen to the garden tomorrow?", "It will be green", "It will be flooded", "It will be dry", "Read the fifth line."),
   ("inference", "Why does the poet call the rain 'music'?", "Its sound is pleasant, like a tune", "It is played on a radio", "It frightens the family", "Think about 'drumbeat' and 'hums along'."),
   ("literal", "Who hums along?", "Gogo", "The gutter", "The puddles", "Read line four.")]),
 (6, "MY SCHOOL BAG",
  "My bag is a turtle's shell on my back,\nheavy with books and half a pie,\na ruler, a note from Mrs Dube,\nand a sock lost since last July.\nI trudge up the hill in the afternoon sun,\nslow as a turtle, but nearly done.",
  [("figurative", "What is the bag compared to in the first line?", "A turtle's shell", "A pie", "A hill", "Look at the first line."),
   ("vocab", "What does 'trudge' mean?", "Walk slowly and wearily", "Run quickly", "Skip happily", "The bag is heavy and the sun is hot."),
   ("literal", "Which two words rhyme?", "pie and July", "back and sun", "hill and done", "Say the line endings aloud."),
   ("inference", "How does the speaker feel at the end?", "Tired but nearly home", "Angry at the teacher", "Excited about a game", "Look at 'slow' and 'nearly done'.")]),
 (8, "LOAD SHEDDING NIGHT",
  "The lights go out. The fridge falls silent.\nWe light a candle; shadows dance\nacross the wall like gentle ghosts.\nDad tells stories, big and tall,\nand for an hour we do not miss\nthe television at all.",
  [("figurative", "Which phrase is a simile?", "like gentle ghosts", "shadows dance", "The fridge falls silent", "A simile uses 'like' or 'as'."),
   ("literal", "What causes the dark?", "The power going off", "A storm blowing the roof", "The sun setting early", "Read the first line."),
   ("inference", "How does the family feel about the evening?", "They enjoy being together", "They are bored and angry", "They are afraid", "Look at the last three lines."),
   ("vocab", "In line 5, 'miss' means:", "long for", "fail to hit", "skip", "Would they long for the television?")]),
 (8, "THE BAOBAB",
  "Its branches reach like roots toward the sky,\nas if the tree were planted upside down.\nIt has seen elephants come and go,\nand watched a hundred droughts roll by,\nyet still it stores the rain inside its trunk,\npatient, wrinkled, wise and brown.",
  [("inference", "Why does the tree seem to be upside down?", "Its branches look like roots", "It is planted in the sky", "It has fallen over", "Read the first two lines."),
   ("literal", "What does the baobab store inside its trunk?", "Rain", "Elephants", "Roots", "Read line five."),
   ("figurative", "Which words give the tree human qualities?", "patient and wise", "wrinkled and brown", "branches and roots", "People can be patient and wise."),
   ("main", "What is the main idea?", "The baobab is old, patient and survives hard times", "Elephants are afraid of trees", "Droughts happen every year", "Which sentence covers the whole poem?")]),
 (8, "THE HOMEWORK MONSTER",
  "There is a monster on my desk tonight,\nwith ten long pages for its teeth.\nIt growls in fractions, hisses sums,\nand hides my pencil underneath.\nBut I will tame it, one sum at a time,\nand send the monster off to sleep.",
  [("figurative", "What is the 'monster'?", "The homework", "A pet", "The teacher", "What sits on the desk with pages and sums?"),
   ("inference", "What does 'tame it, one sum at a time' mean?", "Finish the work step by step", "Throw the homework away", "Ask a friend to do it", "Taming happens slowly."),
   ("main", "How does the speaker feel at the end?", "Determined", "Terrified", "Bored", "Look at 'But I will tame it'."),
   ("vocab", "Which word means 'to make less wild'?", "tame", "hiss", "growl", "Read line five.")]),
 (8, "WINTER MORNING IN THE BERG",
  "Frost has painted every blade of grass.\nOur breath hangs in the air like smoke.\nThe mountains wear white hats of snow,\nand the river whispers under the ice.",
  [("figurative", "Which line is a simile?", "Our breath hangs in the air like smoke", "Frost has painted every blade of grass", "The mountains wear white hats of snow", "Look for 'like' or 'as'."),
   ("inference", "What does 'Frost has painted every blade of grass' mean?", "Frost has covered the grass in white", "Someone has painted the lawn", "The grass is growing quickly", "Frost is white and sits on grass."),
   ("literal", "Which season is it?", "Winter", "Summer", "Spring", "Look at frost, snow and ice."),
   ("figurative", "What are the 'white hats'?", "Snow on the mountain tops", "Clothes the hikers wear", "Clouds in the valley", "What sits on top of a mountain in winter?")]),
 (10, "GOGO'S HANDS",
  "Gogo's hands are maps of old roads:\nevery line a journey, every scar a story.\nThey stirred the pots that fed the village,\nplanted mealies in the red clay,\nand wiped a hundred tears.\nNow they rest, folded like sleeping birds,\nholding everything we are.",
  [("main", "What is the main idea of the poem?", "Gogo's hands show a lifetime of hard work and love", "Gogo is too old to cook", "Maps are useful for farmers", "What do all the images say about her hands?"),
   ("figurative", "What kind of figurative language is 'Gogo's hands are maps of old roads'?", "Metaphor", "Simile", "Idiom", "It says one thing IS another, with no 'like' or 'as'."),
   ("inference", "What does 'wiped a hundred tears' suggest?", "She comforted many people", "She cleaned many windows", "She cried often", "Whose tears did she wipe?"),
   ("main", "What is the tone of the poem?", "Loving and respectful", "Angry and bitter", "Funny and light", "Notice the last two lines.")]),
 (10, "SOCCER DUST",
  "The ball is a sun in a sky of dust,\nand we are the planets that circle it.\nBare feet drum the dry ground;\na goal is two stones and a dream.\nNobody owns boots,\nbut everybody owns the game.",
  [("figurative", "What is the ball compared to?", "A sun", "A planet", "A stone", "Read the first line."),
   ("inference", "What does 'Nobody owns boots' tell us?", "The players are poor but love the game", "Boots are not allowed", "The players hate football", "The next line begins with 'but'."),
   ("main", "What is the message of the poem?", "Passion matters more than equipment", "Boots make you faster", "Dust is dangerous", "Read the last line again."),
   ("figurative", "What does 'a goal is two stones and a dream' show?", "They use simple things and imagination", "Goals are made of stone", "They have no goalkeeper", "Think about what is real and what is imagined.")]),
 (10, "THE LAST BELL",
  "The last bell rings and the corridor floods,\na river of shoes and shouting and bags.\nFor a moment I stand in the stillness\nof the empty classroom, where chalk dust\ndrifts like slow snow.\nThen I step out into the noise,\ncarrying the quiet inside me.",
  [("figurative", "What is the corridor compared to?", "A river", "Snow", "A classroom", "Read line one and two."),
   ("inference", "What does 'carrying the quiet inside me' suggest?", "The speaker stays calm in the noise", "The speaker is deaf", "The speaker hates noise", "The quiet is not outside but inside."),
   ("main", "Which contrast is important in the poem?", "Noise and stillness", "Day and night", "Hot and cold", "Which two ideas keep appearing?"),
   ("figurative", "The chalk dust 'drifts like slow snow'. This is a:", "Simile", "Metaphor", "Rhyme", "Look for the word 'like'.")]),
 (12, "SUGAR CANE",
  "Green walls rise on either side of the road,\na sea that sways but never reaches shore.\nMen bend with blades, their backs like bows,\nand the sweetness they cut is not for them.\nBehind the mill, smoke writes its slow grey letters,\nand the sky reads what the workers cannot say.",
  [("figurative", "'a sea that sways but never reaches shore' is a metaphor for:", "The cane field", "The ocean", "The road", "What rises like green walls and sways in the wind?"),
   ("evaluation", "What does 'the sweetness they cut is not for them' suggest?", "The workers do not share fairly in the reward", "The workers dislike sugar", "The cane is not sweet", "Who benefits from the cane?"),
   ("figurative", "'their backs like bows' is a:", "Simile", "Personification", "Idiom", "It compares using 'like'."),
   ("main", "What is the poet's attitude to the workers?", "Sympathetic", "Mocking", "Indifferent", "Look at the words used to describe their work.")]),
 (12, "THE LIBRARY",
  "Between the shelves, the world is quiet,\nyet every spine hides a storm.\nI open one, and a desert blows through the room;\nI close it, and the clock ticks back to Tuesday.\nThe librarian stamps the date like a small, soft drum\nand tells me, 'Return it safe.'\nBut I never really return the same.",
  [("inference", "What does 'every spine hides a storm' mean?", "Every book holds exciting ideas and events", "The library is dangerous", "The books are damaged", "A storm is full of energy. What do books contain?"),
   ("main", "What is the poem's central message?", "Reading changes the reader", "Libraries must be silent", "Books should be returned on time", "Read the last line again."),
   ("figurative", "'a desert blows through the room' shows:", "The reader imagines the story so vividly it feels real", "The window is open", "The library is in a desert", "Is a desert really in the room?"),
   ("main", "What is the tone of the poem?", "Admiring and thoughtful", "Angry and bitter", "Bored", "Notice the pleasure in the images.")]),
]

# Graded oral passages for the running record: (id, title, target wpm, text)
PASSAGES = [
 ("fp4", "Gr 1: Sam and Rex", 30, "Sam has a red hat. The hat is on his head. Sam can run and jump. He runs to the big tree. His dog Rex runs too. Sam and Rex sit in the sun."),
 ("fp5", "Gr 3: The Market", 60, "On Saturday, Nandi and her gran went to the market. They bought ripe tomatoes, green beans and a loaf of warm bread. A man was selling little wooden animals. Nandi chose a giraffe with long legs. 'It is for my brother,' she said. Gran smiled and counted out the coins. Then they carried the heavy bags home along the dusty road."),
 ("fp6", "Gr 4: Boulders Beach", 80, "At Boulders Beach near Simon's Town, hundreds of African penguins waddle between the rocks. These small seabirds cannot fly, but they are excellent swimmers. They dive into the cold water to catch fish and squid. On land, the penguins nest in shallow holes in the sand. Visitors must keep a safe distance because the birds can bite. Scientists are worried because the number of penguins is falling each year. Protecting their nesting sites and fishing grounds will help them survive."),
 ("fp7", "Gr 5: The Kite", 100, "When Sipho was nine, his uncle taught him how to build a kite from plastic bags and thin sticks. They worked all afternoon behind the house, tying the frame with string and gluing on a long tail. The first time Sipho launched it, a gust of wind snatched it from his hands and it crashed into a thorn bush. He was ready to give up, but his uncle laughed and said that every flyer falls first. Sipho patched the hole, ran across the field, and watched his kite lift higher than the school roof. That evening, the whole street looked up and cheered."),
 ("fp8", "Gr 6: Why Bees Matter", 115, "Bees do far more than make honey. As they move from flower to flower collecting nectar, they carry pollen that helps plants produce fruit and seeds. Many of the foods we enjoy, such as apples, pumpkins and almonds, depend on this process. In recent years, however, beekeepers across the world have reported alarming losses. Scientists blame pesticides, disease and the loss of wild flowers. Some farmers now plant strips of indigenous flowers beside their fields to feed the bees. Ordinary families can help too, by growing flowering plants in pots or gardens and avoiding poisonous sprays. These small steps cost little, yet together they could protect an insect that feeds us all."),
 ("fp9", "Gr 7: The Library on Wheels", 130, "In many rural areas, the nearest library is hours away, and books are expensive. To solve this problem, a group of volunteers converted an old minibus into a mobile library. Every Thursday it travels along gravel roads, stopping at village schools, clinics and shady trees where children are waiting. Learners may borrow up to three books at a time, and a teacher reads aloud to the youngest ones. Although the bus has broken down twice, the volunteers refuse to give up. 'A book can change the direction of a life,' says the driver, who first learned to read at the age of twelve. Last year, the project lent more than four thousand books, and several learners improved their marks significantly."),
]


# ------------------------------------------------------------------ BUILD ITEM LISTS
def build_items():
    items = []
    for i, (lv, pr, ans, hint) in enumerate(MATCH, 1):
        items.append({"id": "p3m%02d" % i, "level": lv, "type": "match", "prompt": pr, "answer": ans, "hint": hint, "skill": "pairs"})
    for i, (lv, sk, pr, ans, hint) in enumerate(SORT, 1):
        items.append({"id": "p3s%02d" % i, "level": lv, "type": "sort", "prompt": pr, "answer": ans, "hint": hint, "skill": "sorting"})
    for pi, (lv, title, poem, qs) in enumerate(POEMS, 1):
        for qi, (sk, q, ok, w1, w2, hint) in enumerate(qs, 1):
            items.append({"id": "p3p%02d%d" % (pi, qi), "level": lv, "type": "choice", "passage": title + "\n\n" + poem,
                          "prompt": q, "answer": ok, "choices": [ok, w1, w2], "hint": hint, "skill": sk})
    return items


def validate(items):
    bad = []
    for it in items:
        if it["type"] in ("match", "sort"):
            txt = it["prompt"] + it["answer"] + it["hint"]
            if "|" in txt:
                bad.append(it["id"] + ": pipe character")
            if it["type"] == "match":
                parts = [p.split(">", 1) for p in it["answer"].split(";")]
                rights = [p[1] for p in parts]
                lefts = [p[0] for p in parts]
                if not 4 <= len(parts) <= 5: bad.append(it["id"] + ": match needs 4-5 pairs")
                if len(set(rights)) != len(rights) or len(set(lefts)) != len(lefts): bad.append(it["id"] + ": duplicate side")
            else:
                buckets = [b.split(":", 1) for b in it["answer"].split(";")]
                n = sum(len(b[1].split("~")) for b in buckets)
                if not 2 <= len(buckets) <= 3 or not 6 <= n <= 8: bad.append(it["id"] + ": sort needs 2-3 buckets, 6-8 items (has %d)" % n)
        else:
            if len(set(it["choices"])) != 3: bad.append(it["id"] + ": choices not unique")
            if any(c in w for w in it["choices"][1:] for c in ";~|"): bad.append(it["id"] + ": a wrong option contains ; ~ or |")
    return bad


# ------------------------------------------------------------------ JAVASCRIPT BLOCKS
JS_RR_COMMON = r'''
// ===== Phase 3.1 running-record helpers (shared) =====
const MC = { S: ["Substitution", "#fda4af"], O: ["Omission", "#fde68a"], I: ["Insertion", "#bae6fd"], SC: ["Self-corrected", "#a7f3d0"] };
const rrEsc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const rrWords = t => t.split(" ");
const RR_RET = ["0 Did not retell", "1 A few details", "2 Some details", "3 Most details, in order", "4 Full retell with own ideas"];
const RR_EXP = ["1 Word by word", "2 Two- or three-word phrases", "3 Some phrasing and expression", "4 Smooth, phrased, with expression"];
function rrWordsHtml(t, m, pick, last, idp) {
    return rrWords(t).map((w, i) => {
        const c = m[i]; let st = c ? "background:" + MC[c][1] + ";" : "";
        if (c === "O") st += "text-decoration:line-through;";
        if (c === "I") st += "border-bottom:3px solid #0284c7;";
        if (pick === i) st += "outline:3px solid #7c3aed;";
        if (last >= 0 && i > last) st += "opacity:.3;";
        return `<button type="button" id="${idp}${i}" onclick="flTap(${i})" style="${st}" class="px-1 rounded-lg">${rrEsc(w)}${c ? `<sup style="font-size:9px;font-weight:900">${c}</sup>` : ""}</button>`;
    }).join(" ");
}
function rrPickHtml(t, pick) {
    if (pick < 0) return "";
    const b = "border:2px solid #94a3b8;border-radius:12px;padding:2px 10px;font-size:12px;font-weight:800;margin:2px;";
    return `<span style="font-size:12px;font-weight:700">"${rrEsc(rrWords(t)[pick].replace(/[^A-Za-z']/g, ""))}" was:</span> ` +
        Object.entries(MC).map(([k, v]) => `<button type="button" onclick="flSet('${k}')" style="${b}background:${v[1]}">${v[0]}${k === "I" ? " (extra word after this one)" : ""}</button>`).join("") +
        `<button type="button" onclick="flSet('')" style="${b}">Clear</button>`;
}
function rrScore(text, tg, m, last, secs, t, pid) {
    const ws = rrWords(text), att = last + 1, mc = { S: 0, O: 0, I: 0, SC: 0 }, mis = [];
    Object.keys(m).map(Number).filter(i => i <= last).sort((a, b) => a - b).forEach(i => { mc[m[i]]++; mis.push({ w: ws[i].replace(/[^A-Za-z']/g, ""), c: m[i] }); });
    const err = mc.S + mc.O + mc.I, ok = Math.max(0, att - err), wcpm = Math.round(ok / (secs / 60)), acc = att ? Math.round(ok / att * 100) : 0, r = wcpm / tg;
    return { d: new Date().toISOString().slice(0, 10), pid, t, wcpm, acc, secs: Math.round(secs), err, att,
        band: r >= 1 ? "Meets target" : r >= .75 ? "Approaching target" : "Needs support", mc, mis,
        rr: err ? "1:" + Math.round(att / err) : "no errors", sc: mc.SC ? "1:" + Math.round((err + mc.SC) / mc.SC) : "-",
        lvl: acc >= 95 ? "Independent" : acc >= 90 ? "Instructional" : "Frustration" };
}
function rrSummary(f) {
    return `<div style="font-weight:900;font-size:17px">${f.wcpm} words correct per minute &middot; ${f.acc}% accuracy (${f.lvl} level) &middot; <span style="color:#b45309">${f.band}</span></div>
    <div style="font-size:12px;font-weight:700;margin-top:4px">Errors ${f.err} (substitutions ${f.mc.S}, omissions ${f.mc.O}, insertions ${f.mc.I}) &middot; self-corrections ${f.mc.SC} &middot; error rate ${f.rr} &middot; self-correction rate ${f.sc}</div>
    <div style="font-size:12px;font-weight:700;margin-top:2px">Miscues: ${f.mis.map(x => rrEsc(x.w) + " (" + x.c + ")").join(", ") || "none"}</div>`;
}
function rrFormHtml(f) {
    const o = (a, id) => `<select id="${id}" style="border:2px solid #94a3b8;border-radius:12px;padding:4px 8px;font-weight:700;font-size:13px;background:#fff">${a.map((x, i) => `<option value="${parseInt(x)}"${i === 2 ? " selected" : ""}>${x}</option>`).join("")}</select>`;
    return `<div style="border:2px solid #6ee7b7;background:#ecfdf5;border-radius:16px;padding:12px;margin-top:12px">${rrSummary(f)}
    <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px;font-size:12px;font-weight:800">Retell ${o(RR_RET, "rr-ret")} Expression ${o(RR_EXP, "rr-exp")}
    <input id="rr-note" maxlength="200" placeholder="Note (optional)" style="border:2px solid #cbd5e1;border-radius:12px;padding:4px 8px;font-size:13px;background:#fff;min-width:180px">
    <button type="button" onclick="flSave()" style="background:#10b981;color:#fff;border-radius:12px;padding:6px 16px;font-weight:900">Save record</button></div></div>`;
}
function rrReadForm(f) {
    f.retell = +document.getElementById("rr-ret").value; f.expr = +document.getElementById("rr-exp").value;
    const n = document.getElementById("rr-note").value.trim(); if (n) f.note = n.slice(0, 200);
    return f;
}
function rrSavedHtml(f) {
    return `<div style="border:2px solid #6ee7b7;background:#ecfdf5;border-radius:16px;padding:12px;margin-top:12px">${rrSummary(f)}<div style="font-size:12px;font-weight:700;margin-top:2px">Retell ${f.retell}/4 &middot; Expression ${f.expr}/4${f.note ? " &middot; " + rrEsc(f.note) : ""}</div></div>`;
}
function rrHistHtml(list) {
    if (!list.length) return "No fluency records yet for this learner.";
    return `<table class="w-full text-left"><thead style="font-size:10px;text-transform:uppercase;color:#94a3b8"><tr><th>Date</th><th>Passage</th><th>WCPM</th><th>Acc</th><th>S/O/I/SC</th><th>Retell</th><th>Expr</th><th>Band</th></tr></thead><tbody>${list.map(x => `<tr style="border-top:1px solid #e2e8f0"><td>${x.d}</td><td>${rrEsc(x.t)}</td><td><b>${x.wcpm}</b></td><td>${x.acc}%</td><td>${x.mc ? x.mc.S + "/" + x.mc.O + "/" + x.mc.I + "/" + x.mc.SC : x.err}</td><td>${x.retell ?? "-"}</td><td>${x.expr ?? "-"}</td><td>${x.band}</td></tr>`).join("")}</tbody></table>`;
}
function rrGuideHtml() {
    const r = (c, n, d) => `<tr style="border-top:1px solid #e2e8f0;vertical-align:top"><td style="padding:4px 8px 4px 0;font-weight:900;white-space:nowrap"><span style="background:${MC[c][1]};padding:0 6px;border-radius:6px">${c}</span> ${n}</td><td style="padding:4px 0">${d}</td></tr>`;
    return `<table style="font-size:13px;width:100%">${r("S", "Substitution", "The learner says a different word (reads <i>house</i> for <i>home</i>). Tap the word, choose Substitution. Counts as an error.")}
    ${r("O", "Omission", "The learner skips a word. Counts as an error.")}
    ${r("I", "Insertion", "The learner adds a word that is not there. Tap the word <b>before</b> the extra word. Counts as an error.")}
    ${r("SC", "Self-corrected", "The learner makes a mistake and fixes it without help. <b>Not</b> an error: it shows the learner is monitoring meaning.")}</table>
    <p style="font-size:13px;margin:8px 0"><b>Not counted:</b> repetitions, hesitations and a proper name misread more than once (count it once). If you have to tell a word, mark it Omission.</p>
    <p style="font-size:13px;margin:8px 0"><b>Scoring.</b> Words correct = words attempted &minus; (S + O + I). WCPM = words correct &divide; minutes. Error rate 1:n = words attempted &divide; errors. Self-correction rate 1:n = (errors + SC) &divide; SC.</p>
    <p style="font-size:13px;margin:8px 0"><b>Accuracy levels.</b> 95% or more: independent. 90 to 94%: instructional (best for guided reading). Below 90%: too hard.</p>
    <p style="font-size:13px;margin:8px 0"><b>Retell (0 to 4):</b> 0 none, 1 a few details, 2 some details, 3 most details in order, 4 full retell with own ideas. <b>Expression (1 to 4):</b> 1 word by word, 2 short phrases, 3 some phrasing, 4 smooth and expressive.</p>
    <p style="font-size:12px;color:#64748b;margin:8px 0">Patterns to look for: substitutions that keep the meaning (good), substitutions that only look similar (over-relying on letters), many omissions (rushing or losing the line), many self-corrections (healthy monitoring).</p>`;
}
'''

JS_TEACHER = r'''
/* PHASE3-APPLIED */
''' + JS_RR_COMMON + r'''
FP.push(...@@PASSAGES_T@@);
function flPaint() {
    const P = FP[FL.sel], a = document.getElementById("fl-pass"), b = document.getElementById("fl-pick");
    if (a) a.innerHTML = rrWordsHtml(P.x, FL.m, FL.pick, FL.last, "fw-");
    if (b) b.innerHTML = FL.run ? rrPickHtml(P.x, FL.pick) : "";
}
function flReset() { clearInterval(FL.tm); FL = { run: 0, wait: 0, m: {}, pick: -1, t0: 0, t1: 0, last: -1, tm: null, sel: FL.sel, who: FL.who, msg: "", res: "", fin: null }; render(); }
function flStart() {
    if (FL.run || !FL.who) return;
    FL.m = {}; FL.pick = -1; FL.fin = null; FL.last = -1; FL.res = ""; FL.run = 1; FL.wait = 0; FL.t0 = Date.now();
    FL.msg = "Reading... tap a misread word, then choose the miscue type."; render();
    FL.tm = setInterval(() => { const e = document.getElementById("fl-t"); if (e) e.textContent = ((Date.now() - FL.t0) / 1000).toFixed(1) + "s"; }, 100);
}
function flSet(c) { if (FL.pick < 0) return; if (c) FL.m[FL.pick] = c; else delete FL.m[FL.pick]; FL.pick = -1; flPaint(); }
function flTap(i) {
    if (FL.run) { FL.pick = FL.pick === i ? -1 : i; flPaint(); }
    else if (FL.wait) { FL.wait = 0; FL.last = i; flFinish(); }
}
function flFinish() {
    const P = FP[FL.sel], secs = Math.max(1, (FL.t1 - FL.t0) / 1000);
    FL.fin = rrScore(P.x, P.tg, FL.m, FL.last, secs, P.t, P.id);
    FL.msg = "Score the retell and expression, then save."; render();
}
async function flSave() {
    const f = FL.fin; if (!f) return; rrReadForm(f);
    try { await api("POST", "/api/fluency", { id: FL.who, rec: f }); FL.res = rrSavedHtml(f); FL.fin = null; FL.msg = "Saved to the learner's record."; await refresh(); }
    catch (e) { FL.msg = "Could not save: " + (e.error || "server unreachable"); render(); }
}
function flGuide() { modal(`<h3 class="font-black text-lg mb-2">Running record: miscue guide</h3>${rrGuideHtml()}<button class="${btn}bg-white border-slate-300 mt-3" onclick="closeModal()">Close</button>`); }
function vFlu() {
    if (!SERVER) return srvOnly("Fluency check");
    if (!FL.m) FL.m = {}; if (FL.pick === undefined) FL.pick = -1;
    const p = pool(); if (!p.some(l => l.id === FL.who)) FL.who = p[0] ? p[0].id : "";
    const P = FP[FL.sel], L = S.learners.find(l => l.id === FL.who), h = ((L && L.fluency) || []).slice(-6).reverse();
    return panel("Oral reading fluency and running record (teacher-led)", `<p class="text-sm mb-2">The learner reads aloud. Press <b>Start</b>. Tap a misread word and choose the miscue type (substitution, omission, insertion, self-corrected). Press <b>Stop</b>, tap the last word read, then score the retell and expression and save.</p>
 <div class="flex flex-wrap gap-2 items-center mb-3 text-xs font-bold"><select class="${inp}" onchange="FL.who=this.value;render()">${p.map(l => `<option value="${l.id}" ${l.id === FL.who ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select><select class="${inp}" onchange="FL.sel=+this.value;flReset()">${FP.map((x, i) => `<option value="${i}" ${i === FL.sel ? "selected" : ""}>${x.t}</option>`).join("")}</select>
 <button class="${btn}bg-emerald-500 text-white border-emerald-600" onclick="flStart()">Start</button><button class="${btn}bg-rose-500 text-white border-rose-600" onclick="flStop()">Stop</button><button class="${btn}bg-white border-slate-300" onclick="flReset()">Reset</button><button class="${btn}bg-indigo-100 border-indigo-300" onclick="flGuide()">Miscue guide</button><span id="fl-t" class="text-xl font-black tabular-nums">0.0s</span><span class="text-purple-700">${FL.msg || "Ready"}</span></div>
 <div id="fl-pick" class="mb-2 min-h-[28px]">${FL.run ? rrPickHtml(P.x, FL.pick) : ""}</div>
 <div id="fl-pass" class="bg-sky-50 rounded-2xl border-2 border-sky-200 p-4 text-xl leading-10 font-semibold">${rrWordsHtml(P.x, FL.m, FL.pick, FL.last, "fw-")}</div>${FL.fin ? rrFormHtml(FL.fin) : FL.res}
 <h3 class="font-bold text-sm mt-4 mb-1">Recent records${L ? ": " + esc(L.name) : ""}</h3><div class="text-xs">${rrHistHtml(h)}</div>`);
}
'''

JS_INDEX_DATA = r'''
        // ===== Phase 3 content (match, sort, poetry) =====
        const PHASE3 = @@PHASE3@@;
        DEFAULT_ACTIVITIES.push(...PHASE3);
        function mergeP3() {
            try {
                if (localStorage.getItem("caps_rq_p3_v1")) return;
                const have = new Set(activities.map(a => a.id));
                PHASE3.forEach(d => { if (!have.has(d.id)) activities.push(JSON.parse(JSON.stringify(d))); });
                saveActivities(); localStorage.setItem("caps_rq_p3_v1", "1");
            } catch (e) {}
        }
'''

JS_INDEX = r'''
/* PHASE3-APPLIED */
// ===== Phase 3.2 / 3.3: matching pairs and word sorts =====
function pairsOf(it) {
    if (it.type === "match") return it.answer.split(";").map(p => { const k = p.indexOf(">"); return { l: p.slice(0, k).trim(), r: p.slice(k + 1).trim() }; });
    return it.answer.split(";").flatMap(b => { const k = b.indexOf(":"), r = b.slice(0, k).trim(); return b.slice(k + 1).split("~").map(x => ({ l: x.trim(), r })); });
}
function fmtPair(it) {
    return it.type === "match" ? pairsOf(it).map(p => p.l + " = " + p.r).join("; ") : it.answer.split(";").map(b => b.replace(":", ": ").replace(/~/g, ", ")).join(" | ");
}
const pairShuf = a => a.slice().sort(() => Math.random() - 0.5);
function setupPairArea(item) {
    const area = document.getElementById("interaction-pair-area"), on = item.type === "match" || item.type === "sort";
    area.classList.toggle("hidden", !on); if (!on) return;
    const P = pairsOf(item), sort = item.type === "sort", tg = [...new Set(P.map(p => p.r))];
    state.pair = { sort, targets: sort ? tg : pairShuf(tg), sel: null,
        items: pairShuf(P.map((p, i) => ({ id: i, text: p.l, want: p.r, at: null, lock: false, bad: false }))) };
    document.getElementById("pair-help").textContent = sort
        ? "Tap an item, then tap the group it belongs to. Tap a placed item to take it back."
        : "Tap a piece at the top, then tap its match below. Tap a placed piece to take it back.";
    renderPair();
}
function renderPair() {
    const o = state.pair, pool = document.getElementById("pair-pool"), box = document.getElementById("pair-targets");
    const chip = (it, fn) => `<button type="button" onclick="${fn}" class="letter-tile px-3 py-2 rounded-2xl font-display font-bold text-base text-slate-900 cursor-pointer ${it.bad ? "tile-wrong" : ""}" style="${o.sel === it.id ? "outline:4px solid #0ea5e9;transform:translateY(-3px);" : ""}">${escapeHtml(it.text)}${it.lock ? " (fixed)" : ""}</button>`;
    const free = o.items.filter(i => i.at === null);
    pool.innerHTML = free.length ? free.map(i => chip(i, `pairSel(${i.id})`)).join("") : '<span class="text-amber-700/80 font-bold text-sm">All pieces placed. Press Check Answer.</span>';
    box.innerHTML = o.targets.map((t, ti) => `<div onclick="pairPut(${ti})" style="border:3px dashed #f59e0b;background:rgba(254,243,199,.8);border-radius:1rem;padding:.5rem;min-height:72px;cursor:pointer">
        <div class="font-display font-extrabold text-sm text-amber-900 mb-1 text-center">${escapeHtml(t)}</div>
        <div class="flex flex-wrap gap-1.5 justify-center">${o.items.filter(i => i.at === ti).map(i => chip(i, `event.stopPropagation();pairBack(${i.id})`)).join("")}</div></div>`).join("");
}
function pairSel(id) { if (state.isSolved) return; state.pair.sel = state.pair.sel === id ? null : id; playTone("pop"); renderPair(); }
function pairPut(ti) {
    if (state.isSolved) return; const o = state.pair; if (o.sel === null) return;
    const it = o.items.find(i => i.id === o.sel);
    if (!o.sort) { const occ = o.items.find(i => i.at === ti && i !== it); if (occ) { if (occ.lock) return; occ.at = null; occ.bad = false; } }
    it.at = ti; it.bad = false; o.sel = null; playTone("pop"); renderPair();
}
function pairBack(id) { if (state.isSolved) return; const it = state.pair.items.find(i => i.id === id); if (!it || it.lock) return; it.at = null; it.bad = false; playTone("remove"); renderPair(); }
function clearPair() { if (state.isSolved) return; state.pair.items.forEach(i => { if (!i.lock) { i.at = null; i.bad = false; } }); state.pair.sel = null; renderPair(); }
function submitPair() {
    if (state.isSolved) return;
    const o = state.pair, f = document.getElementById("feedback-message");
    if (o.items.some(i => i.at === null)) { f.textContent = "Place every piece first."; f.className = "h-6 mt-2.5 text-sm font-extrabold text-rose-600 text-center"; return; }
    o.items.forEach(i => i.bad = o.targets[i.at] !== i.want);
    const bad = o.items.filter(i => i.bad).length;
    if (!bad) { completeCurrentTask(); return; }
    state.mistakes++; playTone("wrong"); renderPair();
    f.textContent = `${o.items.length - bad} of ${o.items.length} are right. The red pieces need to move.`;
    f.className = "h-6 mt-2.5 text-sm font-extrabold text-rose-600 text-center";
    if (state.mistakes >= 2) revealScaffoldHint(true);
}
function pairHint() {
    const o = state.pair, it = o.items.find(i => !i.lock && (i.at === null || o.targets[i.at] !== i.want));
    if (!it) return "Tier 2 \u2022 Every piece is already in the right place. Press Check Answer.";
    const ti = o.targets.indexOf(it.want);
    if (!o.sort) { const occ = o.items.find(i => i.at === ti && i !== it); if (occ && !occ.lock) occ.at = null; }
    it.at = ti; it.lock = true; it.bad = false; o.sel = null; renderPair();
    return `Tier 2 \u2022 One piece is placed for you and locked: "${it.text}" goes with "${it.want}".`;
}

// Formal assessments: server sends it.left (shuffled) and it.targets; answer = "left>target;left>target"
function asPairHtml(it) {
    AS.pr = AS.pr || {}; const cur = AS.pr[it.id] || [];
    return `<p class="text-xs font-bold text-slate-500 mb-2">Choose the right ${it.type === "sort" ? "group" : "match"} for each item.</p>` +
        it.left.map((l, k) => `<div class="flex items-center gap-2 mb-2"><span class="font-bold flex-1">${escapeHtml(l)}</span><select onchange="asPairSet('${it.id}',${k},this.value)" class="border-4 border-sky-300 rounded-2xl p-2 font-bold"><option value="">Choose...</option>${it.targets.map(t => `<option ${cur[k] === t ? "selected" : ""}>${escapeHtml(t)}</option>`).join("")}</select></div>`).join("");
}
function asPairSet(id, k, v) {
    AS.pr = AS.pr || {}; const it = AS.items.find(x => x.id === id), a = AS.pr[id] = AS.pr[id] || [];
    a[k] = v; AS.ans[id] = it.left.map((l, j) => l + ">" + (a[j] || "")).join(";");
}
''' + JS_RR_COMMON + r'''
// ===== Phase 3.1 running record: local fluency screen =====
FLUENCY_PASSAGES.push(...@@PASSAGES_L@@);
const flCur = () => FLUENCY_PASSAGES[+document.getElementById("fl-pass").value];
function flPaint() {
    const P = flCur();
    document.getElementById("fl-passage").innerHTML = rrWordsHtml(P.text, FL.m, FL.pick, FL.last, "flw-");
    document.getElementById("fl-pick").innerHTML = FL.running ? rrPickHtml(P.text, FL.pick) : "";
}
function renderFluencyView() {
    clearInterval(FL.timer);
    FL = { running: false, awaitLast: false, errs: new Set(), m: {}, pick: -1, start: 0, stopAt: 0, last: -1, timer: null, fin: null };
    const sel = document.getElementById("fl-pass");
    if (!sel.options.length) sel.innerHTML = FLUENCY_PASSAGES.map((p, i) => `<option value="${i}">${p.title}</option>`).join("");
    document.getElementById("fl-learner").textContent = `${getActiveLearner().name} (${getActiveLearner().grade})`;
    document.getElementById("fl-timer").textContent = "0.0s";
    document.getElementById("fl-status").textContent = "Ready: press Start when the learner begins reading.";
    document.getElementById("fl-result").classList.add("hidden");
    flPaint(); renderFlHistory();
}
function flStart() {
    if (FL.running) return;
    FL.m = {}; FL.pick = -1; FL.last = -1; FL.fin = null; FL.awaitLast = false; FL.running = true; FL.start = Date.now();
    document.getElementById("fl-result").classList.add("hidden");
    document.getElementById("fl-status").textContent = "Reading... tap a misread word, then choose the miscue type.";
    flPaint();
    FL.timer = setInterval(() => { document.getElementById("fl-timer").textContent = ((Date.now() - FL.start) / 1000).toFixed(1) + "s"; }, 100);
}
function flSet(c) { if (FL.pick < 0) return; if (c) FL.m[FL.pick] = c; else delete FL.m[FL.pick]; FL.pick = -1; flPaint(); }
function flTap(i) {
    if (FL.running) { FL.pick = FL.pick === i ? -1 : i; flPaint(); }
    else if (FL.awaitLast) { FL.awaitLast = false; FL.last = i; flFinish(); }
}
function flFinish() {
    const P = flCur(), secs = Math.max(1, (FL.stopAt - FL.start) / 1000);
    FL.fin = rrScore(P.text, P.target, FL.m, FL.last, secs, P.title, P.id);
    flPaint();
    const r = document.getElementById("fl-result"); r.innerHTML = rrFormHtml(FL.fin); r.classList.remove("hidden");
    document.getElementById("fl-status").textContent = "Score the retell and expression, then save.";
}
function flSave() {
    const f = FL.fin; if (!f) return; rrReadForm(f);
    const L = getActiveLearner(); (L.fluency = L.fluency || []).push(f); saveLearners();
    document.getElementById("fl-result").innerHTML = rrSavedHtml(f); FL.fin = null;
    document.getElementById("fl-status").textContent = "Saved to learner record."; renderFlHistory();
}
function flGuide() {
    document.getElementById("cell-modal-title").textContent = "Running record: miscue guide";
    document.getElementById("cell-modal-body").innerHTML = rrGuideHtml();
    document.getElementById("cell-modal").classList.remove("hidden");
}
function renderFlHistory() { document.getElementById("fl-history").innerHTML = rrHistHtml((getActiveLearner().fluency || []).slice(-6).reverse()); }
'''

PAIR_HTML = '''<!-- INTERACTION MODE E: MATCHING PAIRS AND SORTING -->
            <div id="interaction-pair-area" class="hidden w-full max-w-3xl flex flex-col items-center">
                <p id="pair-help" class="text-xs font-extrabold text-slate-500 mb-2 text-center"></p>
                <div id="pair-pool" class="w-full flex flex-wrap items-center justify-center gap-2.5 min-h-[68px] p-3 rounded-3xl bg-amber-50/90 border-2 border-amber-200 mb-3"></div>
                <div id="pair-targets" class="w-full mb-3" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px"></div>
                <div class="flex flex-wrap items-center justify-center gap-2.5">
                    <button onclick="clearPair()" class="btn-chunky px-4 py-2.5 rounded-2xl bg-slate-200 hover:bg-slate-300 text-slate-700 font-display font-bold text-sm shadow-[0_3px_0_#94A3B8]"><i class="fa-solid fa-rotate-left mr-1"></i> Clear</button>
                    <button onclick="submitPair()" class="btn-chunky px-7 py-2.5 rounded-2xl bg-gradient-to-b from-emerald-400 to-emerald-600 text-white font-display font-bold text-base shadow-[0_4px_0_#047857]"><i class="fa-solid fa-check-circle mr-1"></i> Check Answer</button>
                </div>
            </div>
            <!-- INTERACTION MODE B: COMPREHENSION CHOICE -->'''

SKILLS_NEW = 'pairs: "Matching pairs", sorting: "Sorting", figurative: "Figurative language", poetry: "Poetry"'

SRV_PAIRS = '''def pairs_of(it):  # PHASE3
    # match: "left>right;left>right"   sort: "Bucket:item~item;Bucket:item~item"  ->  [(item, target), ...]
    out = []
    if it["type"] == "match":
        for x in it["answer"].split(";"):
            l, _, r = x.partition(">")
            if l.strip() and r.strip(): out.append((l.strip(), r.strip()))
    else:
        for b in it["answer"].split(";"):
            n, _, rest = b.partition(":")
            out += [(x.strip(), n.strip()) for x in rest.split("~") if x.strip() and n.strip()]
    return out

def mark(it, r):'''

SRV_MARK = '''return max(0.0, (right - bad) / max(1, len(fx)))
    if t in ("match", "sort"):  # PHASE3: partial credit per correct pair
        want = dict(pairs_of(it)); got = {}
        for x in r.split(";"):
            l, _, rt = x.partition(">"); got[l.strip()] = rt.strip()
        return sum(1 for l, rt in want.items() if got.get(l) == rt) / max(1, len(want))'''

SRV_ASSESS = '''if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech
                if it["type"] in ("match", "sort"):  # PHASE3: shuffled pieces only, never the answer
                    pr = pairs_of(it); o["left"] = [l for l, _ in pr]; rnd.shuffle(o["left"])
                    o["targets"] = list(dict.fromkeys(r for _, r in pr))
                    if it["type"] == "match": rnd.shuffle(o["targets"])'''

SRV_FLU_FN = '''def fluency_extras(r):  # PHASE3: running-record fields from the teacher dashboard; malformed parts are skipped
    x = {}
    try:
        mc = r.get("mc")
        if isinstance(mc, dict): x["mc"] = {k: max(0, min(500, int(mc.get(k, 0)))) for k in ("S", "O", "I", "SC")}
        mis = r.get("mis")
        if isinstance(mis, list): x["mis"] = [{"w": str(m.get("w", ""))[:30], "c": m["c"]} for m in mis[:60] if isinstance(m, dict) and m.get("c") in ("S", "O", "I", "SC")]
        for k, lo, hi in (("retell", 0, 4), ("expr", 1, 4)):
            if k in r: x[k] = max(lo, min(hi, int(r[k])))
        for k in ("rr", "sc", "lvl"):
            if k in r: x[k] = str(r[k])[:20]
        if r.get("note"): x["note"] = str(r["note"])[:200]
    except (ValueError, TypeError, AttributeError): pass
    return x

def tid(h):'''




# ------------------------------------------------------------------ PATCHING
def rep(src, old, new, label):
    n = src.count(old)
    if n != 1:
        raise SystemExit("[%s] expected exactly 1 match, found %d. This file differs from the version the patch was written for. Nothing was changed." % (label, n))
    return src.replace(old, new)


def inject_before_last_script_end(src, block):
    i = src.rfind("</script>")
    if i < 0:
        raise SystemExit("No </script> found")
    return src[:i] + block + "\n" + src[i:]


def patch_index(src, items):
    if MARK in src:
        return None
    s = src
    s = rep(s, "<!-- INTERACTION MODE B: COMPREHENSION CHOICE -->", PAIR_HTML, "index: pair area html")
    s = rep(s, "setupTextArea(item); setupOrderArea(item);", "setupTextArea(item); setupOrderArea(item); setupPairArea(item);", "index: setup call")
    s = rep(s, '} else if (item.type === "order") {', '} else if (item.type === "order" || item.type === "match" || item.type === "sort") {', "index: hide tiles/choice")
    s = rep(s, '} else if (it.type === "order") {', '} else if (it.type === "match" || it.type === "sort") {\n                    txt = pairHint();\n                } else if (it.type === "order") {', "index: hint tier 2")
    s = rep(s, 'const fmtAns = x => x.type === "proof" ?', 'const fmtAns = x => (x.type === "match" || x.type === "sort") ? fmtPair(x) : x.type === "proof" ?', "index: fmtAns")
    s = rep(s, 'passageBox.textContent = item.passage; passageBox.classList.add("whitespace-pre-line");',
            'passageBox.textContent = item.passage; passageBox.classList.add("whitespace-pre-line"); passageBox.style.whiteSpace = "pre-line";', "index: passage line breaks")
    s = rep(s, "loadData(); mergeNewDefaults();", "loadData(); mergeNewDefaults(); mergeP3();", "index: merge call")
    s = rep(s, "DEFAULT_ACTIVITIES.push(...EXTRA_ACTIVITIES);",
            "DEFAULT_ACTIVITIES.push(...EXTRA_ACTIVITIES);\n" + JS_INDEX_DATA.replace("@@PHASE3@@", json.dumps(items, ensure_ascii=True)), "index: content")
    s = rep(s, '<option value="proof">Proofread (answer = wrong&gt;right;wrong&gt;right)</option>',
            '<option value="proof">Proofread (answer = wrong&gt;right;wrong&gt;right)</option>\n                        <option value="match">Matching pairs (answer = left&gt;right;left&gt;right)</option>\n                        <option value="sort">Word sort (answer = Bucket:item~item;Bucket:item~item)</option>', "index: bank form options")
    s = rep(s, '/^p/i.test(ty || "") ? "proof" : "tiles"',
            '/^p/i.test(ty || "") ? "proof" : /^m/i.test(ty || "") ? "match" : /^s/i.test(ty || "") ? "sort" : /^o/i.test(ty || "") ? "order" : "tiles"', "index: bulk type")
    s = rep(s, "if (passage) e.passage = passage;", 'if (passage) e.passage = passage.replace(/\\\\n/g, "\\n");', "index: bulk passage newline")
    s = rep(s, 'register: "Register" };', 'register: "Register", ' + SKILLS_NEW + ' };', "index: skill labels")
    s = rep(s, 'else if (it.type === "order") h += asOrderHtml(it);', 'else if (it.type === "order") h += asOrderHtml(it);\n            else if (it.type === "match" || it.type === "sort") h += asPairHtml(it);', "index: assessment render")
    s = rep(s, '<div id="fl-passage" class="bg-sky-50 rounded-2xl border-2 border-sky-200 p-4 text-xl leading-10 font-semibold mb-4"></div>',
            '<div id="fl-pick" class="mb-2 min-h-[28px]"></div>\n            <div id="fl-passage" class="bg-sky-50 rounded-2xl border-2 border-sky-200 p-4 text-xl leading-10 font-semibold mb-4"></div>', "index: fluency pick row")
    s = rep(s, '<button onclick="renderFluencyView()" class="btn-chunky px-4 py-2 rounded-xl bg-slate-200 text-slate-700 font-display font-bold text-sm">Reset</button>',
            '<button onclick="renderFluencyView()" class="btn-chunky px-4 py-2 rounded-xl bg-slate-200 text-slate-700 font-display font-bold text-sm">Reset</button>\n                <button onclick="flGuide()" class="btn-chunky px-4 py-2 rounded-xl bg-indigo-100 text-indigo-800 font-display font-bold text-sm">Miscue guide</button>', "index: guide button")
    pl = [{"id": i, "title": t, "target": tg, "text": x} for i, t, tg, x in PASSAGES]
    s = inject_before_last_script_end(s, JS_INDEX.replace("@@PASSAGES_L@@", json.dumps(pl, ensure_ascii=True)))
    return s


def patch_teacher(src):
    if MARK in src:
        return None
    s = src
    s = rep(s, "ty:{tiles:1,choice:1,dictation:0,proof:0}", "ty:{tiles:1,choice:1,dictation:0,proof:0,order:0,match:0,sort:0}", "teacher: builder defaults (match and sort unticked)")
    s = rep(s, 'const ATYPES=["tiles","choice","dictation","proof","order"];', 'const ATYPES=["tiles","choice","dictation","proof","order","match","sort"];', "teacher: ATYPES")
    s = rep(s, 'register:"Register"};', 'register:"Register",' + SKILLS_NEW.replace(': "', ':"') + '};', "teacher: SKL")
    s = rep(s, "Result: <b>${esc(f.band)}</b>. Target",
            'Result: <b>${esc(f.band)}</b>.${f.expr?` Expression ${f.expr} out of 4; retell ${f.retell} out of 4.`:""} Target', "teacher: parent report")
    pt = [{"id": i, "t": t, "tg": tg, "x": x} for i, t, tg, x in PASSAGES]
    s = inject_before_last_script_end(s, JS_TEACHER.replace("@@PASSAGES_T@@", json.dumps(pt, ensure_ascii=True)))
    return s


def patch_server(src):
    if "# PHASE3" in src:
        return None
    s = src
    s = rep(s, 'ty = {"c": "choice", "d": "dictation", "p": "proof", "o": "order"}.get(p[1][:1].lower(), "tiles")  # patch_order',
            'ty = {"c": "choice", "d": "dictation", "p": "proof", "o": "order", "m": "match", "s": "sort"}.get(p[1][:1].lower(), "tiles")  # patch_order, PHASE3', "server: bank types")
    s = rep(s, 'psg = p[5] if len(p) > 5 else ""', r'psg = p[5].replace("\\n", "\n") if len(p) > 5 else ""', "server: passage newlines")
    s = rep(s, 'if not p[2] or not ans or (ty == "choice" and not wr): continue',
            'if not p[2] or not ans or (ty == "choice" and not wr) or (ty in ("match", "sort") and len(pairs_of({"type": ty, "answer": ans})) < 2): continue', "server: bank validation")
    s = rep(s, "def mark(it, r):", SRV_PAIRS, "server: pairs_of")
    s = rep(s, "return max(0.0, (right - bad) / max(1, len(fx)))", SRV_MARK, "server: mark")
    s = rep(s, '("tiles", "choice", "dictation", "proof", "order")', '("tiles", "choice", "dictation", "proof", "order", "match", "sort")', "server: assessment whitelist")
    s = rep(s, 'if it["type"] == "dictation": o["say"] = it["answer"]  # needed for text-to-speech', SRV_ASSESS, "server: assessment start")
    s = rep(s, "def tid(h):", SRV_FLU_FN, "server: fluency helper")
    s = rep(s, 'l["fluency"] = (l.get("fluency", []) + [rec])[-40:];', 'rec.update(fluency_extras(r)); l["fluency"] = (l.get("fluency", []) + [rec])[-40:];', "server: fluency record")
    compile(s, "server.py", "exec")  # refuse to write a server.py that does not compile
    return s


def read_text(path):
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def write_text(path, text, crlf):
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def bank_text(items):
    """Bulk format: level|type|prompt|answer|hint|passage|wrong1;wrong2|skill  (passage newlines written as backslash-n)"""
    lines = []
    for it in items:
        wrong = ";".join(it["choices"][1:]) if it["type"] == "choice" else ""
        passage = it.get("passage", "").replace("\n", "\\n")
        lines.append("|".join([str(it["level"]), it["type"], it["prompt"], it["answer"], it["hint"], passage, wrong, it["skill"]]))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--web", default="web", help="folder holding index.html and teacher.html")
    ap.add_argument("--server", default="server.py", help="path to server.py")
    ap.add_argument("--banks", default="banks", help="folder the server loads bank .txt files from")
    ap.add_argument("--no-server", action="store_true", help="do not patch server.py")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    items = build_items()
    problems = validate(items)
    if problems:
        raise SystemExit("Content check failed:\n  " + "\n  ".join(problems))
    for pid, t, tg, x in PASSAGES:
        print("passage %s: %d words (indicative target %d wpm)" % (pid, len(x.split()), tg))
    n = {k: sum(1 for i in items if i["type"] == k) for k in ("match", "sort")}
    print("content ok: %d match sets, %d sorts, %d poem questions" % (n["match"], n["sort"], len(items) - n["match"] - n["sort"]))

    targets = [("index.html", os.path.join(a.web, "index.html"), lambda t: patch_index(t, items)),
               ("teacher.html", os.path.join(a.web, "teacher.html"), patch_teacher)]
    if not a.no_server:
        targets.append(("server.py", a.server, patch_server))
    done = []
    for name, path, fn in targets:
        if not os.path.exists(path):
            raise SystemExit("Cannot find %s. Run from the project folder or use --web / --server (or --no-server)." % path)
        text, crlf = read_text(path)
        new = fn(text)
        print("%s: %s" % (name, "already patched, skipped" if new is None else "all anchors matched" + (", compiles" if name == "server.py" else "")))
        if new is not None:
            done.append((path, new, crlf))
    if a.dry_run:
        print("dry run: nothing written")
        return
    for path, new, crlf in done:
        shutil.copyfile(path, path + ".pre_phase3.bak")
        write_text(path, new, crlf)
    os.makedirs(a.banks, exist_ok=True)
    bp = os.path.join(a.banks, "bank_phase3.txt")
    open(bp, "w", encoding="utf-8", newline="\n").write(bank_text(items))
    print("wrote %s" % bp)
    print("Next: stop and restart server.py (it loads the bank on start), then hard-refresh the learner and teacher pages.")
    print("Match and sort are in the assessment builder but unticked; try a practice session first.")


if __name__ == "__main__":
    main()
