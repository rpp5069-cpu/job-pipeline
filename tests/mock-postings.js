/* Minimal mock dataset used by Playwright tests.
   Covers all chart types on index.html and philly.html. */
const POSTINGS = [];
const cities = [
  ['Pittsburgh, PA',   40.44, -79.99],
  ['Philadelphia, PA', 39.95, -75.16],
  ['Bucks County, PA', 40.35, -75.07],
  ['Chester County, PA', 39.97, -75.65],
  ['Montgomery County, PA', 40.21, -75.37],
  ['Delaware County, PA',   39.92, -75.41],
  ['New York, NY',     40.71, -74.00],
  ['Chicago, IL',      41.88, -87.63],
  ['Houston, TX',      29.76, -95.37],
  ['Dallas, TX',       32.78, -96.80],
];
const domains  = ['CS', 'MBA', 'DATA_ANALYTICS', 'AI'];
const tiers    = ['HIGH', 'MEDIUM', 'LOW'];
const sources  = ['USAJobs', 'Jooble'];
const skills   = ['Python', 'SQL', 'Machine Learning', 'Java', 'AWS', 'Data Analysis'];
const onetSkills = ['Computers and Electronics', 'Programming', 'Systems Analysis'];
const companies = ['Acme Corp', 'Globex', 'Initech', 'Umbrella Inc', 'Stark Industries'];

let id = 1;
for (let i = 0; i < 60; i++) {
  const city   = cities[i % cities.length];
  const domain = domains[i % domains.length];
  const tier   = tiers[i % tiers.length];
  const score  = tier === 'HIGH' ? 8 + (i % 5) : tier === 'MEDIUM' ? 5 + (i % 3) : 2 + (i % 3);
  const salary = 60000 + (i * 2000);
  POSTINGS.push({
    id: String(id++),
    title: `${domain} Specialist ${i + 1}`,
    company: companies[i % companies.length],
    location: city[0],
    domain,
    relevance_tier: tier,
    relevance_score: score,
    source: sources[i % sources.length],
    first_seen: '2026-11-01',
    posted_date: '2026-10-15',
    era: 'current',
    job_url: 'https://example.com/job/' + id,
    required_skills: [skills[i % skills.length], skills[(i + 1) % skills.length]],
    technical_skills: [skills[i % skills.length]],
    onet_skills: [onetSkills[i % onetSkills.length]],
    salary_min: salary,
    salary_max: salary + 20000,
  });
}

module.exports = {
  metadata: {
    kind: 'cumulative',
    generated_at: '2026-12-15T00:00:00Z',
    total_records: POSTINGS.length,
    sources: ['USAJobs', 'Jooble'],
    releases: ['v2026-12-01'],
    first_collected: '2026-01-01',
  },
  postings: POSTINGS,
};
