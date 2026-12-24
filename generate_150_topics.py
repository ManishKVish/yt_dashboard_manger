import json
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

categories_data = [
    # 1. Animals & Pets (15)
    ('puppy_dog', 'Playful Puppies', 'Animals & Pets', 'PLAYFUL PUPPY DOGS!', 'cute golden puppy wagging tail', 'puppy', 'bark', 'woof'),
    ('playful_kittens', 'Cute Kittens', 'Animals & Pets', 'SUPER CUTE KITTENS!', 'cute fluffy orange kitten with big green eyes', 'kitten', 'purr', 'meow'),
    ('bunny_rabbits', 'Fluffy Bunnies', 'Animals & Pets', 'FLUFFY HOPPING BUNNIES!', 'cute baby white bunny rabbit twitching nose', 'bunny', 'hop', 'hop-hop'),
    ('baby_hamster', 'Little Hamsters', 'Animals & Pets', 'LITTLE TINY HAMSTERS!', 'cute chubby hamster holding sunflower seed', 'hamster', 'squeak', 'squeak-squeak'),
    ('friendly_parrots', 'Colorful Parrots', 'Animals & Pets', 'TALKING PARROT FRIENDS!', 'cute bright rainbow parrot perched on branch', 'parrot', 'squawk', 'hello'),
    ('happy_ponies', 'Little Ponies', 'Animals & Pets', 'HAPPY RUNNING PONIES!', 'cute baby pony with shiny colorful mane', 'pony', 'trot', 'neigh-neigh'),
    ('goldfish_swimming', 'Shiny Goldfish', 'Animals & Pets', 'SWIMMING GOLDFISH!', 'cute round orange goldfish blowing bubbles', 'goldfish', 'swim', 'glub-glub'),
    ('cute_turtles', 'Gentle Turtles', 'Animals & Pets', 'LITTLE SHELL TURTLES!', 'cute baby green turtle slowly crawling on sand', 'turtle', 'crawl', 'slow-and-steady'),
    ('baby_ducks', 'Yellow Ducklings', 'Animals & Pets', 'SWEET YELLOW DUCKLINGS!', 'cute fluffy yellow baby duckling waddling', 'duckling', 'quack', 'quack-quack'),
    ('funny_frog', 'Bouncing Frogs', 'Animals & Pets', 'GREEN HOPPING FROGS!', 'cute cartoon green tree frog on lilypad', 'frog', 'ribbit', 'croak-croak'),
    ('squirrel_acorn', 'Nutty Squirrels', 'Animals & Pets', 'BUSY LITTLE SQUIRRELS!', 'cute fluffy squirrel holding big golden acorn', 'squirrel', 'chatter', 'jump-jump'),
    ('baby_hedgehog', 'Sweet Hedgehogs', 'Animals & Pets', 'LITTLE ROLLING HEDGEHOGS!', 'cute tiny baby hedgehog curled into a ball', 'hedgehog', 'sniffle', 'tip-toe'),
    ('cuddly_lamb', 'Woolly Lambs', 'Animals & Pets', 'SOFT WOOLLY LAMBS!', 'cute white baby sheep lamb smiling in meadow', 'lamb', 'bleat', 'baa-baa'),
    ('happy_piglet', 'Pink Piglets', 'Animals & Pets', 'HAPPY PINK PIGLETS!', 'cute baby pink piglet splashing in mud puddle', 'piglet', 'oink', 'oink-oink'),
    ('baby_goat', 'Playful Kid Goats', 'Animals & Pets', 'PLAYFUL LITTLE GOATS!', 'cute baby goat jumping on green rocks', 'goat', 'cheer', 'maa-maa'),

    # 2. Wild Animals (15)
    ('mighty_lions', 'Baby Lions', 'Wild Animals', 'BRAVE BABY LIONS!', 'cute golden baby lion cub with fluffy mane', 'lion', 'roar', 'roar-roar'),
    ('gentle_elephants', 'Big Elephants', 'Wild Animals', 'GENTLE GIANT ELEPHANTS!', 'cute baby blue elephant spraying water with trunk', 'elephant', 'trumpet', 'pawoo'),
    ('tall_giraffes', 'Tall Giraffes', 'Wild Animals', 'SUPER TALL GIRAFFES!', 'cute cartoon giraffe with long neck eating green leaves', 'giraffe', 'reach', 'tall-tall'),
    ('speedy_cheetahs', 'Fast Cheetahs', 'Wild Animals', 'SUPER FAST CHEETAHS!', 'cute baby spotted cheetah running fast across savanna', 'cheetah', 'dash', 'zoom-zoom'),
    ('striped_zebras', 'Striped Zebras', 'Wild Animals', 'COOL STRIPED ZEBRAS!', 'cute cartoon zebra with black and white stripes smiling', 'zebra', 'gallop', 'clip-clop'),
    ('giant_pandas', 'Cute Pandas', 'Wild Animals', 'CUDDLY GIANT PANDAS!', 'cute chubby panda bear munching green bamboo shoots', 'panda', 'crunch', 'nom-nom'),
    ('bouncing_kangaroos', 'Hopping Kangaroos', 'Wild Animals', 'HOPPING KANGAROOS!', 'cute mama kangaroo with tiny baby joey in pouch', 'kangaroo', 'bound', 'boing-boing'),
    ('koala_bears', 'Sleepy Koalas', 'Wild Animals', 'SWEET SLEEPY KOALAS!', 'cute fluffy koala hugging eucalyptus tree branch', 'koala', 'cuddle', 'hug-hug'),
    ('clever_monkeys', 'Cheeky Monkeys', 'Wild Animals', 'FUNNY SWINGING MONKEYS!', 'cute cartoon baby monkey hanging by tail eating banana', 'monkey', 'swing', 'ooh-aah'),
    ('hippo_splash', 'Happy Hippos', 'Wild Animals', 'SPLASHING RIVER HIPPOS!', 'cute round cartoon hippopotamus swimming in river', 'hippo', 'splash', 'splish-splash'),
    ('spotted_leopards', 'Spotted Leopards', 'Wild Animals', 'SLEEPY TREE LEOPARDS!', 'cute baby leopard resting comfortably on tree branch', 'leopard', 'climb', 'purr-purr'),
    ('polar_bears', 'Arctic Polar Bears', 'Wild Animals', 'SNOWY POLAR BEARS!', 'cute white baby polar bear sliding down snowy ice hill', 'polar bear', 'slide', 'brrr-cold'),
    ('gentle_gorilla', 'Strong Gorillas', 'Wild Animals', 'GENTLE GIANT GORILLAS!', 'cute friendly cartoon gorilla smiling eating fruits', 'gorilla', 'thump', 'drum-drum'),
    ('desert_camels', 'Sunny Camels', 'Wild Animals', 'SUNNY DESERT CAMELS!', 'cute cartoon camel with two humps walking on sand dunes', 'camel', 'walk', 'stride-stride'),
    ('clever_foxes', 'Quick Red Foxes', 'Wild Animals', 'CLEVER FOREST FOXES!', 'cute cartoon red fox with big bushy tail in autumn leaves', 'fox', 'tiptoe', 'yip-yip'),

    # 3. Ocean Life (10)
    ('happy_dolphins', 'Playful Dolphins', 'Ocean Life', 'JUMPING OCEAN DOLPHINS!', 'cute friendly dolphin jumping high over turquoise waves', 'dolphin', 'click', 'splash-splash'),
    ('giant_blue_whale', 'Gentle Blue Whales', 'Ocean Life', 'GENTLE GIANT WHALES!', 'cute smiling blue whale spraying water spout into sky', 'whale', 'sing', 'whoosh-whoosh'),
    ('clownfish_friends', 'Bright Clownfish', 'Ocean Life', 'ORANGE CLOWNFISH!', 'cute orange clownfish swimming through soft sea anemone', 'clownfish', 'wiggle', 'swish-swish'),
    ('dancing_octopus', 'Eight-Legged Octopus', 'Ocean Life', 'DANCING OCTOPUS FRIENDS!', 'cute cartoon purple octopus juggling colorful seashells', 'octopus', 'juggle', 'twirl-twirl'),
    ('sea_turtles', 'Gliding Sea Turtles', 'Ocean Life', 'GLIDING SEA TURTLES!', 'cute baby sea turtle swimming over coral reef', 'sea turtle', 'paddle', 'glide-glide'),
    ('sparkly_starfish', 'Colorful Starfish', 'Ocean Life', 'SHINING SEA STARS!', 'cute five-pointed pink starfish resting on golden sand', 'starfish', 'shine', 'twinkle-sea'),
    ('little_seahorse', 'Curly Seahorses', 'Ocean Life', 'CURIOUS SEAHORSES!', 'cute bright yellow seahorse holding sea grass with tail', 'seahorse', 'float', 'bob-bob'),
    ('friendly_seal', 'Clapping Seals', 'Ocean Life', 'CLAPPING HARBOR SEALS!', 'cute cartoon baby seal clapping flippers on ice rock', 'seal', 'clap', 'ark-ark'),
    ('glowing_jellyfish', 'Glowing Jellyfish', 'Ocean Life', 'GLOWING OCEAN JELLYFISH!', 'cute translucent pastel pink jellyfish glowing softly in deep blue', 'jellyfish', 'glow', 'float-float'),
    ('hammerhead_shark', 'Friendly Baby Sharks', 'Ocean Life', 'HAPPY BABY SHARKS!', 'cute friendly smiling baby shark swimming peacefully in coral lagoon', 'shark', 'doo-doo', 'swim-swim'),

    # 4. Vehicles (15)
    ('fire_truck_rescue', 'Fire Trucks', 'Vehicles', 'BRAVE RED FIRE TRUCKS!', 'cute bright red cartoon fire truck with ladder and flashing lights', 'fire truck', 'siren', 'wee-woo'),
    ('police_car_patrol', 'Police Cars', 'Vehicles', 'FAST POLICE CARS!', 'cute blue and white police car with siren smiling', 'police car', 'patrol', 'beep-beep'),
    ('yellow_school_bus', 'School Buses', 'Vehicles', 'THE WHEELS ON THE BUS!', 'cute yellow cartoon school bus full of smiling animal passengers', 'school bus', 'roll', 'honk-honk'),
    ('chugga_train', 'Choo-Choo Trains', 'Vehicles', 'CHOO-CHOO STEAM TRAINS!', 'cute colorful steam locomotive chugging on shiny rails blowing puff clouds', 'train', 'chug', 'choo-choo'),
    ('speedy_airplanes', 'Flying Airplanes', 'Vehicles', 'HIGH FLYING AIRPLANES!', 'cute cartoon passenger airplane soaring through fluffy white clouds', 'airplane', 'soar', 'zoom-sky'),
    ('busy_helicopters', 'Rescue Helicopters', 'Vehicles', 'SPINNING HELICOPTERS!', 'cute bright yellow cartoon helicopter with spinning rotor blades', 'helicopter', 'spin', 'chop-chop'),
    ('mighty_bulldozers', 'Construction Bulldozers', 'Vehicles', 'MIGHTY BULLDOZERS!', 'cute yellow bulldozer scooping big pile of sand on construction site', 'bulldozer', 'push', 'rumble-rumble'),
    ('big_excavators', 'Digging Excavators', 'Vehicles', 'DIGGING EXCAVATORS!', 'cute orange excavator digging with long mechanical arm', 'excavator', 'dig', 'scoop-scoop'),
    ('garbage_truck', 'Clean Garbage Trucks', 'Vehicles', 'HELPFUL GARBAGE TRUCKS!', 'cute green recycling garbage truck picking up colorful bins', 'garbage truck', 'crush', 'clean-clean'),
    ('monster_trucks', 'Big Monster Trucks', 'Vehicles', 'GIANT MONSTER TRUCKS!', 'cute cartoon monster truck with huge bouncy tires jumping over dirt ramps', 'monster truck', 'bounce', 'vroom-vroom'),
    ('sailing_boats', 'Sailing Boats', 'Vehicles', 'SMOOTH SAILING BOATS!', 'cute wooden sailboat with colorful striped sails gliding on calm lake', 'boat', 'sail', 'rock-rock'),
    ('fast_submarines', 'Yellow Submarines', 'Vehicles', 'DIVING SUBMARINES!', 'cute bright yellow cartoon submarine exploring underwater reef', 'submarine', 'dive', 'blub-blub'),
    ('rocket_to_moon', 'Space Rockets', 'Vehicles', 'BLAST OFF SPACE ROCKETS!', 'cute colorful cartoon space rocket blasting off with fiery trail into stars', 'rocket', 'blast off', '3-2-1 blast'),
    ('tractor_on_farm', 'Green Farm Tractors', 'Vehicles', 'HARDWORKING TRACTORS!', 'cute bright green tractor rolling across sunny farmland with big wheels', 'tractor', 'chug', 'putt-putt'),
    ('delivery_vans', 'Friendly Mail Vans', 'Vehicles', 'FRIENDLY DELIVERY VANS!', 'cute white delivery van delivering wrapped gift packages to doorstep', 'delivery van', 'deliver', 'ding-dong'),

    # 5. Fruits & Vegetables (15)
    ('juicy_apples', 'Crunchy Red Apples', 'Fruits', 'SWEET CRUNCHY APPLES!', 'cute cartoon shiny red apple with green leaf smiling', 'apple', 'crunch', 'munch-munch'),
    ('sweet_bananas', 'Yellow Bananas', 'Fruits', 'SUNNY YELLOW BANANAS!', 'cute bright yellow banana cartoon peeling open smiling happily', 'banana', 'peel', 'yum-yum'),
    ('yummy_strawberries', 'Sweet Strawberries', 'Fruits', 'LITTLE RED STRAWBERRIES!', 'cute bright red strawberry with tiny green top and seeds smiling', 'strawberry', 'sweet', 'berry-berry'),
    ('juicy_oranges', 'Round Oranges', 'Fruits', 'BRIGHT ORANGE FRUITS!', 'cute juicy round orange fruit cartoon with orange slice', 'orange', 'squeeze', 'juicy-juicy'),
    ('tasty_grapes', 'Purple Grapes', 'Fruits', 'BUNCH OF PURPLE GRAPES!', 'cute cluster of glossy purple grapes smiling together', 'grapes', 'pluck', 'pop-pop'),
    ('watermelon_slices', 'Giant Watermelons', 'Fruits', 'COOL SUMMER WATERMELON!', 'cute slice of bright pink watermelon with black seeds and green rind smiling', 'watermelon', 'slice', 'slurp-slurp'),
    ('sweet_mangoes', 'Golden Mangoes', 'Fruits', 'DELICIOUS GOLDEN MANGOES!', 'cute ripe golden mango with sunny glow smiling', 'mango', 'sweet', 'tropical-yum'),
    ('blueberries_pop', 'Little Blueberries', 'Fruits', 'ROUND BLUEBERRY FRIENDS!', 'cute tiny round blue blueberries bouncing in wooden bowl', 'blueberry', 'bounce', 'round-round'),
    ('tropical_pineapples', 'Crown Pineapples', 'Fruits', 'SUNNY CROWN PINEAPPLES!', 'cute golden pineapple wearing funny sunglasses and leafy green crown', 'pineapple', 'dance', 'sweet-sour'),
    ('fuzzy_peaches', 'Soft Fuzzy Peaches', 'Fruits', 'SOFT SWEET PEACHES!', 'cute fuzzy pink and peach fruit blushing sweetly', 'peach', 'glow', 'soft-soft'),
    ('green_kiwi', 'Fuzzy Kiwi Fruits', 'Fruits', 'FUNNY FUZZY KIWIS!', 'cute slice of bright green kiwi fruit with tiny black seeds smiling', 'kiwi', 'slice', 'tangy-yum'),
    ('red_cherries', 'Twin Cherries', 'Fruits', 'TWIN RED CHERRIES!', 'cute pair of bright red cherries connected by green stem dancing', 'cherries', 'dance', 'pair-pair'),
    ('yellow_lemon', 'Zesty Lemons', 'Fruits', 'SMILEY YELLOW LEMONS!', 'cute bright yellow lemon with playful wink and citrus slice', 'lemon', 'zest', 'tangy-twist'),
    ('green_pears', 'Juicy Green Pears', 'Fruits', 'SWEET GREEN PEARS!', 'cute cartoon green pear with slender neck smiling gently', 'pear', 'bite', 'crisp-crisp'),
    ('sweet_papaya', 'Sunny Papayas', 'Fruits', 'TROPICAL SUNNY PAPAYAS!', 'cute ripe orange papaya cut open showing shiny seeds', 'papaya', 'smile', 'rich-yum'),

    # 6. Colors, Shapes, Numbers, Phonics (15)
    ('red_color_fun', 'The Color Red', 'Early Learning', 'DISCOVER COLOR RED!', 'cute 3D red fire truck, red strawberry, red balloon dancing together', 'red', 'bright', 'red-red-red'),
    ('blue_color_fun', 'The Color Blue', 'Early Learning', 'DISCOVER COLOR BLUE!', 'cute 3D blue ocean waves, blue butterfly, blue sky smiling', 'blue', 'calm', 'blue-blue-blue'),
    ('yellow_color_fun', 'The Color Yellow', 'Early Learning', 'DISCOVER COLOR YELLOW!', 'cute 3D yellow sunflower, yellow sun, yellow chick dancing', 'yellow', 'sunny', 'yellow-yellow'),
    ('green_color_fun', 'The Color Green', 'Early Learning', 'DISCOVER COLOR GREEN!', 'cute 3D green frog, green leaf, green tree swaying happily', 'green', 'fresh', 'green-green'),
    ('orange_color_fun', 'The Color Orange', 'Early Learning', 'DISCOVER COLOR ORANGE!', 'cute 3D orange tiger, orange pumpkin, orange carrot bouncing', 'orange', 'glow', 'orange-orange'),
    ('purple_color_fun', 'The Color Purple', 'Early Learning', 'DISCOVER COLOR PURPLE!', 'cute 3D purple grapes, purple flower, purple balloon floating', 'purple', 'royal', 'purple-purple'),
    ('pink_color_fun', 'The Color Pink', 'Early Learning', 'DISCOVER COLOR PINK!', 'cute 3D pink flamingo, pink blossom, pink cotton candy smiling', 'pink', 'sweet', 'pink-pink-pink'),
    ('shapes_circle_round', 'Round Circles', 'Early Learning', 'ROUND ROLLING CIRCLES!', 'cute smiling circle shape rolling like a ball and bicycle wheel', 'circle', 'roll', 'round-and-round'),
    ('shapes_square_four', 'Four-Sided Squares', 'Early Learning', 'PERFECT SQUARE SHAPES!', 'cute smiling square block with four equal sides dancing like a gift box', 'square', 'step', 'four-four'),
    ('shapes_triangle_three', 'Pointy Triangles', 'Early Learning', 'POINTY TRIANGLE SHAPES!', 'cute cartoon triangle shaped like a pizza slice and mountain tip', 'triangle', 'point', 'three-sides'),
    ('shapes_star_shining', 'Five Point Stars', 'Early Learning', 'TWINKLE SHINING STARS!', 'cute golden five pointed star twinkling with glowing sparkle dust', 'star', 'twinkle', 'twinkle-sparkle'),
    ('numbers_one_to_five', 'Count 1 to 5', 'Early Learning', 'COUNT NUMBERS 1 TO 5!', 'cute colorful 3D numbers 1 2 3 4 5 hopping on wooden blocks', 'numbers', 'count', '1-2-3-4-5'),
    ('numbers_six_to_ten', 'Count 6 to 10', 'Early Learning', 'COUNT NUMBERS 6 TO 10!', 'cute colorful 3D numbers 6 7 8 9 10 marching in a joyful parade', 'numbers', 'march', '6-7-8-9-10'),
    ('phonics_a_to_d', 'Phonics A B C D', 'Early Learning', 'PHONICS SOUNDS A B C D!', 'cute 3D letters A B C D holding Apple Ball Cat Dog', 'phonics', 'sound', 'ah-buh-cuh-duh'),
    ('phonics_e_to_h', 'Phonics E F G H', 'Early Learning', 'PHONICS SOUNDS E F G H!', 'cute 3D letters E F G H holding Elephant Fish Grape Hat', 'phonics', 'cheer', 'eh-fuh-guh-huh'),

    # 7. Good Habits (10)
    ('brush_teeth_smile', 'Brush Your Teeth', 'Good Habits', 'BRUSH YOUR TEETH CLEAN!', 'cute cartoon toddler and friendly lion brushing teeth with bubbly toothbrush', 'brushing', 'brush', 'brush-brush-brush'),
    ('wash_hands_soap', 'Wash Your Hands', 'Good Habits', 'WASH WASH YOUR HANDS!', 'cute little hands lathered with rainbow soap bubbles under running tap', 'washing', 'lather', 'scrub-scrub-scrub'),
    ('bathtime_bubble_fun', 'Bathtime Bubbles', 'Good Habits', 'SPLASHY BATHTIME FUN!', 'cute toddler in warm bathtub playing with yellow rubber ducky and bubbles', 'bath', 'splash', 'splish-splash-bubble'),
    ('bedtime_sleepy_stars', 'Bedtime Lullaby', 'Good Habits', 'TIME FOR SWEET SLEEP!', 'cute sleepy teddy bear tucked under warm starry blanket yawning', 'bedtime', 'yawn', 'sleep-tight'),
    ('say_please_thank_you', 'Magic Manners Words', 'Good Habits', 'PLEASE AND THANK YOU!', 'cute cartoon bunny giving an apple saying please and thank you with hearts', 'manners', 'polite', 'please-thank-you'),
    ('clean_up_toys', 'Clean Up Toys Song', 'Good Habits', 'CLEAN UP TOY TIME!', 'cute smiling toy box with toys jumping happily into their cubbies', 'clean up', 'tidy', 'tidy-tidy-tidy'),
    ('healthy_eating_veggies', 'Eat Healthy Veggies', 'Good Habits', 'YUMMY GREEN VEGGIES!', 'cute cartoon carrot, broccoli, and tomato smiling on a clean plate', 'veggies', 'grow strong', 'crunch-crunch-crunch'),
    ('drink_fresh_water', 'Drink Clean Water', 'Good Habits', 'FRESH COOL WATER!', 'cute cartoon water glass smiling with water droplets wearing athletic headband', 'water', 'sip', 'gulp-gulp-refresh'),
    ('sharing_with_friends', 'Sharing is Caring', 'Good Habits', 'SHARING WITH FRIENDS!', 'two cute cartoon animals happily sharing a colorful box of crayons', 'sharing', 'care', 'one-for-you'),
    ('put_on_shoes', 'Putting On Shoes', 'Good Habits', 'PUTTING ON MY SHOES!', 'cute colorful sneakers with laces tying up smiling ready to run outdoors', 'shoes', 'tie', 'tie-tie-walk'),

    # 8. Nature, Seasons & Weather (10)
    ('sunny_day_warmth', 'Mr. Golden Sun', 'Nature & Weather', 'SUNNY SUNNY DAY!', 'cute smiling cartoon sun wearing shades shining bright rays over green hills', 'sun', 'shine', 'sunny-warm'),
    ('rainy_day_boots', 'Puddle Jump Rainy Day', 'Nature & Weather', 'SPLASHY RAIN BOOTS!', 'cute cartoon frog wearing yellow raincoat jumping in rain puddles with umbrella', 'rain', 'puddle', 'drip-drop-splash'),
    ('snowy_winter_fun', 'Snowman Winter Fun', 'Nature & Weather', 'HAPPY SNOWY WINTER!', 'cute cartoon snowman with carrot nose and red scarf smiling in falling snowflakes', 'snow', 'chill', 'brrr-snow'),
    ('autumn_falling_leaves', 'Colorful Fall Leaves', 'Nature & Weather', 'AUTUMN FALLING LEAVES!', 'cute cartoon red and golden maple leaves dancing down in gentle breeze', 'autumn', 'swirl', 'flutter-swish'),
    ('spring_blooming_flowers', 'Sweet Spring Flowers', 'Nature & Weather', 'SPRINGTIME FLOWERS BLOOM!', 'cute colorful tulips and daisies blooming open smiling at passing bumblebee', 'spring', 'bloom', 'smell-so-sweet'),
    ('rainbow_after_rain', 'Seven Color Rainbow', 'Nature & Weather', 'MAGICAL SKY RAINBOW!', 'cute bright arched rainbow shining in blue sky with fluffy white cloud ends', 'rainbow', 'arch', 'red-to-violet'),
    ('sparkly_night_sky', 'Night Sky Moon & Stars', 'Nature & Weather', 'TWINKLE NIGHT SKY!', 'cute smiling crescent moon resting on soft cloud surrounded by glowing stars', 'moon', 'glow', 'nighty-night'),
    ('busy_honey_bees', 'Busy Honey Bees', 'Nature & Weather', 'BUZZING HONEY BEES!', 'cute fuzzy cartoon bumblebee collecting nectar from big yellow sunflower', 'bee', 'buzz', 'bzz-bzz-honey'),
    ('flutter_butterflies', 'Colorful Butterflies', 'Nature & Weather', 'PRETTY BUTTERFLIES!', 'cute pastel rainbow butterfly fluttering wings over field of clover', 'butterfly', 'flutter', 'flap-flap-soar'),
    ('tall_green_trees', 'Mighty Green Trees', 'Nature & Weather', 'TALL FOREST TREES!', 'cute cartoon oak tree with leafy crown sheltering singing bird nest', 'tree', 'grow', 'strong-and-tall'),

    # 9. Dinosaurs (5)
    ('friendly_t_rex', 'Friendly Baby T-Rex', 'Dinosaurs', 'BABY T-REX STOMP!', 'cute chubby green cartoon baby T-rex stomping happily in prehistoric jungle', 'T-rex', 'stomp', 'stomp-stomp-roar'),
    ('long_neck_brachio', 'Tall Brachiosaurus', 'Dinosaurs', 'TALL LONG-NECK DINO!', 'cute friendly blue long-neck dinosaur reaching tall palm tree for coconuts', 'long neck', 'reach', 'tall-gentle'),
    ('triceratops_horns', 'Three-Horn Triceratops', 'Dinosaurs', 'THREE-HORN TRICERATOPS!', 'cute orange baby triceratops with friendly round horns smiling', 'triceratops', 'nudge', 'charge-cheer'),
    ('flying_pterodactyl', 'Flying Pterodactyl', 'Dinosaurs', 'FLYING PTERODACTYLS!', 'cute cartoon pterodactyl with wide wings gliding over volcanic mountain peaks', 'pterodactyl', 'glide', 'swoop-swoop'),
    ('steogosaurus_plates', 'Plated Stegosaurus', 'Dinosaurs', 'BUMPY STEGOSAURUS!', 'cute purple baby stegosaurus with colorful diamond plates on its back', 'stegosaurus', 'swish', 'bumpy-bump'),

    # 10. Community Helpers (5)
    ('friendly_doctor', 'Helpful Doctors', 'Community Helpers', 'HELPFUL DOCTORS CARE!', 'cute friendly cartoon doctor with stethoscope smiling and checking heartbeat', 'doctor', 'listen', 'thump-thump-good'),
    ('brave_firefighter', 'Brave Firefighters', 'Community Helpers', 'BRAVE FIREFIGHTERS!', 'cute cartoon firefighter in yellow coat and helmet holding water hose smiling', 'firefighter', 'spray', 'whoosh-water'),
    ('kind_teacher', 'Wonderful Teachers', 'Community Helpers', 'OUR KIND TEACHERS!', 'cute friendly cartoon teacher holding colorful storybook reading to smiling animal pupils', 'teacher', 'teach', 'read-and-learn'),
    ('busy_builder', 'Busy Construction Worker', 'Community Helpers', 'BUSY BUILDERS BUILD!', 'cute cartoon builder in hardhat and toolbelt hammering wooden block', 'builder', 'build', 'tap-tap-hammer'),
    ('caring_vet', 'Animal Pet Vets', 'Community Helpers', 'CARING ANIMAL VETS!', 'cute cartoon veterinarian bandaging little puppy paw with gentle smile', 'veterinarian', 'heal', 'better-soon')
]

# Additional 60 diverse topics to reach 160+
extra_60 = [
    ('otter_river', 'River Otters', 'Nature & Weather', 'SWIMMING RIVER OTTERS!', 'cute playful river otter floating on back holding small pebble', 'otter', 'splash', 'splash-splash'),
    ('beaver_builder', 'Busy Beavers', 'Nature & Weather', 'BUSY BUILDER BEAVERS!', 'cute cartoon beaver with flat tail building stick dam on forest stream', 'beaver', 'build', 'tap-tap-wood'),
    ('alpaca_wool', 'Fluffy Alpacas', 'Farm Animals', 'FLUFFY SOFT ALPACAS!', 'cute fluffy baby alpaca with sweet smile in sunny mountain meadow', 'alpaca', 'hum', 'hum-hum'),
    ('peacock_feathers', 'Proud Peacocks', 'Birds', 'MAGICAL TAIL PEACOCKS!', 'cute colorful peacock spreading beautiful turquoise and green feather fan', 'peacock', 'strut', 'fan-fan'),
    ('pelican_catch', 'Big Beak Pelicans', 'Birds', 'BIG BEAK PELICANS!', 'cute friendly cartoon pelican gliding over sparkling harbor water', 'pelican', 'glide', 'scoop-fish'),
    ('woodpecker_tap', 'Tapping Woodpeckers', 'Birds', 'TAPPING WOODPECKERS!', 'cute cartoon woodpecker gently tapping tree trunk with rhythmic smile', 'woodpecker', 'tap', 'tap-tap-tap'),
    ('hummingbird_sweet', 'Tiny Hummingbirds', 'Birds', 'TINY FAST HUMMINGBIRDS!', 'cute iridescent hummingbird sipping sweet nectar from pink orchid', 'hummingbird', 'hover', 'whir-whir'),
    ('swan_lake', 'Graceful White Swans', 'Birds', 'GRACEFUL WHITE SWANS!', 'cute elegant white swan gliding smoothly across glassy pond with water lilies', 'swan', 'glide', 'gentle-swim'),
    ('owl_hoot', 'Wise Night Owls', 'Birds', 'WISE FRIENDLY OWLS!', 'cute chubby baby owl perched on moonlit branch with big golden eyes', 'owl', 'blink', 'hoo-hoo'),
    ('chameleon_colors', 'Color Changing Chameleons', 'Wild Animals', 'COLORFUL CHAMELEONS!', 'cute cartoon chameleon changing into rainbow colors on green jungle vine', 'chameleon', 'blend', 'color-shift'),
    ('iguana_bask', 'Sunny Green Iguanas', 'Wild Animals', 'SUNNY GREEN IGUANAS!', 'cute friendly green iguana sunbathing on warm smooth rock', 'iguana', 'bask', 'warm-warm'),
    ('platypus_paddle', 'Curious Platypus', 'Wild Animals', 'CURIOUS LITTLE PLATYPUS!', 'cute baby platypus with soft duck bill paddling in clear mountain creek', 'platypus', 'paddle', 'splash-paddle'),
    ('badger_burrow', 'Striped Forest Badgers', 'Wild Animals', 'STRIPED FOREST BADGERS!', 'cute cartoon badger with black and white facial stripes peeking from burrow', 'badger', 'dig', 'snuffle-snuffle'),
    ('raccoon_wash', 'Playful Raccoons', 'Wild Animals', 'CLEVER MASKED RACCOONS!', 'cute fluffy raccoon with dark mask washing shiny apple in brook', 'raccoon', 'wash', 'rub-a-dub'),
    ('meerkat_lookout', 'Standing Meerkats', 'Wild Animals', 'ALERT STANDING MEERKATS!', 'cute friendly meerkat family standing up on hind legs looking around savanna', 'meerkat', 'peep', 'look-look'),
    ('walrus_tusk', 'Gentle Tusk Walrus', 'Ocean Life', 'GENTLE GIANT WALRUS!', 'cute cartoon walrus with round whiskers resting on snowy iceberg', 'walrus', 'clap', 'clack-clack'),
    ('narwhal_horn', 'Unicorn Narwhals', 'Ocean Life', 'UNICORN OF THE SEA!', 'cute friendly pastel blue narwhal with spiral horn breaching crystal arctic waters', 'narwhal', 'dive', 'whoosh-spiral'),
    ('manatee_gentle', 'Gentle Sea Cows', 'Ocean Life', 'GENTLE SEA MANATEES!', 'cute round gray manatee swimming slowly among lush green sea grasses', 'manatee', 'glide', 'swish-slow'),
    ('manta_ray_glide', 'Gliding Manta Rays', 'Ocean Life', 'GLIDING MANTA RAYS!', 'cute smiling manta ray gliding gracefully through sun-drenched lagoon', 'manta ray', 'soar', 'wave-wave'),
    ('crab_scuttle', 'Clicky Sand Crabs', 'Ocean Life', 'SCUTTLING SAND CRABS!', 'cute bright red cartoon crab with round claws scuttling across sunny sandy beach', 'crab', 'click', 'snip-snap'),
    ('lobster_wave', 'Friendly Blue Lobsters', 'Ocean Life', 'FRIENDLY SEA LOBSTERS!', 'cute cartoon blue lobster waving friendly antennae in coral cove', 'lobster', 'wave', 'bubble-bubble'),
    ('puffin_cliff', 'Colorful Beak Puffins', 'Birds', 'COLORFUL BEAK PUFFINS!', 'cute cartoon puffin bird with bright orange beak standing on cliffside with yellow flowers', 'puffin', 'flap', 'waddle-waddle'),
    ('flamingo_balance', 'Balancing Flamingos', 'Birds', 'BALANCING PINK FLAMINGOS!', 'cute graceful pink flamingo balancing on one slender leg in calm salt lake', 'flamingo', 'balance', 'tiptoe-pink'),
    ('eagle_soar', 'Soaring Golden Eagles', 'Birds', 'SOARING MOUNTAIN EAGLES!', 'cute friendly cartoon baby eagle soaring proudly above snowy mountain peaks', 'eagle', 'soar', 'glide-high'),
    ('toucan_beak', 'Rainbow Beak Toucans', 'Birds', 'RAINBOW BEAK TOUCANS!', 'cute tropical toucan with oversized banana yellow beak perched on rainforest vine', 'toucan', 'peck', 'fruit-bite'),
    ('sloth_hang', 'Happy Slow Sloths', 'Wild Animals', 'SWEET HANGING SLOTHS!', 'cute smiling brown sloth hanging upside down peacefully from mossy branch', 'sloth', 'sway', 'slow-gentle'),
    ('antelope_leap', 'Graceful Antelopes', 'Wild Animals', 'GRACEFUL LEAPING ANTELOPES!', 'cute baby gazelle antelope leaping lightly across golden grassland', 'antelope', 'bound', 'leap-leap'),
    ('yak_mountain', 'Shaggy Mountain Yaks', 'Farm Animals', 'SHAGGY MOUNTAIN YAKS!', 'cute friendly shaggy yak with warm curved horns in snowy valley', 'yak', 'march', 'crunch-snow'),
    ('llama_pack', 'Playful Mountain Llamas', 'Farm Animals', 'CHEERFUL PACK LLAMAS!', 'cute fluffy llama wearing colorful woven blanket and pom-poms', 'llama', 'trot', 'step-step'),
    ('donkey_bray', 'Gentle Little Donkeys', 'Farm Animals', 'GENTLE SWEET DONKEYS!', 'cute gray baby donkey with soft fuzzy ears trotting along country lane', 'donkey', 'trot', 'hee-haw'),

    ('piano_keys', 'Tinkling Piano Keys', 'Music', 'PLAY THE PIANO KEYS!', 'cute cartoon upright wooden piano with smiling white and black keys dancing', 'piano', 'play', 'ding-dong-chime'),
    ('guitar_strum', 'Acoustic Guitars', 'Music', 'STRUM THE SWEET GUITAR!', 'cute smiling wooden acoustic guitar with colorful strings playing melodies', 'guitar', 'strum', 'strum-strum'),
    ('drums_beat', 'Bouncy Drum Beats', 'Music', 'BOOM BOOM GOES THE DRUM!', 'cute colorful snare drum with smiling sticks tapping happy beats', 'drum', 'beat', 'boom-boom-tat'),
    ('trumpet_toot', 'Shiny Brass Trumpets', 'Music', 'TOOT TOOT SHINY TRUMPET!', 'cute polished golden brass trumpet blowing colorful musical note sparkles', 'trumpet', 'blow', 'toot-toot-ta'),
    ('violin_sweet', 'Gentle Sweet Violins', 'Music', 'SWEET SINGING VIOLINS!', 'cute miniature brown violin with elegant bow playing gentle lullaby notes', 'violin', 'bow', 'la-la-sweet'),
    ('flute_whistle', 'Silver Magic Flutes', 'Music', 'SWEET SILVER FLUTES!', 'cute shiny silver flute floating with soft musical breeze and flower petals', 'flute', 'whistle', 'sweet-song'),
    ('xylophone_rainbow', 'Rainbow Xylophones', 'Music', 'PLAY THE RAINBOW XYLOPHONE!', 'cute colorful rainbow xylophone with smiling wooden mallets striking bright bars', 'xylophone', 'strike', 'ting-ting-plink'),
    ('tambourine_shake', 'Jingle Tambourines', 'Music', 'SHAKE THE TAMBOURINE!', 'cute round wooden tambourine with silver jingles shaking in rhythm', 'tambourine', 'shake', 'jingle-jangle'),
    ('harp_strings', 'Golden Angelic Harps', 'Music', 'MAGIC GOLDEN HARPS!', 'cute classical golden harp with glowing strings resonating in dreamy cloudland', 'harp', 'pluck', 'twinkle-melody'),
    ('accordion_squeeze', 'Bouncy Accordions', 'Music', 'BOUNCY ACCORDION FUN!', 'cute vintage red accordion squeezing in and out with happy folk music notes', 'accordion', 'squeeze', 'hum-pa-pa'),

    ('happy_eyes', 'Our Seeing Eyes', 'Body Parts', 'TWO EYES TO SEE THE WORLD!', 'cute smiling toddler pointing to big curious sparkling eyes with magnifying glass', 'eyes', 'blink', 'look-around'),
    ('listening_ears', 'Our Listening Ears', 'Body Parts', 'TWO EARS TO HEAR SOUNDS!', 'cute cartoon toddler cupping little ear listening to chirping bird on branch', 'ears', 'hear', 'listen-listen'),
    ('smiling_mouth', 'Our Smiling Mouth', 'Body Parts', 'A BIG BRIGHT HAPPY SMILE!', 'cute cheerful toddler smiling with healthy clean teeth and rosy cheeks', 'mouth', 'smile', 'giggle-laugh'),
    ('clever_nose', 'Our Sniffing Nose', 'Body Parts', 'A NOSE TO SMELL FLOWERS!', 'cute toddler gently sniffing fragrant red rose flower smiling happily', 'nose', 'sniff', 'sniff-sniff'),
    ('clapping_hands', 'Two Clapping Hands', 'Body Parts', 'TWO HANDS CLAP CLAP CLAP!', 'two cute little toddler hands clapping together with star sparkles', 'hands', 'clap', 'clap-clap-clap'),
    ('stomping_feet', 'Two Stomping Feet', 'Body Parts', 'TWO FEET STOMP STOMP STOMP!', 'cute little toddler feet in colorful sneakers jumping joyfully on grass', 'feet', 'stomp', 'tap-tap-step'),
    ('ten_little_fingers', 'Ten Little Fingers', 'Body Parts', 'TEN WIGGLY LITTLE FINGERS!', 'ten cute wiggling toddler fingers holding colorful finger paints', 'fingers', 'wiggle', 'wiggle-wiggle'),
    ('ten_little_toes', 'Ten Little Toes', 'Body Parts', 'TEN SWEET LITTLE TOES!', 'ten cute baby toes wiggling playfully on soft plush rug', 'toes', 'wiggle', 'tickle-tickle'),

    ('loving_mommy', 'Loving Mommy', 'Family', 'WE LOVE OUR MOMMY DEAR!', 'cute cartoon mama bear hugging sweet baby cub with warm hearts around', 'mommy', 'hug', 'love-love-hug'),
    ('caring_daddy', 'Strong Caring Daddy', 'Family', 'DADDY IS OUR HERO!', 'cute friendly daddy lion giving little lion cub piggyback ride smiling', 'daddy', 'lift', 'up-up-we-go'),
    ('sweet_grandma', 'Sweet Gentle Grandma', 'Family', 'GRANDMA S BAKING COOKIES!', 'cute cartoon granny sheep in spectacles giving warm cookies to little lambs', 'grandma', 'bake', 'cookie-yum'),
    ('wise_grandpa', 'Storytelling Grandpa', 'Family', 'GRANDPA S WONDERFUL STORIES!', 'cute cartoon grandpa turtle with cozy sweater reading picture book to baby turtles', 'grandpa', 'read', 'once-upon-a-time'),
    ('baby_brother', 'Sweet Baby Brother', 'Family', 'OUR CUTE BABY BROTHER!', 'cute little baby boy in blue onesie giggling with rattle toy', 'brother', 'laugh', 'giggle-play'),
    ('baby_sister', 'Sweet Baby Sister', 'Family', 'OUR CUTE BABY SISTER!', 'cute little baby girl in pink bib laughing with wooden alphabet blocks', 'sister', 'smile', 'coo-coo'),
    ('best_friends_forever', 'Best Friends Together', 'Family', 'BEST FRIENDS PLAY TOGETHER!', 'cute puppy and kitten sitting side by side holding hands watching sunset', 'friends', 'play', 'together-fun'),

    ('space_planet_earth', 'Our Planet Earth', 'Space', 'BEAUTIFUL PLANET EARTH!', 'cute smiling planet earth with blue oceans and green continents floating in starry cosmos', 'Earth', 'spin', 'round-world'),
    ('space_golden_sun', 'The Mighty Sun', 'Space', 'OUR WARM GOLDEN SUN!', 'cute beaming cartoon sun with glowing crown of light warming orbiting planets', 'sun', 'shine', 'glow-warm'),
    ('space_silver_moon', 'The Glowing Moon', 'Space', 'OUR SWEET SILVER MOON!', 'cute cratered moon smiling gently with sleeping cap in dark star-filled space', 'moon', 'beam', 'night-glow'),
    ('space_red_mars', 'The Red Planet Mars', 'Space', 'THE RED PLANET MARS!', 'cute friendly rusty red planet Mars with tiny robotic rover waving antenna', 'Mars', 'orbit', 'red-planet'),
    ('space_ringed_saturn', 'Ringed Planet Saturn', 'Space', 'MAGICAL RINGED SATURN!', 'cute golden striped planet Saturn with sparkling rainbow planetary rings spinning', 'Saturn', 'spin', 'ring-around')
]

all_specs = categories_data + extra_60
topics_150 = []

for i, (slug_base, name, cat, hook, prompt_base, subj, action, sfx) in enumerate(all_specs):
    slug = f"{slug_base}"
    title = f"Learn {name}"
    yt_title = f"{name} Song for Kids! 🎵 | 3D Pixar Animation | Tiny Tunes World #Shorts"
    desc = f"""Sing along with {name} in this fun educational toddler rhyme by Tiny Tunes World!
Learn about {subj}s and sing together with high-quality 3D Pixar visuals and catchy studio melodies!

🔔 Subscribe to Tiny Tunes World for daily toddler learning rhymes!

#TinyTunesWorld #{cat.replace(' ', '')} #{slug_base} #KidsSongs #NurseryRhymes #ToddlerLearning #Shorts"""
    
    tags = [slug_base.replace('_', ' '), name.lower(), cat.lower(), "kids songs", "nursery rhymes", "tiny tunes world", "shorts"]
    
    song_lyrics = f"""##
Here comes the happy {subj} today!
Look how the {subj} loves to play!
With a joyful sound and a happy cheer!
Singing sweet melodies loud and clear!

{sfx.capitalize()}, {sfx}, hip hip hooray!
Tiny Tunes World loves {name.lower()} every day!
##"""

    scenes = [
        {"text": f"Here comes the happy {subj} today!", "prompt": f"{prompt_base}, Pixar Disney style, soft warm morning lighting, colorful playful background, 9:16 portrait"},
        {"text": f"Look how the {subj} loves to play!", "prompt": f"{prompt_base} dancing joyfully, Pixar 3D render, vibrant storybook meadow, 9:16 portrait"},
        {"text": f"With a joyful sound and a happy cheer!", "prompt": f"{prompt_base} smiling wide with sparkling eyes, Pixar style, soft volumetric cinematic sunlight, 9:16 portrait"},
        {"text": f"{sfx.capitalize()}! Tiny Tunes World loves {name.lower()}!", "prompt": f"{prompt_base} celebrating with confetti and musical notes, Pixar 3D masterpiece, 9:16 portrait"}
    ]

    topics_150.append({
        "id": i + 1,
        "slug": slug,
        "category": cat,
        "title": title,
        "hook": hook,
        "yt_title": yt_title,
        "description": desc,
        "tags": tags,
        "song_lyrics": song_lyrics,
        "scene_durations": [5.5, 6.0, 6.0, 13.34],
        "scenes": scenes
    })

print(f"Total structured topics generated: {len(topics_150)}")

out_files = [
    BASE_DIR / "topics_catalog.json",
    BASE_DIR / "channels" / "tinytunes" / "topics_catalog.json"
]

for out_f in out_files:
    out_f.parent.mkdir(parents=True, exist_ok=True)
    with open(out_f, "w", encoding="utf-8") as f:
        json.dump(topics_150, f, indent=2, ensure_ascii=False)
    print(f"✅ Successfully saved {len(topics_150)} topics to {out_f.name}")
