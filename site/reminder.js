/* "No answer yet?": the second letter for somebody whose first letter to the municipality got no answer. The same under the letter about a street (features/ask-town.js) and under those about a school, a hospital and a bus stop (school.js).
   - It names the first letter by its subject. The day and the protocol number of that one are gaps, because nothing about it is kept.
   - The days, who has a residents' ombudsman, and what that one can put to the council, are those of the law: docs/no-answer.md.
   - Its buttons have names of their own, because a screen reader lists them beside those of the first letter.
   - Nothing is sent from here. */

/** {subject, body}. t: the texts in the language of the letter. subject: of the first letter. point: where the street is, if it has no name. map: the line with the link. bye: the end, with a gap for who writes. */
export const reminder = (t, { subject, point, map, bye }) => ({
  subject: t('ask-town.again_subject', { subject }),
  body: [t('ask-town.hello'), '', t('ask-town.again_about', { subject }), ...(point ? [point] : []), '', t('ask-town.again_law'), '', t('ask-town.again_ask'), '', map, '', bye].join('\n'),
});

/** What is in the fold. T: the texts of the page, as HTML. row: the class of a row of buttons. mail: whether the municipality takes letters by email. body and english: escaped. */
export const inside = (T, { row, mail, body, english }) => `<p>${T('ask-town.again_when')}</p><textarea id="again-body" lang="el" rows="10" aria-label="${T('ask-town.again_label')}">${body}</textarea>
  <div class="${row}" style="margin-top:12px"><button id="again-copy">${T('ask-town.again_copy')}</button>${mail ? `<a class="bt" id="again-mail" href="mailto:">${T('ask-town.again_mail')}</a>` : ''}</div><p id="again-msg" class="s" role="status"></p>
  ${english ? `<p id="again-english" class="s" style="white-space:pre-line;overflow-wrap:anywhere">${T('ask-town.in_english')}:\n\n${english}</p>` : ''}<p>${T('ask-town.again_next')}</p><p>${T('ask-town.again_council')}</p>`;

/** The buttons under a letter: #<name>-body, #<name>-copy, #<name>-mail and #<name>-msg in box. What the visitor changed goes along. then: runs after either of them. */
export function buttons(box, name, T, { to = '', subject, then = () => {} }) {
  const at = id => box.querySelector(`#${name}-${id}`), text = at('body'), mail = at('mail'), say = key => (at('msg').textContent = T(key));
  at('copy').onclick = async () => {
    try { await navigator.clipboard.writeText(text.value); say('ask-town.copied'); } catch { text.focus(); text.select(); say('ask-town.by_hand'); }
    then();
  };
  if (mail) mail.onclick = () => { mail.href = `mailto:${to}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text.value.replace(/\n/g, '\r\n'))}`; then(); };
}
