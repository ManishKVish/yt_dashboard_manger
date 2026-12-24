import json
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

ALPHABET_DATA = [
    {
        "letter": "A", "slug": "letter_a", "title": "Learn Letter A", "hook": "LEARN LETTER A!",
        "items": ["Apple", "Aeroplane", "Astronaut", "Alligator"],
        "scenes": [
            {"name": "Apple", "text": "A is for Apple, shiny red and sweet!", "prompt": "cute 3D Pixar style smiling glossy red apple with tiny green leaf, sitting on a wooden picnic table, soft studio lighting, vibrant warm colors, centered vertical framing, cinematic 8k render, safe zone margins"},
            {"name": "Aeroplane", "text": "A is for Aeroplane, zooming in the sky!", "prompt": "cute 3D Pixar style cartoon sky-blue propeller aeroplane flying playfully through fluffy white clouds under sunny bright blue sky, centered vertical framing, cinematic 8k render"},
            {"name": "Astronaut", "text": "A is for Astronaut, reaching for the stars!", "prompt": "cute 3D Pixar toddler astronaut in a shiny white spacesuit waving happily near glowing yellow moon and twinkling stars, centered vertical framing, cinematic 8k render"},
            {"name": "Alligator", "text": "A is for Alligator, smiling with a snap!", "prompt": "cute 3D Pixar baby green alligator sitting on a mossy riverbank wearing a tiny sunhat, big friendly eyes, cheerful smile, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nA is for Apple, shiny red and sweet!\nA is for Aeroplane, zooming in the sky!\n\n[Verse 2]\nA is for Astronaut, reaching for the stars!\nA is for Alligator, smiling with a snap!\n\n[Chorus]\nA, A, Letter A!\nSing with us today!\nA, A, Letter A!\nLearning all the way!"
    },
    {
        "letter": "B", "slug": "letter_b", "title": "Learn Letter B", "hook": "LEARN LETTER B!",
        "items": ["Ball", "Butterfly", "Banana", "Bear"],
        "scenes": [
            {"name": "Ball", "text": "B is for Ball, bouncing up and down!", "prompt": "cute 3D Pixar colorful striped rubber toy ball bouncing on vibrant green playground grass, sunny morning light, centered vertical framing, cinematic 8k render"},
            {"name": "Butterfly", "text": "B is for Butterfly, dancing in the air!", "prompt": "cute 3D Pixar magical iridescent blue and yellow butterfly fluttering gracefully above blooming pink daisies, centered vertical framing, cinematic 8k render"},
            {"name": "Banana", "text": "B is for Banana, yellow ripe and sweet!", "prompt": "cute 3D Pixar smiling yellow ripe banana standing proudly on a wooden kitchen table, bright cheerful colors, centered vertical framing, cinematic 8k render"},
            {"name": "Bear", "text": "B is for Bear, fluffy brown and warm!", "prompt": "cute 3D Pixar fluffy brown teddy bear cub sitting with a tiny jar of honey, big adorable sparkling eyes, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nB is for Ball, bouncing up and down!\nB is for Butterfly, dancing in the air!\n\n[Verse 2]\nB is for Banana, yellow ripe and sweet!\nB is for Bear, fluffy brown and warm!\n\n[Chorus]\nB, B, Letter B!\nSing with you and me!\nB, B, Letter B!\nHappy as can be!"
    },
    {
        "letter": "C", "slug": "letter_c", "title": "Learn Letter C", "hook": "LEARN LETTER C!",
        "items": ["Cat", "Car", "Cupcake", "Cow"],
        "scenes": [
            {"name": "Cat", "text": "C is for Cat, purring soft and warm!", "prompt": "cute 3D Pixar fluffy ginger kitten playing with a ball of red yarn on a cozy rug, sparkling green eyes, centered vertical framing, cinematic 8k render"},
            {"name": "Car", "text": "C is for Car, zooming down the road!", "prompt": "cute 3D Pixar bright red cartoon toy race car zooming happily along a smooth curvy road with green hills, centered vertical framing, cinematic 8k render"},
            {"name": "Cupcake", "text": "C is for Cupcake, topped with sugary swirl!", "prompt": "cute 3D Pixar delicious vanilla cupcake topped with swirl of pastel pink frosting and rainbow sprinkles, centered vertical framing, cinematic 8k render"},
            {"name": "Cow", "text": "C is for Cow, grazing in the green!", "prompt": "cute 3D Pixar sweet black and white dairy cow calf standing in a flower meadow with a yellow bell, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nC is for Cat, purring soft and warm!\nC is for Car, zooming down the road!\n\n[Verse 2]\nC is for Cupcake, topped with sugary swirl!\nC is for Cow, grazing in the green!\n\n[Chorus]\nC, C, Letter C!\nCome along with me!\nC, C, Letter C!\nSinging happily!"
    },
    {
        "letter": "D", "slug": "letter_d", "title": "Learn Letter D", "hook": "LEARN LETTER D!",
        "items": ["Dog", "Duck", "Dinosaur", "Drum"],
        "scenes": [
            {"name": "Dog", "text": "D is for Dog, wagging friendly tail!", "prompt": "cute 3D Pixar golden retriever puppy running happily on green grass holding a yellow tennis ball, centered vertical framing, cinematic 8k render"},
            {"name": "Duck", "text": "D is for Duck, splashing in the pond!", "prompt": "cute 3D Pixar fluffy yellow duckling splashing happily in crystal clear pond with water ripples and water lilies, centered vertical framing, cinematic 8k render"},
            {"name": "Dinosaur", "text": "D is for Dinosaur, roaring with a grin!", "prompt": "cute 3D Pixar adorable baby green brachiosaurus dinosaur peeking out of an egg shell in a sunny prehistoric jungle, centered vertical framing, cinematic 8k render"},
            {"name": "Drum", "text": "D is for Drum, beating rum-pum-pum!", "prompt": "cute 3D Pixar colorful wooden toy marching drum with wooden drumsticks resting on top, musical notes floating, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nD is for Dog, wagging friendly tail!\nD is for Duck, splashing in the pond!\n\n[Verse 2]\nD is for Dinosaur, roaring with a grin!\nD is for Drum, beating rum-pum-pum!\n\n[Chorus]\nD, D, Letter D!\nClap your hands with me!\nD, D, Letter D!\nFun for you and me!"
    },
    {
        "letter": "E", "slug": "letter_e", "title": "Learn Letter E", "hook": "LEARN LETTER E!",
        "items": ["Elephant", "Egg", "Engine", "Eagle"],
        "scenes": [
            {"name": "Elephant", "text": "E is for Elephant, swinging giant trunk!", "prompt": "cute 3D Pixar baby blue-grey elephant blowing water bubbles with its trunk under warm savannah sunshine, centered vertical framing, cinematic 8k render"},
            {"name": "Egg", "text": "E is for Egg, cozy in the nest!", "prompt": "cute 3D Pixar pastel speckled bird egg glowing warmly inside a cozy twig nest on a flowering tree branch, centered vertical framing, cinematic 8k render"},
            {"name": "Engine", "text": "E is for Engine, chugging on the rails!", "prompt": "cute 3D Pixar vintage red and brass steam train engine puffing fluffy heart-shaped smoke on scenic mountain rails, centered vertical framing, cinematic 8k render"},
            {"name": "Eagle", "text": "E is for Eagle, soaring high and free!", "prompt": "cute 3D Pixar cute baby golden eagle perched on a mountain rock looking at a rainbow in the valley, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nE is for Elephant, swinging giant trunk!\nE is for Egg, cozy in the nest!\n\n[Verse 2]\nE is for Engine, chugging on the rails!\nE is for Eagle, soaring high and free!\n\n[Chorus]\nE, E, Letter E!\nShining wild and free!\nE, E, Letter E!\nCome and sing with me!"
    },
    {
        "letter": "F", "slug": "letter_f", "title": "Learn Letter F", "hook": "LEARN LETTER F!",
        "items": ["Fish", "Frog", "Flower", "Flamingo"],
        "scenes": [
            {"name": "Fish", "text": "F is for Fish, swimming in the sea!", "prompt": "cute 3D Pixar colorful tropical clownfish swimming gracefully near vibrant glowing coral reef, centered vertical framing, cinematic 8k render"},
            {"name": "Frog", "text": "F is for Frog, hopping on a leaf!", "prompt": "cute 3D Pixar bright green tree frog sitting with a cheerful smile on a giant floating water lily pad, centered vertical framing, cinematic 8k render"},
            {"name": "Flower", "text": "F is for Flower, blooming in the sun!", "prompt": "cute 3D Pixar smiling giant yellow sunflower with friendly cartoon face surrounded by blooming garden wildflowers, centered vertical framing, cinematic 8k render"},
            {"name": "Flamingo", "text": "F is for Flamingo, standing tall and pink!", "prompt": "cute 3D Pixar cute baby pink flamingo standing on one leg in shimmering blue lagoon water, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nF is for Fish, swimming in the sea!\nF is for Frog, hopping on a leaf!\n\n[Verse 2]\nF is for Flower, blooming in the sun!\nF is for Flamingo, standing tall and pink!\n\n[Chorus]\nF, F, Letter F!\nBest letter yet!\nF, F, Letter F!\nNever will forget!"
    },
    {
        "letter": "G", "slug": "letter_g", "title": "Learn Letter G", "hook": "LEARN LETTER G!",
        "items": ["Giraffe", "Guitar", "Grapes", "Goldfish"],
        "scenes": [
            {"name": "Giraffe", "text": "G is for Giraffe, reaching for the trees!", "prompt": "cute 3D Pixar friendly baby giraffe with adorable spots nibbling tender green leaves from high sunny branches, centered vertical framing, cinematic 8k render"},
            {"name": "Guitar", "text": "G is for Guitar, strumming lovely tunes!", "prompt": "cute 3D Pixar polished acoustic wooden toy guitar resting on a music stand with sparkling musical notes floating, centered vertical framing, cinematic 8k render"},
            {"name": "Grapes", "text": "G is for Grapes, juicy purple bunch!", "prompt": "cute 3D Pixar bunch of glowing juicy purple grapes hanging on a sunny vineyard vine with golden morning sunlight, centered vertical framing, cinematic 8k render"},
            {"name": "Goldfish", "text": "G is for Goldfish, shimmering in the bowl!", "prompt": "cute 3D Pixar glowing golden goldfish with flowing silky fins swimming playfully in a crystal glass bowl, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nG is for Giraffe, reaching for the trees!\nG is for Guitar, strumming lovely tunes!\n\n[Verse 2]\nG is for Grapes, juicy purple bunch!\nG is for Goldfish, shimmering in the bowl!\n\n[Chorus]\nG, G, Letter G!\nSinging merrily!\nG, G, Letter G!\nHappy as can be!"
    },
    {
        "letter": "H", "slug": "letter_h", "title": "Learn Letter H", "hook": "LEARN LETTER H!",
        "items": ["Horse", "Hat", "Helicopter", "Hippo"],
        "scenes": [
            {"name": "Horse", "text": "H is for Horse, galloping with glee!", "prompt": "cute 3D Pixar fluffy brown horse pony galloping happily across a green clover pasture with white fence, centered vertical framing, cinematic 8k render"},
            {"name": "Hat", "text": "H is for Hat, sitting on your head!", "prompt": "cute 3D Pixar colorful wizard party hat with golden stars and a red ribbon, sitting on a wooden stool, centered vertical framing, cinematic 8k render"},
            {"name": "Helicopter", "text": "H is for Helicopter, whirring in the air!", "prompt": "cute 3D Pixar bright yellow cartoon rescue helicopter spinning friendly blue blades above snowy peaks, centered vertical framing, cinematic 8k render"},
            {"name": "Hippo", "text": "H is for Hippo, splashing in the mud!", "prompt": "cute 3D Pixar round smiling baby hippo blowing fun water bubbles while taking a warm sunny bath in a jungle pool, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nH is for Horse, galloping with glee!\nH is for Hat, sitting on your head!\n\n[Verse 2]\nH is for Helicopter, whirring in the air!\nH is for Hippo, splashing in the mud!\n\n[Chorus]\nH, H, Letter H!\nHopping in our place!\nH, H, Letter H!\nSmile on every face!"
    },
    {
        "letter": "I", "slug": "letter_i", "title": "Learn Letter I", "hook": "LEARN LETTER I!",
        "items": ["Iguana", "Ice Cream", "Island", "Igloo"],
        "scenes": [
            {"name": "Iguana", "text": "I is for Iguana, sunning on a rock!", "prompt": "cute 3D Pixar cute emerald green baby iguana smiling warmly while resting on a smooth sunlit garden stone, centered vertical framing, cinematic 8k render"},
            {"name": "Ice Cream", "text": "I is for Ice Cream, sweet and cold and yummy!", "prompt": "cute 3D Pixar double scoop waffle cone ice cream with strawberry and vanilla scoops dripping sweet strawberry syrup, centered vertical framing, cinematic 8k render"},
            {"name": "Island", "text": "I is for Island, tropical and green!", "prompt": "cute 3D Pixar miniature paradise island with golden sandy beach, two curved coconut palm trees, turquoise ocean, centered vertical framing, cinematic 8k render"},
            {"name": "Igloo", "text": "I is for Igloo, built of snowy blocks!", "prompt": "cute 3D Pixar cozy glowing ice igloo under the magical northern lights with cheerful penguin standing outside, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nI is for Iguana, sunning on a rock!\nI is for Ice Cream, sweet and cold and yummy!\n\n[Verse 2]\nI is for Island, tropical and green!\nI is for Igloo, built of snowy blocks!\n\n[Chorus]\nI, I, Letter I!\nReaching for the sky!\nI, I, Letter I!\nSinging by and by!"
    },
    {
        "letter": "J", "slug": "letter_j", "title": "Learn Letter J", "hook": "LEARN LETTER J!",
        "items": ["Jellyfish", "Juice", "Jaguar", "Jet"],
        "scenes": [
            {"name": "Jellyfish", "text": "J is for Jellyfish, floating in the deep!", "prompt": "cute 3D Pixar glowing pastel pink and violet translucent jellyfish drifting gently through deep blue ocean bubbles, centered vertical framing, cinematic 8k render"},
            {"name": "Juice", "text": "J is for Juice, fruity and refreshing!", "prompt": "cute 3D Pixar tall glass of fresh orange juice with striped paper straw, orange slice garnish, splashing water droplets, centered vertical framing, cinematic 8k render"},
            {"name": "Jaguar", "text": "J is for Jaguar, swift among the leaves!", "prompt": "cute 3D Pixar playful spotted baby jaguar cub peeking curiously from large green tropical leaves, centered vertical framing, cinematic 8k render"},
            {"name": "Jet", "text": "J is for Jet, zooming through the clouds!", "prompt": "cute 3D Pixar sleek silver and blue jet aeroplane leaving a rainbow vapor trail across sunny blue sky, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nJ is for Jellyfish, floating in the deep!\nJ is for Juice, fruity and refreshing!\n\n[Verse 2]\nJ is for Jaguar, swift among the leaves!\nJ is for Jet, zooming through the clouds!\n\n[Chorus]\nJ, J, Letter J!\nJumping all the way!\nJ, J, Letter J!\nHappy every day!"
    },
    {
        "letter": "K", "slug": "letter_k", "title": "Learn Letter K", "hook": "LEARN LETTER K!",
        "items": ["Kangaroo", "Kite", "Koala", "King"],
        "scenes": [
            {"name": "Kangaroo", "text": "K is for Kangaroo, hopping on the plains!", "prompt": "cute 3D Pixar mother kangaroo with cute baby joey peeking out of her pouch, hopping happily across red Australian outback, centered vertical framing, cinematic 8k render"},
            {"name": "Kite", "text": "K is for Kite, flying in the breeze!", "prompt": "cute 3D Pixar diamond-shaped colorful rainbow kite flying high in clear blue sky with fluttering ribbon tail, centered vertical framing, cinematic 8k render"},
            {"name": "Koala", "text": "K is for Koala, hugging tree so tight!", "prompt": "cute 3D Pixar fluffy grey baby koala sleeping peacefully while hugging a eucalyptus tree branch, centered vertical framing, cinematic 8k render"},
            {"name": "King", "text": "K is for King, wearing golden crown!", "prompt": "cute 3D Pixar little smiling cartoon boy king wearing a glittering golden crown and regal purple velvet cape, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nK is for Kangaroo, hopping on the plains!\nK is for Kite, flying in the breeze!\n\n[Verse 2]\nK is for Koala, hugging tree so tight!\nK is for King, wearing golden crown!\n\n[Chorus]\nK, K, Letter K!\nSinging every day!\nK, K, Letter K!\nKicking fun our way!"
    },
    {
        "letter": "L", "slug": "letter_l", "title": "Learn Letter L", "hook": "LEARN LETTER L!",
        "items": ["Lion", "Ladybug", "Lollipop", "Lemon"],
        "scenes": [
            {"name": "Lion", "text": "L is for Lion, king of the savannah!", "prompt": "cute 3D Pixar friendly baby lion cub with fluffy golden mane sitting proudly on a rock, big hazel eyes, centered vertical framing, cinematic 8k render"},
            {"name": "Ladybug", "text": "L is for Ladybug, dotted red and black!", "prompt": "cute 3D Pixar tiny shiny red ladybug with black polka dots crawling gently along a fresh dewy green leaf, centered vertical framing, cinematic 8k render"},
            {"name": "Lollipop", "text": "L is for Lollipop, spiral sweet and bright!", "prompt": "cute 3D Pixar giant swirling rainbow candy lollipop on a white stick, glossy and sparkling in sunlight, centered vertical framing, cinematic 8k render"},
            {"name": "Lemon", "text": "L is for Lemon, sunny yellow sour!", "prompt": "cute 3D Pixar cheerful bright yellow lemon with two green leaves, smiling face, dewy fresh surface, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nL is for Lion, king of the savannah!\nL is for Ladybug, dotted red and black!\n\n[Verse 2]\nL is for Lollipop, spiral sweet and bright!\nL is for Lemon, sunny yellow sour!\n\n[Chorus]\nL, L, Letter L!\nRing the happy bell!\nL, L, Letter L!\nLearning super well!"
    },
    {
        "letter": "M", "slug": "letter_m", "title": "Learn Letter M", "hook": "LEARN LETTER M!",
        "items": ["Monkey", "Moon", "Mango", "Mushroom"],
        "scenes": [
            {"name": "Monkey", "text": "M is for Monkey, swinging from the vines!", "prompt": "cute 3D Pixar baby brown monkey hanging playfully by its tail from a jungle vine, holding a yellow banana, centered vertical framing, cinematic 8k render"},
            {"name": "Moon", "text": "M is for Moon, glowing in the night!", "prompt": "cute 3D Pixar smiling crescent moon resting on a soft purple cloud surrounded by twinkling golden stars, centered vertical framing, cinematic 8k render"},
            {"name": "Mango", "text": "M is for Mango, sweet and golden ripe!", "prompt": "cute 3D Pixar ripe golden yellow and red tropical mango with green leaf, glowing with warm sunlight, centered vertical framing, cinematic 8k render"},
            {"name": "Mushroom", "text": "M is for Mushroom, red with polka dots!", "prompt": "cute 3D Pixar cute red mushroom with white spots standing proudly in a magical enchanted mossy forest, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nM is for Monkey, swinging from the vines!\nM is for Moon, glowing in the night!\n\n[Verse 2]\nM is for Mango, sweet and golden ripe!\nM is for Mushroom, red with polka dots!\n\n[Chorus]\nM, M, Letter M!\nShining like a gem!\nM, M, Letter M!\nSing it once again!"
    },
    {
        "letter": "N", "slug": "letter_n", "title": "Learn Letter N", "hook": "LEARN LETTER N!",
        "items": ["Nest", "Nut", "Narwhal", "Night Owl"],
        "scenes": [
            {"name": "Nest", "text": "N is for Nest, cozy for the chicks!", "prompt": "cute 3D Pixar cozy straw bird nest with three tiny blue eggs nestled warmly on a flowering spring branch, centered vertical framing, cinematic 8k render"},
            {"name": "Nut", "text": "N is for Nut, acorn brown and crunchy!", "prompt": "cute 3D Pixar shiny brown acorn nut with textured cup sitting on autumn oak leaves, golden warm light, centered vertical framing, cinematic 8k render"},
            {"name": "Narwhal", "text": "N is for Narwhal, unicorn of the sea!", "prompt": "cute 3D Pixar adorable baby blue narwhal whale with spiral golden tusk swimming peacefully among arctic icebergs, centered vertical framing, cinematic 8k render"},
            {"name": "Night Owl", "text": "N is for Night Owl, watching through the dark!", "prompt": "cute 3D Pixar fluffy brown barn owl perched on a tree hollow with big round glowing golden eyes, starry night sky, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nN is for Nest, cozy for the chicks!\nN is for Nut, acorn brown and crunchy!\n\n[Verse 2]\nN is for Narwhal, unicorn of the sea!\nN is for Night Owl, watching through the dark!\n\n[Chorus]\nN, N, Letter N!\nFrom one up to ten!\nN, N, Letter N!\nSing with us again!"
    },
    {
        "letter": "O", "slug": "letter_o", "title": "Learn Letter O", "hook": "LEARN LETTER O!",
        "items": ["Owl", "Orange", "Octopus", "Ostrich"],
        "scenes": [
            {"name": "Owl", "text": "O is for Owl, hooting who-who-who!", "prompt": "cute 3D Pixar wise little snowy owl wearing tiny reading glasses sitting on an old leather book, centered vertical framing, cinematic 8k render"},
            {"name": "Orange", "text": "O is for Orange, round and juicy sweet!", "prompt": "cute 3D Pixar bright glossy orange citrus fruit with one green leaf and blossom flower, glowing with natural sunshine, centered vertical framing, cinematic 8k render"},
            {"name": "Octopus", "text": "O is for Octopus, waving eight tentacles!", "prompt": "cute 3D Pixar smiling purple baby octopus waving its eight soft tentacles in a colorful coral ocean, centered vertical framing, cinematic 8k render"},
            {"name": "Ostrich", "text": "O is for Ostrich, running fast and tall!", "prompt": "cute 3D Pixar funny fluffy baby ostrich running with wide happy eyes across sunny savannah desert, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nO is for Owl, hooting who-who-who!\nO is for Orange, round and juicy sweet!\n\n[Verse 2]\nO is for Octopus, waving eight tentacles!\nO is for Ostrich, running fast and tall!\n\n[Chorus]\nO, O, Letter O!\nWatch the letters grow!\nO, O, Letter O!\nReady, set and go!"
    },
    {
        "letter": "P", "slug": "letter_p", "title": "Learn Letter P", "hook": "LEARN LETTER P!",
        "items": ["Panda", "Penguin", "Pizza", "Parrot"],
        "scenes": [
            {"name": "Panda", "text": "P is for Panda, munching green bamboo!", "prompt": "cute 3D Pixar chubby black and white panda cub sitting happily chewing fresh green bamboo shoots, centered vertical framing, cinematic 8k render"},
            {"name": "Penguin", "text": "P is for Penguin, waddling on the ice!", "prompt": "cute 3D Pixar baby emperor penguin with yellow scarf waddling playfully on a snowy blue glacier, centered vertical framing, cinematic 8k render"},
            {"name": "Pizza", "text": "P is for Pizza, cheesy slice of joy!", "prompt": "cute 3D Pixar mouthwatering slice of pepperoni pizza with melting golden cheese pull and fresh basil, centered vertical framing, cinematic 8k render"},
            {"name": "Parrot", "text": "P is for Parrot, colorful and bright!", "prompt": "cute 3D Pixar brilliant scarlet macaw parrot perched on a tropical branch with rainbow feathers, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nP is for Panda, munching green bamboo!\nP is for Penguin, waddling on the ice!\n\n[Verse 2]\nP is for Pizza, cheesy slice of joy!\nP is for Parrot, colorful and bright!\n\n[Chorus]\nP, P, Letter P!\nPretty as can be!\nP, P, Letter P!\nPlay with you and me!"
    },
    {
        "letter": "Q", "slug": "letter_q", "title": "Learn Letter Q", "hook": "LEARN LETTER Q!",
        "items": ["Queen", "Quail", "Quilt", "Quartz"],
        "scenes": [
            {"name": "Queen", "text": "Q is for Queen, royal with a smile!", "prompt": "cute 3D Pixar little smiling cartoon queen girl wearing sparkling diamond tiara and elegant royal pink gown, centered vertical framing, cinematic 8k render"},
            {"name": "Quail", "text": "Q is for Quail, with a feather on its head!", "prompt": "cute 3D Pixar cute little California quail bird with curved head plume standing in flower garden, centered vertical framing, cinematic 8k render"},
            {"name": "Quilt", "text": "Q is for Quilt, cozy patched and warm!", "prompt": "cute 3D Pixar colorful patchwork handmade quilt folded neatly on a wooden rocking chair, cozy cottage lighting, centered vertical framing, cinematic 8k render"},
            {"name": "Quartz", "text": "Q is for Quartz, glowing crystal stone!", "prompt": "cute 3D Pixar sparkling pink rose quartz crystal geode glowing with magical soft light, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nQ is for Queen, royal with a smile!\nQ is for Quail, feather on its head!\n\n[Verse 2]\nQ is for Quilt, cozy patched and warm!\nQ is for Quartz, glowing crystal stone!\n\n[Chorus]\nQ, Q, Letter Q!\nSinging just for you!\nQ, Q, Letter Q!\nQuiet, bright and true!"
    },
    {
        "letter": "R", "slug": "letter_r", "title": "Learn Letter R", "hook": "LEARN LETTER R!",
        "items": ["Rabbit", "Rocket", "Rainbow", "Robot"],
        "scenes": [
            {"name": "Rabbit", "text": "R is for Rabbit, hopping through the grass!", "prompt": "cute 3D Pixar fluffy white bunny rabbit twitching cute pink nose, sitting among colorful spring flowers, centered vertical framing, cinematic 8k render"},
            {"name": "Rocket", "text": "R is for Rocket, blasting into space!", "prompt": "cute 3D Pixar retro red and white toy spaceship rocket launching with bright golden flame smoke into starry sky, centered vertical framing, cinematic 8k render"},
            {"name": "Rainbow", "text": "R is for Rainbow, painted in the sky!", "prompt": "cute 3D Pixar vibrant seven-color arching rainbow spanning between two smiling puffy clouds, centered vertical framing, cinematic 8k render"},
            {"name": "Robot", "text": "R is for Robot, dancing beep-beep-boop!", "prompt": "cute 3D Pixar friendly vintage tin toy robot with blinking chest lights waving happily, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nR is for Rabbit, hopping through the grass!\nR is for Rocket, blasting into space!\n\n[Verse 2]\nR is for Rainbow, painted in the sky!\nR is for Robot, dancing beep-beep-boop!\n\n[Chorus]\nR, R, Letter R!\nShining like a star!\nR, R, Letter R!\nNear and very far!"
    },
    {
        "letter": "S", "slug": "letter_s", "title": "Learn Letter S", "hook": "LEARN LETTER S!",
        "items": ["Sun", "Strawberry", "Starfish", "Squirrel"],
        "scenes": [
            {"name": "Sun", "text": "S is for Sun, shining warm and bright!", "prompt": "cute 3D Pixar smiling golden sun wearing cool sunglasses with radiant golden rays over peaceful hills, centered vertical framing, cinematic 8k render"},
            {"name": "Strawberry", "text": "S is for Strawberry, sweet and juicy red!", "prompt": "cute 3D Pixar giant glossy red strawberry with tiny golden seeds and green leafy stem, morning dew, centered vertical framing, cinematic 8k render"},
            {"name": "Starfish", "text": "S is for Starfish, resting on the sand!", "prompt": "cute 3D Pixar smiling orange cartoon starfish resting on a sunlit tropical beach with seashell friends, centered vertical framing, cinematic 8k render"},
            {"name": "Squirrel", "text": "S is for Squirrel, bushy-tailed and quick!", "prompt": "cute 3D Pixar fluffy red squirrel holding a golden acorn with both tiny paws, standing on an oak log, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nS is for Sun, shining warm and bright!\nS is for Strawberry, sweet and juicy red!\n\n[Verse 2]\nS is for Starfish, resting on the sand!\nS is for Squirrel, bushy-tailed and quick!\n\n[Chorus]\nS, S, Letter S!\nSuper at our best!\nS, S, Letter S!\nBetter than the rest!"
    },
    {
        "letter": "T", "slug": "letter_t", "title": "Learn Letter T", "hook": "LEARN LETTER T!",
        "items": ["Tiger", "Train", "Turtle", "Tomato"],
        "scenes": [
            {"name": "Tiger", "text": "T is for Tiger, striped and bold and brave!", "prompt": "cute 3D Pixar playful baby tiger cub with orange fur and black stripes rolling happily in tall grass, centered vertical framing, cinematic 8k render"},
            {"name": "Train", "text": "T is for Train, rolling down the track!", "prompt": "cute 3D Pixar colorful wooden toy locomotive train chugging happily on wooden tracks through toy town, centered vertical framing, cinematic 8k render"},
            {"name": "Turtle", "text": "T is for Turtle, swimming slow and sweet!", "prompt": "cute 3D Pixar smiling baby sea turtle with patterned shell swimming in clear shallow turquoise water, centered vertical framing, cinematic 8k render"},
            {"name": "Tomato", "text": "T is for Tomato, garden fresh and plump!", "prompt": "cute 3D Pixar glossy plump red tomato with curly green stem sitting on a garden basket, warm sun, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nT is for Tiger, striped and bold and brave!\nT is for Train, rolling down the track!\n\n[Verse 2]\nT is for Turtle, swimming slow and sweet!\nT is for Tomato, garden fresh and plump!\n\n[Chorus]\nT, T, Letter T!\nTall as any tree!\nT, T, Letter T!\nSing along with me!"
    },
    {
        "letter": "U", "slug": "letter_u", "title": "Learn Letter U", "hook": "LEARN LETTER U!",
        "items": ["Umbrella", "Unicorn", "UFO", "Ukulele"],
        "scenes": [
            {"name": "Umbrella", "text": "U is for Umbrella, keeping dry in rain!", "prompt": "cute 3D Pixar bright rainbow-striped open umbrella shielding cute yellow rainboots from gentle raindrops, centered vertical framing, cinematic 8k render"},
            {"name": "Unicorn", "text": "U is for Unicorn, magical with horn!", "prompt": "cute 3D Pixar baby white unicorn with pastel rainbow mane and glowing golden horn sitting in a field of stars, centered vertical framing, cinematic 8k render"},
            {"name": "UFO", "text": "U is for UFO, spinning in the stars!", "prompt": "cute 3D Pixar cute retro silver flying saucer UFO with glowing green lights and friendly purple alien pilot waving, centered vertical framing, cinematic 8k render"},
            {"name": "Ukulele", "text": "U is for Ukulele, playing happy songs!", "prompt": "cute 3D Pixar tiny wooden ukulele with hibiscus flower painted on body, musical notes drifting, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nU is for Umbrella, keeping dry in rain!\nU is for Unicorn, magical with horn!\n\n[Verse 2]\nU is for UFO, spinning in the stars!\nU is for Ukulele, playing happy songs!\n\n[Chorus]\nU, U, Letter U!\nUp in skies of blue!\nU, U, Letter U!\nSinging just for you!"
    },
    {
        "letter": "V", "slug": "letter_v", "title": "Learn Letter V", "hook": "LEARN LETTER V!",
        "items": ["Van", "Violin", "Volcano", "Vegetables"],
        "scenes": [
            {"name": "Van", "text": "V is for Van, going on a trip!", "prompt": "cute 3D Pixar retro teal camper van with surfboard on roof, parked by a sunny beach with palm trees, centered vertical framing, cinematic 8k render"},
            {"name": "Violin", "text": "V is for Violin, singing sweet and soft!", "prompt": "cute 3D Pixar polished classical wooden violin with bow resting across strings, warm glowing concert hall lighting, centered vertical framing, cinematic 8k render"},
            {"name": "Volcano", "text": "V is for Volcano, bubbling with steam!", "prompt": "cute 3D Pixar friendly cartoon volcano mountain gently puffing fluffy heart-shaped pink smoke rings, centered vertical framing, cinematic 8k render"},
            {"name": "Vegetables", "text": "V is for Vegetables, healthy crisp and fresh!", "prompt": "cute 3D Pixar woven basket brimming with smiling baby carrots, broccoli, and crisp bell peppers, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nV is for Van, going on a trip!\nV is for Violin, singing sweet and soft!\n\n[Verse 2]\nV is for Volcano, bubbling with steam!\nV is for Vegetables, healthy crisp and fresh!\n\n[Chorus]\nV, V, Letter V!\nVery fun to see!\nV, V, Letter V!\nVictory for me!"
    },
    {
        "letter": "W", "slug": "letter_w", "title": "Learn Letter W", "hook": "LEARN LETTER W!",
        "items": ["Whale", "Watermelon", "Windmill", "Watch"],
        "scenes": [
            {"name": "Whale", "text": "W is for Whale, spouting high in sea!", "prompt": "cute 3D Pixar friendly giant blue whale leaping gracefully out of ocean water spouting a heart fountain, centered vertical framing, cinematic 8k render"},
            {"name": "Watermelon", "text": "W is for Watermelon, juicy sweet and cool!", "prompt": "cute 3D Pixar thick slice of ripe red watermelon with dark seeds and green rind, dripping refreshing droplets, centered vertical framing, cinematic 8k render"},
            {"name": "Windmill", "text": "W is for Windmill, turning in the breeze!", "prompt": "cute 3D Pixar classic Dutch windmill with wooden sails turning peacefully in a colorful tulip field, centered vertical framing, cinematic 8k render"},
            {"name": "Watch", "text": "W is for Watch, ticking tick-tock-tick!", "prompt": "cute 3D Pixar colorful cartoon wristwatch with smiling clock face and red strap, ticking happily, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nW is for Whale, spouting high in sea!\nW is for Watermelon, juicy sweet and cool!\n\n[Verse 2]\nW is for Windmill, turning in the breeze!\nW is for Watch, ticking tick-tock-tick!\n\n[Chorus]\nW, W, Letter W!\nNever will it trouble you!\nW, W, Letter W!\nWave and sing along!"
    },
    {
        "letter": "X", "slug": "letter_x", "title": "Learn Letter X", "hook": "LEARN LETTER X!",
        "items": ["Xylophone", "X-ray Fish", "Xmas Tree", "Xenops Bird"],
        "scenes": [
            {"name": "Xylophone", "text": "X is for Xylophone, tapping rainbow notes!", "prompt": "cute 3D Pixar colorful rainbow wooden xylophone with two round mallets resting on top, sparkling musical notes, centered vertical framing, cinematic 8k render"},
            {"name": "X-ray Fish", "text": "X is for X-ray Fish, glowing translucent!", "prompt": "cute 3D Pixar magical translucent glowing x-ray tetra fish swimming gracefully in deep crystal water, centered vertical framing, cinematic 8k render"},
            {"name": "Xmas Tree", "text": "X is for Xmas Tree, shining with bright stars!", "prompt": "cute 3D Pixar decorated green Christmas tree sparkling with golden fairy lights and colorful glass ornaments, centered vertical framing, cinematic 8k render"},
            {"name": "Xenops Bird", "text": "X is for Xenops, tapping on the bark!", "prompt": "cute 3D Pixar cute brown xenops rainforest bird with curved beak perching curiously on a mossy branch, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nX is for Xylophone, tapping rainbow notes!\nX is for X-ray Fish, glowing translucent!\n\n[Verse 2]\nX is for Xmas Tree, shining with bright stars!\nX is for Xenops, tapping on the bark!\n\n[Chorus]\nX, X, Letter X!\nWhat is coming next?\nX, X, Letter X!\nMusic at its best!"
    },
    {
        "letter": "Y", "slug": "letter_y", "title": "Learn Letter Y", "hook": "LEARN LETTER Y!",
        "items": ["Yak", "Yacht", "Yo-yo", "Yellow Duck"],
        "scenes": [
            {"name": "Yak", "text": "Y is for Yak, shaggy on the peaks!", "prompt": "cute 3D Pixar fluffy brown Tibetan baby yak wearing colorful woolen bells standing on snowy mountain meadow, centered vertical framing, cinematic 8k render"},
            {"name": "Yacht", "text": "Y is for Yacht, sailing on the waves!", "prompt": "cute 3D Pixar elegant white sailboat yacht with crisp sails gliding smoothly across sunny sapphire blue sea, centered vertical framing, cinematic 8k render"},
            {"name": "Yo-yo", "text": "Y is for Yo-yo, spinning up and down!", "prompt": "cute 3D Pixar bright red wooden toy yo-yo with yellow star logo spinning on white string, centered vertical framing, cinematic 8k render"},
            {"name": "Yellow Duck", "text": "Y is for Yellow, shining like the sun!", "prompt": "cute 3D Pixar cute rubber yellow duck floating peacefully with soap bubbles and golden warm rays, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nY is for Yak, shaggy on the peaks!\nY is for Yacht, sailing on the waves!\n\n[Verse 2]\nY is for Yo-yo, spinning up and down!\nY is for Yellow, shining like the sun!\n\n[Chorus]\nY, Y, Letter Y!\nYawning by and by!\nY, Y, Letter Y!\nFlying way up high!"
    },
    {
        "letter": "Z", "slug": "letter_z", "title": "Learn Letter Z", "hook": "LEARN LETTER Z!",
        "items": ["Zebra", "Zeppelin", "Zig-zag", "Zoo"],
        "scenes": [
            {"name": "Zebra", "text": "Z is for Zebra, running with bold stripes!", "prompt": "cute 3D Pixar adorable baby zebra with crisp black and white stripes prancing happily in golden savannah grass, centered vertical framing, cinematic 8k render"},
            {"name": "Zeppelin", "text": "Z is for Zeppelin, floating in the clouds!", "prompt": "cute 3D Pixar retro airship zeppelin blimp with smiling face cruising gently through sunset pastel clouds, centered vertical framing, cinematic 8k render"},
            {"name": "Zig-zag", "text": "Z is for Zig-zag, dancing line of fun!", "prompt": "cute 3D Pixar glowing rainbow neon zig-zag pattern bouncing dynamically with sparkles, centered vertical framing, cinematic 8k render"},
            {"name": "Zoo", "text": "Z is for Zoo, where all animal friends play!", "prompt": "cute 3D Pixar cheerful zoo entrance gate with cartoon elephant, giraffe and lion waving happily, centered vertical framing, cinematic 8k render"}
        ],
        "lyrics": "[Verse 1]\nZ is for Zebra, running with bold stripes!\nZ is for Zeppelin, floating in the clouds!\n\n[Verse 2]\nZ is for Zig-zag, dancing line of fun!\nZ is for Zoo, where all animal friends play!\n\n[Chorus]\nZ, Z, Letter Z!\nFrom A to Z we see!\nZ, Z, Letter Z!\nWe know our ABCs!"
    }
]

# Enrich each letter entry with full metadata for YouTube, Facebook, and Instagram
catalog_enriched = []
for entry in ALPHABET_DATA:
    letter = entry["letter"]
    items_str = ", ".join(entry["items"])
    enriched = {
        "slug": entry["slug"],
        "letter": letter,
        "title": entry["title"],
        "hook": entry["hook"],
        "category": "ABC Phonics",
        "channel": "tinytunes",
        "items": entry["items"],
        "yt_title": f"Letter {letter} Phonics Song for Kids! 🔤 | {entry['items'][0]}, {entry['items'][1]} | 3D Pixar #Shorts",
        "description": f"Learn the Letter {letter} with Tiny Tunes World!\n\n{letter} is for {entry['items'][0]}!\n{letter} is for {entry['items'][1]}!\n{letter} is for {entry['items'][2]}!\n{letter} is for {entry['items'][3]}!\n\nSing along with fun 3D Pixar animation and catchy studio music!\n\n🔔 Subscribe to Tiny Tunes World for daily toddler learning rhymes!\n\n#TinyTunesWorld #Letter{letter} #PhonicsSong #ABCPhonics #ToddlerLearning #KidsSongs #Shorts",
        "tags": [f"letter {letter.lower()}", f"learn letter {letter.lower()}", f"{letter.lower()} is for {entry['items'][0].lower()}", "phonics song", "abc phonics", "kids songs", "nursery rhymes", "tiny tunes world", "shorts"],
        "scenes": entry["scenes"],
        "song_lyrics": entry["lyrics"],
        "scene_durations": [5.5, 6.0, 6.0, 13.0]
    }
    catalog_enriched.append(enriched)

out_path = BASE_DIR / "alphabet_catalog_26.json"
out_path.write_text(json.dumps(catalog_enriched, indent=2), encoding="utf-8")
print(f"✅ Generated alphabet_catalog_26.json with {len(catalog_enriched)} complete letters!")
