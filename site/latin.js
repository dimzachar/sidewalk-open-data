/* Greek street names in Latin letters, for the English page, as ELOT 743 writes them on street signs: Ευαγγελιστρίας is Evangelistrias.
   Accents are left out. A name that the source has in capitals gets small letters, which loses nothing here because no accent is missed. */
const latin = (() => {
  const ONE = { α: 'a', β: 'v', γ: 'g', δ: 'd', ε: 'e', ζ: 'z', η: 'i', θ: 'th', ι: 'i', κ: 'k', λ: 'l', μ: 'm', ν: 'n', ξ: 'x', ο: 'o', π: 'p', ρ: 'r', σ: 's', ς: 's', τ: 't', υ: 'y', φ: 'f', χ: 'ch', ψ: 'ps', ω: 'o' };
  const V = { α: 'a', ε: 'e', η: 'i' }, bare = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').normalize('NFC');
  // an accent on the first vowel or two dots on the second keep the two apart, as in Μάιος and Αϋφαντής
  const spell = word => bare(word.normalize('NFC').toLowerCase().replace(/ο[υύ]/g, 'ou')
    .replace(/([αεη])[υύ](.?)/gu, (_, a, next) => V[a] + (!next || /[θκξπσςτφχψ]/.test(next) ? 'f' : 'v') + next)
    .replace(/γ(?=[γξχ])/g, 'n').replace(/^μπ|μπ$/g, 'b')).replace(/[α-ως]/g, c => ONE[c]);
  const known = new Map();
  function write(name) {
    const capitals = name === name.toUpperCase() && /\p{L}{4}/u.test(name);
    return name.replace(/[\p{L}\p{M}]+/gu, (word, at) => {
      if (!/\p{Script=Greek}/u.test(word)) return word;
      const s = spell(word), big = word[0] !== word[0].toLowerCase();
      if (/\d/.test(name[at - 1] || '') && word.length > 1) return s; // the ending of a number, as in 25ης
      if (word.length > 1 && word === word.toUpperCase() && !capitals) return s.toUpperCase(); // letters that stand for words, as in ΝΒ
      return big ? s[0].toUpperCase() + s.slice(1) : s;
    }).replace(/΄/g, "'");
  }
  return name => known.get(name) ?? (known.set(name, write(name)), known.get(name));
})();
