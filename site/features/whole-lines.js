// {"on": ["street"], "view": "plan", "towns": ["corfu"]}
/* "The whole street, between property lines": as whole-plan.js, for the town whose only widths are the distances between registered property lines.
   They are neither planned nor measured on the road, and every text says what they are. tests/test_whole_plan.py checks both. */
import { feature } from './whole-plan.js';

export default feature('whole-lines', p => p.property_line_street_width_m || null);
