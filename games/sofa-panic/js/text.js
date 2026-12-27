// Every word in the game, in English and Greek
const WORDS = {
  en: {
    tag: 'Two friends. One sofa. Grandpa refuses to get off.',
    solo: 'Play alone', soloSub: 'Makis takes the other end. Good luck.',
    duo: 'Two players', duoSub: 'One keyboard, one sofa, one friendship',
    hats: 'Pick a hat', one: 'Player 1', two: 'Player 2', makis: 'Makis',
    move: 'Move', lift: 'Hold to lift', sound: 'M sound', again: 'R stuck?', walk: 'Drag to walk, second finger to lift', pause: 'Esc pause',
    level: 'Delivery {n} of 3', go: 'GO!', time: 'Time', bill: 'Damage', sofa: 'Sofa', coffee: "Grandpa's coffee", wide: 'road {w} m', walkway: 'pedestrian street, {w} m', sides: 'sidewalks {a}', sides2: 'sidewalks {a} and {b}',
    '<1.0': 'under 1 m', '1.0-2.0': '1 to 2 m', '>2.0': 'over 2 m', none: 'missing', unread: 'not measured',
    real: 'Real streets of Athens at their real width, from the', map: 'Sidewalk Open Data map', seen: 'You carried it down these streets. See their sidewalks on the map:', here: 'See {s} on the map',
    narrow: ['A sidewalk under one metre. For whom, the cat?', 'That is not a sidewalk. That is a shelf.', 'Walk on the sidewalk? What sidewalk?'], lane: ['Three metres. My living room is wider.', 'And they call this a street.'],
    paused: 'Paused', resume: 'Carry on', menu: 'Menu', next: 'Next delivery', retry: 'Try again', first: 'Back to the first',
    receipt: 'RECEIPT', total: 'You owe', nothing: 'Nothing broken. Suspicious.', took: 'Time', left: 'Coffee left', state: 'Sofa left', cats: 'Cats delivered', wage: 'Your wage',
    best: 'Best: {t}, damage €{e}', record: 'New best!',
    rank: ['Wanted by the police', 'Never call us again', 'Good enough for Athens', 'Movers of the year'],
    psyrri: 'Psyrri', plaka: 'Plaka', diogenous: 'Plaka, the back lanes',
    brief_psyrri: 'A small sofa for Mrs Soula. What could go wrong?',
    brief_plaka: "A corner sofa for Soula's sister. The streets have corners too.",
    brief_diogenous: 'Eight seats for Easter. The lane is 3 metres wide.',
    end_psyrri: ['Lovely! But it does not fit through the door.', 'Take it to my sister in Plaka!'],
    end_plaka: ['A CORNER sofa? My house is round!', 'My cousin has eight children. Take her a bigger one!'],
    end_diogenous: ['A sofa? I ordered a FRIDGE.', 'Take it back.'],
    scooter: 'Scooter', table: 'Café table', chair: 'Chair', melon: 'Watermelon', crate: 'Crate of oranges', pot: 'Flower pot', bin: 'City bin', car: 'Car mirror', pane: 'Window pane', person: 'Apology ice cream', pizza: 'Pizza, 1 large', laundry: "Neighbour's underwear", stand: 'Fruit stand', frappe: 'Iced coffee', cake: 'Wedding cake',
    hit: ['BONK!', 'CRUNCH!', 'WHACK!', 'OOF!', 'THUD!'], lost: ['There goes a cushion!', 'That was important!', 'Did we need that?'],
    pivot: ['PIVOT!', 'TURN! TURN!', 'YOUR other left!', 'Up! UP!'],
    grandpa_hit: ['My coffee!', 'I raised you better!', 'Slowly, you animals!', 'In my day we had a donkey.', 'Your OTHER right!', 'I felt that in 1974.'],
    grandpa_idle: ['Are we there yet?', 'Turn left. No, left.', 'I know a shortcut.', 'Nice breeze up here.', 'Who taught you to carry?', 'Wake me for lunch.'],
    grandpa_dry: 'No coffee. Now I am angry.', grandpa_full: 'Ahh. You may continue.', grandpa_lift: 'I can see my house!',
    makis_call: ['One sec, my mum is calling.', 'Mum? Yes. YES, I ate.'], makis_says: ['My back!', 'Left? My left?', 'I skipped leg day.', 'Is it far?'],
    ped: ['My gelato!', 'Is this the Acropolis?', 'HEY!', 'My good knee!'], yiayia: ['I will tell your mother!', 'Animals!', 'My shopping!'],
    moped: 'BEEP BEEP!', moped_hit: 'MY PIZZA!', pane_hit: ['Four hundred euros...', 'Every. Single. Day.'], waiter: 'One iced coffee, on you!', cat: 'New passenger!', up: 'Lift! LIFT!', plank: 'Road works sign', roadcone: 'Traffic cone', late: 'Where ARE you?!', warn: 'Moped!',
  },
  el: {
    tag: 'Δύο φίλοι. Ένας καναπές. Ο παππούς δεν κατεβαίνει.',
    solo: 'Μόνος σου', soloSub: 'Την άλλη άκρη την κρατάει ο Μάκης. Καλή τύχη.',
    duo: 'Δύο παίκτες', duoSub: 'Ένα πληκτρολόγιο, ένας καναπές, μία φιλία',
    hats: 'Διάλεξε καπέλο', one: 'Παίκτης 1', two: 'Παίκτης 2', makis: 'Μάκης',
    move: 'Κίνηση', lift: 'Κράτα για σήκωμα', sound: 'M ήχος', again: 'R κόλλησες;', walk: 'Σύρε για να πας, δεύτερο δάχτυλο για σήκωμα', pause: 'Esc παύση',
    level: 'Παράδοση {n} από 3', go: 'ΠΑΜΕ!', time: 'Χρόνος', bill: 'Ζημιές', sofa: 'Καναπές', coffee: 'Ο φραπές του παππού', wide: 'δρόμος {w} μ.', walkway: 'πεζόδρομος {w} μ.', sides: 'πεζοδρόμια {a}', sides2: 'πεζοδρόμια {a} και {b}',
    '<1.0': 'κάτω από 1 μ.', '1.0-2.0': '1 έως 2 μ.', '>2.0': 'πάνω από 2 μ.', none: 'ανύπαρκτα', unread: 'χωρίς μέτρηση',
    real: 'Αληθινοί δρόμοι της Αθήνας στο αληθινό τους πλάτος, από τον', map: 'χάρτη Sidewalk Open Data', seen: 'Περάσατε από αυτούς τους δρόμους. Δείτε τα πεζοδρόμιά τους στον χάρτη:', here: '{s} στον χάρτη',
    narrow: ['Πεζοδρόμιο κάτω από ένα μέτρο. Για ποιον, για τη γάτα;', 'Αυτό δεν είναι πεζοδρόμιο. Είναι ράφι.', 'Στο πεζοδρόμιο; Ποιο πεζοδρόμιο;'], lane: ['Τρία μέτρα. Το σαλόνι μου είναι πιο φαρδύ.', 'Και το λένε και δρόμο.'],
    paused: 'Παύση', resume: 'Συνέχεια', menu: 'Μενού', next: 'Επόμενη παράδοση', retry: 'Ξανά', first: 'Από την αρχή',
    receipt: 'ΑΠΟΔΕΙΞΗ', total: 'Χρωστάτε', nothing: 'Τίποτα σπασμένο. Ύποπτο.', took: 'Χρόνος', left: 'Φραπές που έμεινε', state: 'Καναπές που έμεινε', cats: 'Γάτες που παραδόθηκαν', wage: 'Το μεροκάματο',
    best: 'Ρεκόρ: {t}, ζημιές €{e}', record: 'Νέο ρεκόρ!',
    rank: ['Σας ψάχνει η αστυνομία', 'Μη μας ξαναπάρετε', 'Για Αθήνα, καλά είναι', 'Μεταφορείς της χρονιάς'],
    psyrri: 'Ψυρρή', plaka: 'Πλάκα', diogenous: 'Πλάκα, τα σοκάκια',
    brief_psyrri: 'Ένα καναπεδάκι για την κυρία Σούλα. Τι μπορεί να πάει στραβά;',
    brief_plaka: 'Γωνιακός για την αδερφή της Σούλας. Γωνίες έχει και ο δρόμος.',
    brief_diogenous: 'Οκταθέσιος για το Πάσχα. Το σοκάκι έχει 3 μέτρα.',
    end_psyrri: ['Πανέμορφος! Αλλά δεν χωράει από την πόρτα.', 'Πηγαίντε τον στην αδερφή μου, στην Πλάκα!'],
    end_plaka: ['ΓΩΝΙΑΚΟΣ; Το σπίτι μου είναι στρογγυλό!', 'Η ξαδέρφη μου έχει οκτώ παιδιά. Πηγαίντε της μεγαλύτερο!'],
    end_diogenous: ['Καναπές; Εγώ ΨΥΓΕΙΟ παρήγγειλα.', 'Πάρτε τον πίσω.'],
    scooter: 'Μηχανάκι', table: 'Τραπεζάκι', chair: 'Καρέκλα', melon: 'Καρπούζι', crate: 'Τελάρο πορτοκάλια', pot: 'Γλάστρα', bin: 'Κάδος του δήμου', car: 'Καθρέφτης αυτοκινήτου', pane: 'Τζάμι', person: 'Παγωτό για συγγνώμη', pizza: 'Πίτσα οικογενειακή', laundry: 'Εσώρουχα της γειτόνισσας', stand: 'Πάγκος με φρούτα', frappe: 'Φραπές', cake: 'Γαμήλια τούρτα',
    hit: ['ΓΚΝΤΟΥΠ!', 'ΚΡΑΚ!', 'ΜΠΑΜ!', 'ΑΟΥΤΣ!', 'ΝΤΟΥΠ!'], lost: ['Πάει το μαξιλάρι!', 'Αυτό χρειαζόταν!', 'Το θέλαμε αυτό;'],
    pivot: ['ΣΤΡΙΨΕ!', 'ΓΥΡΝΑ! ΓΥΡΝΑ!', 'Το ΑΛΛΟ αριστερά!', 'Πάνω! ΠΑΝΩ!'],
    grandpa_hit: ['Ο φραπές μου!', 'Έτσι σας μεγάλωσα;', 'Σιγά, ζωντόβολα!', 'Εμείς είχαμε γάιδαρο.', 'Το ΑΛΛΟ δεξιά!', 'Αυτό το ένιωσα στο ’74.'],
    grandpa_idle: ['Φτάνουμε;', 'Στρίψε αριστερά. Όχι, αριστερά.', 'Ξέρω εγώ από πού πάει.', 'Ωραίο αεράκι εδώ πάνω.', 'Ποιος σας έμαθε να κουβαλάτε;', 'Ξυπνήστε με για φαΐ.'],
    grandpa_dry: 'Χωρίς φραπέ. Τώρα θύμωσα.', grandpa_full: 'Ααα. Συνεχίστε.', grandpa_lift: 'Βλέπω το σπίτι μου!',
    makis_call: ['Ένα λεπτό, με παίρνει η μάνα μου.', 'Έλα μάνα. Ναι. ΝΑΙ, έφαγα.'], makis_says: ['Η μέση μου!', 'Αριστερά; Το δικό μου;', 'Έπρεπε να πάω γυμναστήριο.', 'Είναι μακριά;'],
    ped: ['Το παγωτό μου!', 'Εδώ είναι η Ακρόπολη;', 'ΕΕΕ!', 'Το καλό μου γόνατο!'], yiayia: ['Θα το πω στη μάνα σου!', 'Ζωντόβολα!', 'Τα ψώνια μου!'],
    moped: 'ΜΠΙΠ ΜΠΙΠ!', moped_hit: 'Η ΠΙΤΣΑ ΜΟΥ!', pane_hit: ['Τετρακόσια ευρώ...', 'Κάθε. Μέρα. Τα ίδια.'], waiter: 'Ένας φραπές, κερνάτε!', cat: 'Νέος επιβάτης!', up: 'Σήκωσέ το! ΠΑΝΩ!', plank: 'Πινακίδα έργων', roadcone: 'Κώνος', late: 'Πού ΕΙΣΤΕ;!', warn: 'Μηχανάκι!',
  },
};
let lang = 'en';
try { lang = localStorage.getItem('sofa-lang') || (navigator.language.startsWith('el') ? 'el' : 'en'); } catch { /* no storage */ }
export const language = () => lang;
export function speak(to) { lang = to; document.documentElement.lang = to; try { localStorage.setItem('sofa-lang', to); } catch { /* no storage */ } }
export function T(key, fill = {}) {
  const v = WORDS[lang][key];
  return typeof v === 'string' ? v.replace(/\{(\w+)\}/g, (_, k) => fill[k]) : v;
}
export const any = (key) => { const v = T(key); return Array.isArray(v) ? v[Math.floor(Math.random() * v.length)] : v; };
