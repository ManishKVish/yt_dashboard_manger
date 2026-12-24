import re
from pathlib import Path

WEB_SERVER_PATH = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\web_server.py")
content = WEB_SERVER_PATH.read_text(encoding="utf-8")

# HTML snippet for Instant Post Now & Auto-Schedule Switch Cards
CONTROLS_BANNER_HTML = """
        <!-- NEW: Auto-Schedule Switch & Instant Post Now Command Center -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            <!-- Card 1: Instant Post Now -->
            <div class="bg-gradient-to-br from-amber-950/50 via-slate-900 to-slate-900 border-2 border-amber-500/60 rounded-3xl p-6 shadow-2xl relative overflow-hidden">
                <div class="absolute -right-8 -bottom-8 w-36 h-36 bg-amber-500/10 rounded-full blur-2xl"></div>
                <div class="flex items-center justify-between mb-3 border-b border-amber-500/30 pb-3">
                    <div class="flex items-center gap-2">
                        <div class="w-9 h-9 rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center font-bold text-lg">
                            ⚡
                        </div>
                        <div>
                            <h2 class="text-base font-extrabold text-white">Instant "Post Now" Control</h2>
                            <p class="text-xs text-amber-300/80">Dispatches next sequential unposted videos immediately</p>
                        </div>
                    </div>
                    <span class="text-[11px] font-mono px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30">
                        On-Demand
                    </span>
                </div>

                <div class="space-y-4">
                    <div>
                        <div class="flex items-center justify-between mb-1.5">
                            <label class="text-xs font-bold text-slate-300 uppercase tracking-wider">How Many Videos To Post Right Now?</label>
                            <span class="text-xs text-slate-400" id="post-now-count-display">Selected: 5 Videos</span>
                        </div>
                        <div class="grid grid-cols-5 gap-2">
                            <button type="button" onclick="setPostNowCount(1)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="1">1</button>
                            <button type="button" onclick="setPostNowCount(2)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="2">2</button>
                            <button type="button" onclick="setPostNowCount(3)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="3">3</button>
                            <button type="button" onclick="setPostNowCount(5)" class="pn-btn py-2.5 rounded-xl border-2 border-amber-400 bg-amber-500/30 text-amber-200 font-black text-sm transition active" data-c="5">5 ⭐</button>
                            <button type="button" onclick="setPostNowCount(10)" class="pn-btn py-2.5 rounded-xl border border-slate-700 bg-slate-800 text-slate-300 hover:text-white font-bold text-sm transition" data-c="10">10</button>
                        </div>
                        <input type="hidden" id="post-now-count-input" value="5">
                    </div>

                    <div class="p-3 bg-slate-950/70 rounded-xl border border-slate-800 flex items-center justify-between text-xs">
                        <span class="text-slate-400">Next Topic in Line:</span>
                        <span class="font-bold text-amber-400 truncate max-w-[260px]" id="pn-next-topic-title">Loading next topic...</span>
                    </div>

                    <button type="button" onclick="executePostNow()" id="btn-post-now-main" class="w-full py-4 bg-gradient-to-r from-amber-500 via-orange-500 to-amber-500 hover:from-amber-400 hover:to-orange-400 text-slate-950 font-black text-sm rounded-2xl shadow-xl shadow-amber-500/25 transition transform active:scale-[0.98] flex items-center justify-center gap-2">
                        <i class="fa-solid fa-bolt text-base"></i>
                        <span id="btn-post-now-label">POST 5 VIDEOS NOW (From Queue)</span>
                    </button>
                </div>
            </div>

            <!-- Card 2: Automated Schedule Switch & Settings -->
            <div class="bg-gradient-to-br from-emerald-950/50 via-slate-900 to-slate-900 border-2 border-emerald-500/60 rounded-3xl p-6 shadow-2xl relative overflow-hidden">
                <div class="absolute -right-8 -bottom-8 w-36 h-36 bg-emerald-500/10 rounded-full blur-2xl"></div>
                <div class="flex items-center justify-between mb-3 border-b border-emerald-500/30 pb-3">
                    <div class="flex items-center gap-2">
                        <div class="w-9 h-9 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center font-bold text-lg">
                            <i class="fa-solid fa-clock"></i>
                        </div>
                        <div>
                            <h2 class="text-base font-extrabold text-white">Automated Schedule Switch</h2>
                            <p class="text-xs text-emerald-300/80">Default: Automatically posts 5 videos at the same time</p>
                        </div>
                    </div>
                    <!-- Master Toggle Switch -->
                    <label class="relative inline-flex items-center cursor-pointer">
                        <input type="checkbox" id="master-schedule-toggle" onchange="toggleScheduleActive(this.checked)" checked class="sr-only peer">
                        <div class="w-14 h-7 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-0.5 after:left-[4px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-6 after:w-6 after:transition-all peer-checked:bg-emerald-500 shadow-inner"></div>
                        <span class="ml-2 text-xs font-bold text-emerald-400" id="schedule-switch-label">ACTIVE</span>
                    </label>
                </div>

                <div class="space-y-4">
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-1">Batch Size at Schedule</label>
                            <select id="schedule-batch-size-select" class="w-full bg-slate-950 border border-slate-700 text-white rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-emerald-500">
                                <option value="1">1 Video</option>
                                <option value="2">2 Videos</option>
                                <option value="3">3 Videos</option>
                                <option value="5" selected>5 Videos at a time (Default ⭐)</option>
                                <option value="10">10 Videos at a time</option>
                            </select>
                        </div>
                        <div>
                            <label class="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-1">Daily Scheduled Time</label>
                            <input type="time" id="schedule-time-input" value="09:00" class="w-full bg-slate-950 border border-slate-700 text-white rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-emerald-500">
                        </div>
                    </div>

                    <div class="p-3 bg-slate-950/70 rounded-xl border border-slate-800 text-xs text-slate-300 space-y-1">
                        <div class="flex items-center justify-between">
                            <span class="text-slate-400">Total Posted So Far:</span>
                            <span class="font-extrabold text-emerald-400" id="sched-stat-posted">0 / 1,000</span>
                        </div>
                        <div class="flex items-center justify-between">
                            <span class="text-slate-400">Current Queue Pointer:</span>
                            <span class="font-mono text-xs text-amber-400" id="sched-stat-pointer">Topic #1</span>
                        </div>
                    </div>

                    <button type="button" onclick="saveScheduleConfigSettings()" class="w-full py-3.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-extrabold text-xs rounded-xl shadow-lg shadow-emerald-500/20 transition flex items-center justify-center gap-2">
                        <i class="fa-solid fa-floppy-disk"></i>
                        <span>Save Schedule Configuration</span>
                    </button>
                </div>
            </div>
        </div>
"""

# HTML snippet for 1,000 Trending Topics Queue Explorer Table
TOPICS_QUEUE_SECTION_HTML = """
        <!-- Full-Width Section: 1,000 Top Trending Kids Video Topics Queue -->
        <div class="bg-slate-800/40 border border-slate-700/60 rounded-3xl p-6 shadow-2xl space-y-6">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-700/60 pb-4">
                <div>
                    <h2 class="text-xl font-black text-white flex items-center gap-3">
                        <span class="text-2xl">📚</span>
                        <span>1,000 Top Trending Video Topics Database</span>
                        <span class="text-xs px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 font-bold" id="queue-badge-summary">1,000 Topics Loaded</span>
                    </h2>
                    <p class="text-xs text-slate-400 mt-1">High-CTR, viral kids topics. Automatically tracks progress, advances sequentially, and never repeats.</p>
                </div>
                <div class="flex items-center gap-3">
                    <button type="button" onclick="loadTopicQueue(true)" class="px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white rounded-xl text-xs font-bold border border-slate-700 flex items-center gap-2 transition">
                        <i class="fa-solid fa-arrows-rotate"></i> Refresh Queue
                    </button>
                </div>
            </div>

            <!-- Queue Progress Metric Cards -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Total Database</div>
                    <div class="text-2xl font-black text-white mt-1">1,000</div>
                    <div class="text-[11px] text-slate-500 mt-0.5">Viral Kids Niches</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Posted So Far</div>
                    <div class="text-2xl font-black text-emerald-400 mt-1" id="kpi-posted-count">0</div>
                    <div class="text-[11px] text-emerald-500/80 mt-0.5">Recorded on disk</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Remaining in Line</div>
                    <div class="text-2xl font-black text-amber-400 mt-1" id="kpi-remaining-count">1,000</div>
                    <div class="text-[11px] text-amber-500/80 mt-0.5">Ready to dispatch</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-2xl">
                    <div class="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Next Topic In Queue</div>
                    <div class="text-sm font-black text-indigo-400 mt-1 truncate" id="kpi-next-topic">#1 Wheels on the Bus</div>
                    <div class="text-[11px] text-slate-500 mt-0.5">Sequential pointer</div>
                </div>
            </div>

            <!-- Search & Category Filters -->
            <div class="space-y-3">
                <div class="flex flex-col md:flex-row gap-3">
                    <div class="relative flex-1">
                        <i class="fa-solid fa-magnifying-glass absolute left-4 top-3.5 text-slate-500 text-sm"></i>
                        <input type="text" id="queue-search-input" oninput="filterTopicQueue()" placeholder="Search 1,000 topics by keyword (e.g. 'Wheels', 'Monkeys', 'Dinosaur', 'Counting', 'ABC')..." class="w-full bg-slate-900/90 border border-slate-700 rounded-xl pl-11 pr-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500">
                    </div>
                </div>

                <!-- Category Pill Tabs -->
                <div class="flex flex-wrap gap-2 pt-1" id="category-pills-container">
                    <button type="button" onclick="setCategoryFilter('ALL')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-emerald-500 bg-emerald-500/20 text-emerald-300 transition active" data-cat="ALL">All Categories (1,000)</button>
                    <button type="button" onclick="setCategoryFilter('Classic Nursery Rhymes')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Classic Nursery Rhymes">🎵 Nursery Rhymes</button>
                    <button type="button" onclick="setCategoryFilter('Numbers & Counting Adventures')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Numbers & Counting Adventures">🔢 Numbers & Counting</button>
                    <button type="button" onclick="setCategoryFilter('Alphabet & Phonics Fun')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Alphabet & Phonics Fun">🔤 ABCs & Phonics</button>
                    <button type="button" onclick="setCategoryFilter('Animals, Dinosaurs & Nature')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Animals, Dinosaurs & Nature">🦕 Dinosaurs & Animals</button>
                    <button type="button" onclick="setCategoryFilter('Vehicles & Construction Machines')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Vehicles & Construction Machines">🚒 Vehicles & Trucks</button>
                    <button type="button" onclick="setCategoryFilter('Toddler Habits, Routines & Health')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Toddler Habits, Routines & Health">🛁 Routines & Habits</button>
                    <button type="button" onclick="setCategoryFilter('Sensory, Movement & Action Dances')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Sensory, Movement & Action Dances">💃 Movement & Dance</button>
                    <button type="button" onclick="setCategoryFilter('Brain Games, Colors & Interactive Quizzes')" class="cat-pill px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-700 bg-slate-900 text-slate-400 hover:text-white transition" data-cat="Brain Games, Colors & Interactive Quizzes">🧠 Brain & Colors</button>
                </div>
            </div>

            <!-- Filterable Topics Table -->
            <div class="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-950/60 max-h-[560px] overflow-y-auto">
                <table class="w-full text-left text-xs">
                    <thead class="sticky top-0 bg-slate-900 text-slate-400 uppercase tracking-wider text-[10px] border-b border-slate-800 font-bold z-10">
                        <tr>
                            <th class="py-3 px-4 w-16"># ID</th>
                            <th class="py-3 px-4">Topic & Title</th>
                            <th class="py-3 px-4 w-44">Category</th>
                            <th class="py-3 px-4 w-52">Viral Hook</th>
                            <th class="py-3 px-4 w-36">Status</th>
                            <th class="py-3 px-4 w-28 text-right">Action</th>
                        </tr>
                    </thead>
                    <tbody id="topic-queue-table-body" class="divide-y divide-slate-800/80 text-slate-300">
                        <tr>
                            <td colspan="6" class="text-center py-12 text-slate-500">
                                <i class="fa-solid fa-spinner animate-spin text-lg mr-2"></i> Loading 1,000 Trending Topics...
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
            <div class="flex items-center justify-between text-xs text-slate-500 pt-1">
                <span id="queue-showing-count">Showing 1000 topics</span>
                <span>Auto-advances sequentially from top to bottom</span>
            </div>
        </div>
"""

# JavaScript functions to add
JS_QUEUE_LOGIC = """
        // Topic Queue & Scheduling State
        let allQueueTopics = [];
        let currentCategoryFilter = 'ALL';
        let currentPostNowCount = 5;

        function setPostNowCount(c) {
            currentPostNowCount = c;
            document.getElementById('post-now-count-input').value = c;
            document.getElementById('post-now-count-display').innerText = `Selected: ${c} Video${c > 1 ? 's' : ''}`;
            document.getElementById('btn-post-now-label').innerText = `POST ${c} VIDEO${c > 1 ? 'S' : ''} NOW (From Queue)`;
            document.querySelectorAll('.pn-btn').forEach(btn => {
                if (parseInt(btn.getAttribute('data-c')) === c) {
                    btn.classList.add('border-2', 'border-amber-400', 'bg-amber-500/30', 'text-amber-200', 'font-black');
                    btn.classList.remove('border-slate-700', 'bg-slate-800', 'text-slate-300');
                } else {
                    btn.classList.remove('border-2', 'border-amber-400', 'bg-amber-500/30', 'text-amber-200', 'font-black');
                    btn.classList.add('border-slate-700', 'bg-slate-800', 'text-slate-300');
                }
            });
        }

        async function executePostNow() {
            const count = currentPostNowCount;
            const btn = document.getElementById('btn-post-now-main');
            btn.disabled = true;
            btn.innerHTML = `<i class="fa-solid fa-spinner animate-spin"></i> Dispatching ${count} Videos...`;

            try {
                const res = await fetch('/api/post_now', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ count })
                });
                const data = await res.json();
                if (res.status === 200) {
                    fetchStatus();
                    loadTopicQueue(false);
                } else {
                    alert(data.message || "Failed to trigger Post Now");
                }
            } catch (e) {
                alert("Network error dispatching Post Now");
            } finally {
                setTimeout(() => {
                    btn.disabled = false;
                    btn.innerHTML = `<i class="fa-solid fa-bolt text-base"></i> <span id="btn-post-now-label">POST ${currentPostNowCount} VIDEO${currentPostNowCount > 1 ? 'S' : ''} NOW (From Queue)</span>`;
                }, 3000);
            }
        }

        async function toggleScheduleActive(isActive) {
            const label = document.getElementById('schedule-switch-label');
            label.innerText = isActive ? 'ACTIVE' : 'PAUSED';
            label.className = isActive ? 'ml-2 text-xs font-bold text-emerald-400' : 'ml-2 text-xs font-bold text-slate-500';

            const batchSize = parseInt(document.getElementById('schedule-batch-size-select').value) || 5;
            const timeIst = document.getElementById('schedule-time-input').value || '09:00';

            await fetch('/api/schedule/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ active: isActive, batch_size: batchSize, scheduled_time_ist: timeIst })
            });
            fetchStatus();
        }

        async function saveScheduleConfigSettings() {
            const isActive = document.getElementById('master-schedule-toggle').checked;
            const batchSize = parseInt(document.getElementById('schedule-batch-size-select').value) || 5;
            const timeIst = document.getElementById('schedule-time-input').value || '09:00';

            const res = await fetch('/api/schedule/update', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ active: isActive, batch_size: batchSize, scheduled_time_ist: timeIst })
            });
            const data = await res.json();
            alert(`✅ Automated Schedule Updated!\\nActive: ${isActive}\\nBatch Size: ${batchSize} videos\\nTime: ${timeIst} AM IST`);
            fetchStatus();
        }

        async function postSpecificTopic(topicId) {
            if (!confirm(`Generate and post Short for Topic #${topicId} immediately?`)) return;
            const res = await fetch('/api/topics/post_specific', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ topic_id: topicId })
            });
            const data = await res.json();
            if (res.status === 200) {
                fetchStatus();
                loadTopicQueue(false);
            } else {
                alert(data.message || "Failed to trigger specific topic");
            }
        }

        async function loadTopicQueue(manualRefresh = false) {
            try {
                const res = await fetch('/api/topics/queue');
                const data = await res.json();
                allQueueTopics = data.topics || [];
                const stats = data.stats || {};

                // Update KPI Cards
                document.getElementById('kpi-posted-count').innerText = stats.total_posted || 0;
                document.getElementById('kpi-remaining-count').innerText = stats.remaining_count || (1000 - (stats.total_posted || 0));
                document.getElementById('sched-stat-posted').innerText = `${stats.total_posted || 0} / 1,000 Topics`;
                document.getElementById('sched-stat-pointer').innerText = `Topic #${stats.current_index || 1}`;

                if (stats.next_topic) {
                    const nextTitle = `#${stats.next_topic.id}: ${stats.next_topic.clean_topic}`;
                    document.getElementById('pn-next-topic-title').innerText = nextTitle;
                    document.getElementById('kpi-next-topic').innerText = nextTitle;
                }

                // Update Schedule settings UI
                if (stats.schedule_active !== undefined) {
                    document.getElementById('master-schedule-toggle').checked = !!stats.schedule_active;
                    const label = document.getElementById('schedule-switch-label');
                    label.innerText = stats.schedule_active ? 'ACTIVE' : 'PAUSED';
                    label.className = stats.schedule_active ? 'ml-2 text-xs font-bold text-emerald-400' : 'ml-2 text-xs font-bold text-slate-500';
                }
                if (stats.schedule_batch_size) {
                    document.getElementById('schedule-batch-size-select').value = stats.schedule_batch_size;
                }
                if (stats.schedule_time_ist) {
                    document.getElementById('schedule-time-input').value = stats.schedule_time_ist;
                }

                filterTopicQueue();
            } catch (e) {
                console.error("Error loading topic queue", e);
            }
        }

        function setCategoryFilter(cat) {
            currentCategoryFilter = cat;
            document.querySelectorAll('.cat-pill').forEach(btn => {
                if (btn.getAttribute('data-cat') === cat) {
                    btn.classList.add('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-300');
                    btn.classList.remove('border-slate-700', 'bg-slate-900', 'text-slate-400');
                } else {
                    btn.classList.remove('border-emerald-500', 'bg-emerald-500/20', 'text-emerald-300');
                    btn.classList.add('border-slate-700', 'bg-slate-900', 'text-slate-400');
                }
            });
            filterTopicQueue();
        }

        function filterTopicQueue() {
            const query = (document.getElementById('queue-search-input').value || '').toLowerCase().trim();
            const tbody = document.getElementById('topic-queue-table-body');

            let filtered = allQueueTopics.filter(t => {
                if (currentCategoryFilter !== 'ALL' && t.category !== currentCategoryFilter) return false;
                if (!query) return true;
                const matchTitle = (t.title || '').toLowerCase().includes(query);
                const matchClean = (t.clean_topic || '').toLowerCase().includes(query);
                const matchHook = (t.hook || '').toLowerCase().includes(query);
                const matchCategory = (t.category || '').toLowerCase().includes(query);
                return matchTitle || matchClean || matchHook || matchCategory;
            });

            document.getElementById('queue-showing-count').innerText = `Showing ${filtered.length} of ${allQueueTopics.length} topics`;

            if (filtered.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center py-10 text-slate-500">No matching topics found for "${query}"</td></tr>`;
                return;
            }

            // Render first 200 matching to keep DOM snappy
            const displayList = filtered.slice(0, 250);
            tbody.innerHTML = displayList.map(t => {
                const isPosted = t.status === 'posted';
                const statusBadge = isPosted 
                    ? `<span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                         <i class="fa-solid fa-circle-check"></i> POSTED (${t.posted_at || 'Live'})
                       </span>`
                    : `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-800 text-slate-400 border border-slate-700">
                         <i class="fa-regular fa-clock"></i> PENDING
                       </span>`;

                return `
                    <tr class="hover:bg-slate-900/60 transition group">
                        <td class="py-3 px-4 font-mono font-bold text-amber-400">#${t.id}</td>
                        <td class="py-3 px-4">
                            <div class="font-bold text-white group-hover:text-amber-300 transition">${t.clean_topic}</div>
                            <div class="text-[11px] text-slate-500 truncate max-w-sm">${t.title}</div>
                        </td>
                        <td class="py-3 px-4">
                            <span class="px-2 py-0.5 rounded-lg bg-slate-800/80 text-[10px] text-slate-300 border border-slate-700/60">${t.category}</span>
                        </td>
                        <td class="py-3 px-4 text-slate-400 italic text-[11px] truncate max-w-xs">${t.hook || ''}</td>
                        <td class="py-3 px-4">${statusBadge}</td>
                        <td class="py-3 px-4 text-right">
                            <button type="button" onclick="postSpecificTopic(${t.id})" class="px-2.5 py-1 rounded-lg bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/30 text-[10px] font-bold transition flex items-center gap-1 ml-auto">
                                <i class="fa-solid fa-play text-[9px]"></i> Post Now
                            </button>
                        </td>
                    </tr>
                `;
            }).join('');
        }
"""

# Insert CONTROLS_BANNER_HTML right above <!-- Main Workspace (Grid 2 cols) -->
content = content.replace("<!-- Main Workspace (Grid 2 cols) -->", CONTROLS_BANNER_HTML + "\n        <!-- Main Workspace (Grid 2 cols) -->")

# Insert TOPICS_QUEUE_SECTION_HTML right before </main>
content = content.replace("</main>", TOPICS_QUEUE_SECTION_HTML + "\n    </main>")

# Insert JS_QUEUE_LOGIC and calls into <script>
content = content.replace("// Init\n        loadConfig();", JS_QUEUE_LOGIC + "\n        // Init\n        loadConfig();\n        loadTopicQueue();")

WEB_SERVER_PATH.write_text(content, encoding="utf-8")
print("✅ Dashboard HTML & JavaScript successfully upgraded!")
