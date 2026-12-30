"""The tests of one machine share a site, and that site takes ten messages a minute from one visitor. So each visit must count as another visitor."""
from test_map import ready

SEND = "() => fetch('api/miss', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kind: 'search', place: 'lamia'})}).then(r => r.status)"

def test_a_busy_test_does_not_use_up_the_messages_of_the_next(visit):
    page = ready(visit()); said = [page.evaluate(SEND) for _ in range(21)]; assert said[0] == 204 and 429 in said      # the site counts anew with each minute of the clock: however one divides the 21, a part has more than ten
    assert ready(visit()).evaluate(SEND) == 204
