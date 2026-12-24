import json
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")

CATEGORIES = {
    "Classic Nursery Rhymes": [
        "Wheels on the Bus Go Round and Round", "Five Little Monkeys Jumping on the Bed", "Twinkle Twinkle Little Star Bedtime Lullaby",
        "Old MacDonald Had a Farm", "Baa Baa Black Sheep Have You Any Wool", "Humpty Dumpty Sat on a Wall",
        "Itsy Bitsy Spider Climbing Up the Spout", "Bingo Was His Name-O", "If You're Happy and You Know It Clap Hands",
        "Head Shoulders Knees and Toes Dance", "Johny Johny Yes Papa Eating Sugar", "Row Row Row Your Boat Gently Down the Stream",
        "Hickory Dickory Dock Mouse Ran Up Clock", "Mary Had a Little Lamb Whose Fleece Was White", "Jack and Jill Went Up the Hill",
        "Rain Rain Go Away Come Again Another Day", "London Bridge is Falling Down", "This Little Piggy Went to Market",
        "Miss Polly Had a Dolly Who Was Sick", "Little Bo Peep Has Lost Her Sheep", "Hot Cross Buns One a Penny",
        "Three Blind Mice See How They Run", "Ding Dong Bell Pussy's in the Well", "Pat-a-Cake Baker's Man Bake Me Cake",
        "Ring Around the Rosie Pocket Full of Posies", "Hey Diddle Diddle Cow Jumped Over Moon", "Sing a Song of Sixpence Pocket Full of Rye",
        "Pop Goes the Weasel All Around Cobbler Bench", "Rock-a-Bye Baby on the Tree Top", "Teddy Bear Teddy Bear Turn Around",
        "Doctor Foster Went to Gloucester in Shower", "Polly Put the Kettle On We'll All Have Tea", "The Muffin Man Who Lives on Drury Lane",
        "There Was an Old Woman Who Lived in Shoe", "Simple Simon Met a Pieman Going to Fair", "Pease Porridge Hot Pease Porridge Cold",
        "Lavender's Blue Dilly Dilly", "Oh Where Oh Where Has My Little Dog Gone", "Cobbler Cobbler Mend My Shoe",
        "Yankee Doodle Went to Town Riding on Pony"
    ],
    "Numbers & Counting Adventures": [
        "Numbers Counting Song 1 to 10 for Toddlers", "Counting Numbers 1 to 20 with Cute Baby Animals", "Learn to Count 1 to 100 Rocket Launch",
        "Five Little Ducks Went Swimming One Day", "Ten in the Bed and the Little One Said Roll Over", "Counting Colorful Balloons Pop Song",
        "Learn 3D Shapes Circle Square Triangle Dance", "Counting Sweet Apples on the Magic Tree", "Fruit Counting Circus 1 2 3 4 5",
        "Count the Dinosaur Eggs Hatching Fun", "Skip Counting by 2s Playground Song", "Skip Counting by 5s High Five Dance",
        "Skip Counting by 10s Super Train", "Counting Monster Truck Big Wheels", "Counting Little Starfish in the Ocean",
        "One Two Buckle My Shoe Three Four Shut the Door", "Five Little Speckled Frogs on a Log", "Counting Colorful Cupcakes Sweet Party",
        "Number Train Chugga Chugga Counting Fun", "Counting Cute Puppies Playing in the Park"
    ],
    "Alphabet & Phonics Fun": [
        "ABC Phonics Dance Song with Cute Animals", "Letter A to Z Sound Train Adventure", "Learn Phonics Letter A is for Apple",
        "Learn Phonics Letter B is for Bouncing Ball", "Learn Phonics Letter C is for Cute Cat", "Alphabet Superhero Action Rhyme",
        "Vowels Song A E I O U Phonics Disco", "Upper and Lower Case ABC Match Dance", "Phonics Safari Finding Hidden Letters",
        "Magic ABC Spelling Balloon Pop", "Sing the Alphabet Song Backwards Z to A", "Phonics Word Family AT Cat Bat Hat",
        "Phonics Word Family AN Pan Can Van", "Phonics Word Family IG Pig Big Dig", "Phonics Word Family OP Hop Pop Top",
        "Animal Alphabet Zoo from Alligator to Zebra", "Dancing Letters ABC Runway Show", "Underwater Alphabet Bubble Pop",
        "Dinosaur ABC Roaring Letter Sounds", "Musical Phonics Instrument Song"
    ],
    "Vehicles & Construction Machines": [
        "Fire Truck Siren Rescue Song Wee-Woo", "Excavator Digger Scooping Dirt Dance", "Big Wheels Monster Truck Jump Rally",
        "Garbage Truck Recycling Song Clean City", "Police Car Siren on Patrol Chase", "Bulldozer Pushing Big Rocks Song",
        "Choo-Choo Steam Train Mountain Ride", "Concrete Mixer Swirling Cement Song", "Ambulance Emergency Rescue Song",
        "Yellow School Bus Morning Journey", "Giant Airplane Flying Through Clouds", "Submarine Diving Deep Ocean Adventure",
        "Tow Truck Towing Broken Cars Song", "Tractor Plowing Green Farm Fields", "Helicopter Whirly Bird Sky Patrol",
        "Race Car Zooming on Speedway Track", "Sailboat Sailing on Ocean Waves", "Rocket Ship Countdown 3 2 1 Blast Off",
        "Dump Truck Hauling Heavy Sand Song", "Forklift Lifting Big Toy Boxes"
    ],
    "Animals, Dinosaurs & Nature": [
        "T-Rex Stomping Dinosaur Dance Song", "Baby Shark and Family Ocean Dance", "Jungle Animals Safari Roar & March",
        "Cute Farm Animals and Their Sounds", "Playful Dolphins Jumping in Ocean Waves", "Little Penguin Waddle Dance on Ice",
        "Happy Little Monkeys Swinging in Jungle", "Buzzing Honey Bee Flower Garden Song", "Hungry Caterpillar Fruit Eating Song",
        "Gentle Lion King of Savannah Lullaby", "Sleepy Sloth Slow Motion Dance", "Elephant Water Spray Bath Party",
        "Giraffe Reaching High Tree Leaves Song", "Hopping Kangaroo Outback Adventure", "Panda Bear Munching Bamboo Forest",
        "Night Owl Hooting in Starry Forest", "Ocean Coral Reef Rainbow Fish Swim", "Froggy Jumping on Water Lily Pads",
        "Butterfly Fluttering Wings Color Dance", "Puppy and Kitten Friendship Song"
    ],
    "Toddler Habits, Routines & Health": [
        "Brush Your Teeth Sparkle Clean Song", "Potty Training Victory I Can Go to Potty", "Tidy Up Time Clean Up the Toys 1 2 3",
        "Bath Time Bubbles Splash and Wash Song", "Wash Your Hands Germs Go Away Song", "Eat Your Healthy Yummy Veggies Song",
        "Put on Your Shoes and Socks Fast Dance", "Bedtime Lullaby Sweet Dreams Little One", "Morning Sunshine Wake Up Stretches",
        "Saying Please and Thank You Magic Words", "Sharing Toys with Friends Makes Us Happy", "Nap Time Cozy Blanket Soft Lullaby",
        "Drinking Water Stay Fresh and Strong", "Combing Your Hair Looking Bright and Neat", "Getting Dressed for School Song",
        "Sunscreen Protection Beach Day Song", "Cough and Sneeze in Your Elbow Song", "Going to Doctor Owls Friendly Checkup",
        "Healthy Yummy Fruit Salad Party", "Nighty Night Moon Goodnight Bedroom"
    ],
    "Sensory, Movement & Action Dances": [
        "Freeze Dance Challenge Don't Move", "Floor is Lava Jumping on Cushions", "The Hokey Pokey Turn Yourself Around",
        "Simon Says Touch Your Toes Action Game", "Animal Jump Workout Kangaroo & Frog", "Fast and Slow Running & Walking Game",
        "Clap Your Hands Stomp Your Feet Rhythm", "Wiggle Wiggle Shake Shake Dance Party", "Robot Mechanical Beep Bop Dance",
        "Superhero Flying Motion Action Song", "Tiptoe Quietly Like a Little Mouse", "Spin in Circles Gentle Carousel Dance",
        "Reach Up High Touch the Ceiling Stretches", "Balloon Floating Breathing Calm Exercise", "Rainbow Color Hopscotch Jumping Fun",
        "Pop the Floating Bubbles Action Game", "Rowing in the Canoe Arm Workout", "Jumping Jacks Energy Burner for Toddlers",
        "Marching Band Drum Beat Parade", "Sleepy Stretches Cozy Wind Down"
    ],
    "Brain Games, Colors & Interactive Quizzes": [
        "Guess the Animal Sound Audio Quiz", "Find the Odd Baby Animal Visual Game", "What Color is Missing Rainbow Reveal",
        "Mystery Toy Box Opening Surprise", "Match the Animal to Its Shadow Game", "Fruit or Vegetable Sorting Game",
        "Big and Small Elephant vs Mouse Quiz", "Hot or Cold Ice Cream vs Fire Quiz", "Day or Night Sun vs Moon Game",
        "Which Shape Fits in the Puzzle Hole", "Count the Hidden Stars in the Sky", "Color Mixing Magic Red + Blue = Purple",
        "Spot the Difference Two Cute Pictures", "Whose Footprint is This Dinosaur Quiz", "Sink or Float Water Science Game",
        "Match the Mother Animal to Her Baby", "Sorting Toys by Color Red Blue Yellow", "Fastest Vehicle Rocket vs Turtle Quiz",
        "Musical Instrument Sound Guessing Game", "Happy or Sad Emotional Faces Quiz"
    ]
}

def generate_1000_topics():
    topics = []
    topic_id = 1
    
    # 1. First populate all primary base topics
    for cat, titles in CATEGORIES.items():
        for t in titles:
            topics.append({
                "id": topic_id,
                "title": f"{t}! 🎶🦕 #TinyTunesWorld",
                "clean_topic": t,
                "category": cat,
                "hook": f"Can you sing along to {t.split()[0]}? Let's go!",
                "tags": ["Tiny Tunes World", cat.lower(), "nursery rhymes", "kids songs", "toddler learning", "shorts", "reels"],
                "status": "pending",
                "posted_at": None
            })
            topic_id += 1
            
    # 2. Generate thematic variants and high-CTR keyword combinations up to exactly 1,000 topics
    prefixes = [
        "Sing Along With Dino:", "Super Fun 3D:", "Toddler Favorite:", "Baby Nursery Rhyme:",
        "Interactive Kids Song:", "Dance & Learn:", "Bedtime Special:", "Morning Energy:"
    ]
    
    suffixes = [
        "(Bouncy 3D Cartoon)", "(Catchy Kids Rhyme)", "(Sing Along Song)", "(Fun Learning Song)",
        "(Cute Animal Dance)", "(Cheerful Toddler Tune)", "(Interactive Cartoon)", "(Happy Dance Party)"
    ]

    cat_keys = list(CATEGORIES.keys())
    cat_idx = 0
    
    while len(topics) < 1000:
        cat = cat_keys[cat_idx % len(cat_keys)]
        base_list = CATEGORIES[cat]
        base_title = base_list[(len(topics)) % len(base_list)]
        prefix = prefixes[len(topics) % len(prefixes)]
        suffix = suffixes[len(topics) % len(suffixes)]
        
        var_title = f"{prefix} {base_title} {suffix}"
        topics.append({
            "id": topic_id,
            "title": f"{var_title} 🌟👶 #Shorts",
            "clean_topic": f"{base_title} {suffix}",
            "category": cat,
            "hook": f"Get ready to move and groove to {base_title.split()[0]}!",
            "tags": ["Tiny Tunes World", cat.lower(), "kids cartoon", "nursery rhymes", "preschool songs", "shorts", "reels"],
            "status": "pending",
            "posted_at": None
        })
        topic_id += 1
        cat_idx += 1

    out_file = BASE_DIR / "topics_database.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(topics, f, indent=2)
        
    print(f"✅ Generated {len(topics)} high-CTR topics in {out_file}")
    return topics

if __name__ == "__main__":
    t_list = generate_1000_topics()
    print("Sample topics:")
    for t in t_list[:5]:
        print(f"[{t['id']}] {t['title']} ({t['category']})")
    print(f"... up to topic #{t_list[-1]['id']}: {t_list[-1]['title']}")
