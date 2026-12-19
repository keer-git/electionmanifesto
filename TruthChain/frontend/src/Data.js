// Sources used as evidence. Add new ones here and reference by key.
export const SRC = {
  tnm21: ["TheNewsMinute – LDF 2021 manifesto", "https://www.thenewsminute.com/kerala/pension-homemakers-electricity-security-until-2040-ldfs-2021-poll-manifesto-145569"],
  tnm21w: ["TheNewsMinute – LDF women's promises", "https://www.thenewsminute.com/kerala/ldf-promises-women-washing-machine-fridge-and-grinder-subsidised-rate-145583"],
  bs: ["Business Standard – CM claims 97% fulfilled (Apr 2026)", "https://www.business-standard.com/elections/kerala-elections/kerala-cm-releases-progress-report-claims-97-of-2021-promises-fulfilled-126040600547_1.html"],
  dc: ["Deccan Chronicle – LIFE Mission claim", "https://www.deccanchronicle.com/assembly-elections-2026/kerala-cm-vijayan-presents-ldf-progress-report-says-it-is-govts-responsibility-1948816"],
  oi: ["OneIndia – Did LDF deliver?", "https://www.oneindia.com/thiruvananthapuram/kerala-elections-2026-did-the-ldf-deliver-on-its-manifesto-promises-011-8030697.html"],
  oi21: ["OneIndia – 2021 promises revisited", "https://www.oneindia.com/thiruvananthapuram/kerala-elections-2026-who-promised-what-in-2021-from-jobs-to-cash-transfers-8030517.html"],
  asia: ["Asianet – UDF manifesto 2026", "https://newsable.asianetnews.com/amp/india/udf-unveils-kerala-poll-manifesto-with-welfare-womencentric-promises-articleshow-6dgsgt0"],
  stm: ["The Statesman – UDF manifesto", "https://www.thestatesman.com/india/udf-manifesto-for-kerala-polls-promises-free-bus-travel-for-women-rs-1000-monthly-dole-for-college-students-1503577052.html"],
  dh: ["Deccan Herald – UDF manifesto", "https://www.deccanherald.com/elections/kerala/kerala-assembly-elections-2026-udf-releases-manifesto-promises-free-bus-travel-for-women-3953366"],
  kk100: ["Kerala Kaumudi – next 100-day targets", "https://www.keralakaumudi.com/en/kerala/general/udf-government-sets-next-100-day-targets-with-focus-on-development-and-investment-1795884"],
  dyn: ["Dynamite News – 100 days of Satheesan", "https://www.dynamitenews.com/politics/100-days-of-vd-satheesan-as-kerala-cm-welfare-wins-political-storms-and-tough-road-ahead/amp"],
  om: ["Onmanorama – 568 schemes claim (9 Oct 2026)", "https://www.onmanorama.com/news/kerala/2026/10/09/kerala-file-clearance-drive-jana-sparsham.html"],
  sf: ["South First – 13 done, 589 to go", "https://thesouthfirst.com/keralam/13-done-589-to-go-miles-to-go-for-keralas-100-day-plan/"],
  tw: ["The Week – UDF 100-day review", "https://www.theweek.in/news/india/2026/08/24/kerala-udf-100-days-review.html"],
};

// Evidence node types: promise | claim | evidence | counter
// prog: number (reported %) or null (evidence pending, never guessed)
const P = (id, party, year, sector, title, status, prog, ev) => ({ id, party, year, sector, title, status, prog, ev });

export const DATA = [
  P(1, "LDF", 2021, "Social welfare", "Pension for homemakers from poor families", "unverified", null, [
    ["promise", "Manifesto promises a pension for homemakers.", "tnm21"],
    ["counter", "Critics raise concerns about pension delivery; no payment data added yet.", "oi"]]),
  P(2, "LDF", 2021, "Employment", "40 lakh jobs and 15,000 start-ups in five years", "disputed", null, [
    ["promise", "Manifesto pledges 40 lakh jobs.", "tnm21"],
    ["promise", "Also pledges support for 15,000 start-ups.", "oi21"],
    ["counter", "Critics say rising joblessness shows headline jobs goals did not translate into broad gains.", "oi"]]),
  P(3, "LDF", 2021, "Energy", "₹10,000 crore project for power security until 2040", "unverified", null, [
    ["promise", "Manifesto promises the electricity project.", "tnm21"]]),
  P(4, "LDF", 2021, "Coastal & fisheries", "₹5,000 crore coastal protection and development package", "unverified", null, [
    ["promise", "Manifesto promises the package.", "tnm21"]]),
  P(5, "LDF", 2021, "Social welfare", "Raise poverty-programme loans from ₹1 lakh to ₹15 lakh for 45 lakh families", "unverified", null, [
    ["promise", "Manifesto promise on small-enterprise loans.", "tnm21"]]),
  P(6, "LDF", 2021, "Women & gender", "Subsidised washing machines, grinders and refrigerators for households", "unverified", null, [
    ["promise", "Manifesto promise aimed at easing household chores.", "tnm21w"]]),
  P(7, "LDF", 2021, "Housing", "Housing for the homeless (LIFE Mission)", "progress", null, [
    ["promise", "LIFE Mission housing featured among the commitments.", "oi"],
    ["claim", "CM says LIFE Mission delivered five lakh houses, benefiting about 20 lakh people.", "dc"],
    ["evidence", "Government claim only; no independent count linked yet.", "dc"]]),
  P(8, "LDF", 2021, "Governance", "Overall: 900 promises in the 2021 manifesto", "disputed", null, [
    ["promise", "Fifty-point programme with 900 promises.", "bs"],
    ["claim", "CM says about 97% fulfilled or at an effective stage of implementation.", "bs"],
    ["counter", "Opposition and critics question employment and pension delivery.", "oi"]]),
  P(9, "UDF", 2026, "Transport", "Free KSRTC bus travel for women", "implemented", 100, [
    ["promise", "Manifesto promises free travel for women on KSRTC buses.", "asia"],
    ["evidence", "Reported as introduced within the first 100 days.", "kk100"]]),
  P(10, "UDF", 2026, "Social welfare", "Welfare pension raised to ₹3,000 a month", "unverified", null, [
    ["promise", "Manifesto promise (LDF also promised ₹3,000).", "asia"],
    ["counter", "Government cites financial strain for delays; opposition alleges unmet promises.", "dyn"]]),
  P(11, "UDF", 2026, "Health", "₹25 lakh health insurance for every family", "unverified", null, [
    ["promise", "Manifesto promise.", "asia"]]),
  P(12, "UDF", 2026, "Social welfare", "NYAY: ₹6,000 a month to the poorest families", "unverified", null, [
    ["promise", "Manifesto promise under Nyuntam Aay Yojana.", "asia"]]),
  P(13, "UDF", 2026, "Employment", "₹5 lakh interest-free loans for small businesses", "unverified", null, [
    ["promise", "Manifesto promise.", "dh"]]),
  P(14, "UDF", 2026, "Education", "₹1,000 a month for college students; tribal university in Wayanad", "unverified", null, [
    ["promise", "Manifesto promises both.", "stm"]]),
  P(15, "UDF", 2026, "Agriculture", "Paddy procurement price of ₹35 per kg", "unverified", null, [
    ["promise", "Manifesto promise.", "stm"]]),
  P(16, "UDF", 2026, "Social welfare", "Dedicated department for elderly welfare", "implemented", 100, [
    ["promise", "Manifesto promises a dedicated department.", "asia"],
    ["evidence", "Reported as created in the first 100 days.", "dyn"]]),
  P(17, "UDF", 2026, "Governance", "100-Day Action Plan (602 projects)", "disputed", null, [
    ["promise", "Plan of 602 projects across 50 departments, 1 July to 9 October 2026.", "sf"],
    ["claim", "CM says 568 schemes were completed.", "om"],
    ["counter", "South First headline reports only 13 done at its check.", "sf"],
    ["evidence", "The two counts differ widely and the dates may differ; open item for audit.", "tw"]]),
];

export const STATUS = {
  implemented: { label: "Reported implemented", color: "var(--ok)" },
  progress: { label: "In progress (claimed)", color: "var(--prog)" },
  disputed: { label: "Disputed", color: "var(--dis)" },
  unverified: { label: "Evidence pending", color: "var(--un)" },
};
export const NODE = {
  promise: { label: "Manifesto promise", color: "var(--udf)" },
  claim: { label: "Claim", color: "var(--prog)" },
  evidence: { label: "Evidence", color: "var(--ok)" },
  counter: { label: "Counter / criticism", color: "var(--dis)" },
};
export const PARTIES = [
  { key: "LDF", year: 2021, label: "LDF 2021" },
  { key: "UDF", year: 2026, label: "UDF 2026" },
];