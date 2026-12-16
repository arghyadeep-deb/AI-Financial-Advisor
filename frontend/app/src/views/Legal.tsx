// Privacy Policy and Terms of Service, public (no sign-in, no requests). Text follows docs/legal-drafts/*-DRAFT.md.
// These are pilot drafts that have not had legal review; every open fact is shown as "Pending", never filled in.
import type { ReactNode } from "react";
import { Banner, Card, PageHeader } from "../ui";

const Pending = ({ children }: { children: ReactNode }) => <em className="legal-pending"> [Pending owner input: {children}]</em>;
type Section = { title: string; body: ReactNode };

const NOTE = (
  <Banner kind="warn" lead="Pilot draft, not legal advice.">
    This is a fictional-data test pilot. Do not enter real financial or identity information. This text has not been reviewed by a lawyer and is not accepted on the owner's behalf. Items marked "Pending" are facts the owner has not yet confirmed.
  </Banner>
);

const PRIVACY: Section[] = [
  { title: "1. Who we are", body: <>
    <p>Operator: Arghyadeep Deb, an individual, Guwahati, Assam, India. Product name: Advisor.<Pending>confirm public product name</Pending></p>
    <p>Contact and support: arghyadeepdeb020703@gmail.com. We aim to reply within 1 to 2 days.</p>
    <p>Complaints: Arghyadeep Deb, at the same address.<Pending>whether a postal address and fixed complaint timelines are required</Pending></p></> },
  { title: "2. What this is", body: <>
    <p>Advisor is a free test pilot for personal money planning in India, until March 2027. It is an educational tool, not financial advice.</p>
    <p>For now it is for fictional figures only. Please do not enter real financial or identity information.<Pending>this line changes when real-data use is approved</Pending></p></> },
  { title: "3. What we collect and why", body: <>
    <ul>
      <li>Name, email, password (kept as a hash): to make and secure your account.</li>
      <li>Age, work type, risk comfort, time horizon: to shape your plan.</li>
      <li>Monthly income, expenses, debt payments, card spend, savings, investments, debts: to work out surplus and your health score.</li>
      <li>Credit score, date and source that you type in: to show a dated score. We do not check it with a credit bureau.</li>
      <li>Goals and spending categories you type in: to guide the plan.</li>
      <li>Statement files (CSV or text-based PDF) and the rows you confirm: to build monthly reports.</li>
      <li>Budgets, bills, goals, debts: to plan and compare with what you spent.</li>
      <li>Chat messages: to answer questions about your own figures.</li>
      <li>Your consent choices, with date and notice version: to respect your choices.</li>
      <li>Sign-in sessions, password-reset records, optional second-step sign-in data: to keep the account safe.</li>
      <li>In-app notice preferences: to send you reminders inside the app.</li>
      <li>Support access permissions and a log of any look: so support can open one file only if you allow it.</li>
      <li>Login-attempt counters (a digest of the address, not the raw address): to stop abuse.</li>
      <li>Technical details of a request (request ID, page route, status, time). No amounts: to fix errors.</li>
    </ul>
    <p>If you leave a number out, we show it as unknown. We do not guess. We do not collect identity documents. We do not link to your bank. We do not read scanned pages or photos.</p>
    <p>Advisor can read text-based PDF statements you upload. CSV is the most reliable format. Scanned or password-protected PDFs are not supported, and some layouts may not read. The uploaded file is processed to extract the rows you review and confirm. The original file is kept for up to 30 days (see section 7).</p></> },
  { title: "4. Where your data is kept", body: <ul>
    <li>Main database: your profile, plan, rows, reports, chat and choices. It is a Supabase database (free plan) in Singapore. The app itself runs on Render (free plan), also in Singapore. This means your data is stored outside India.</li>
    <li>Encrypted private file store: your original statement files and your download file. On the free plan these sit on the app server's temporary storage, not on a lasting disk. They are wiped whenever the app restarts or is redeployed, so a statement file may be gone before its 30 days are up. The rows you confirmed stay in the main database.</li>
    <li>A separate deletion record: numeric account IDs of deleted accounts and a digest of the receipt. It is also kept on temporary storage and is wiped when the app restarts.<Pending>how long this record is kept once there is a lasting disk</Pending></li>
    <li>Backups: none. The free database plan has no automatic backups. If the owner ever makes a manual copy, it is deleted within 30 days.</li>
    <li>Logs: kept by Render for its own short period.<Pending>how long Render keeps free-plan logs</Pending></li>
    <li>Your browser keeps your colour theme choice, and your Monthly page filter for the current tab. Your sign-in token stays in page memory only.</li></ul> },
  { title: "5. Who else sees your data", body: <>
    <p>Your data is stored with Render and Supabase, the two hosting providers named above.</p>
    <ul>
      <li>AI model: off by default. If you allow "Use an AI model to explain my numbers" in Settings, your question, your first name and a summary of your saved figures are sent to one of the AI providers configured on the server to write the reply (Groq, Google Gemini, OpenRouter, Cerebras, Mistral, SambaNova, NVIDIA, Cloudflare, Cohere, Hugging Face, Z.ai or ModelScope, depending on which are switched on and available; Settings shows the ones that are on now, with their country). Your statement files are not sent. If you do not allow it, you get replies from fixed rules. The AI explains the numbers. It cannot change them. This choice also covers the written summaries in analysis reports. <Pending>whether each provider keeps the data or uses it for training</Pending></li>
      <li>Diagnostic traces: off. If allowed, they carry metadata only, never your figures or messages.<Pending>provider and country</Pending></li>
      <li>Email: none. Password reset by email is not available; write to arghyadeepdeb020703@gmail.com.</li>
      <li>Analytics:<Pending>none, or provider</Pending></li>
      <li>Statement file contents are never sent to an AI model or any outside service.</li>
      <li>Support staff cannot open your files unless you allow one file for a short time. Every look is listed in Settings.</li>
      <li>Legal or safety requests:<Pending>lawyer to advise wording</Pending></li></ul></> },
  { title: "6. Your choices and rights", body: <ul>
    <li>Choices: Settings, Your choices. Change them any time.</li>
    <li>Download your data: Settings, Download your data. We ask for your password again. You get one JSON file. The link works for 5 minutes.</li>
    <li>Delete your account: Settings, Delete account. Password and the word DELETE are needed. You get a receipt shown once. Keep it.</li>
    <li>Fix your data: you can edit your profile and plan yourself.<Pending>how to ask for other corrections</Pending></li>
    <li>Complaints: see section 1.</li>
    <li>Other rights and how to use them:<Pending>lawyer to advise, including nominee rules and withdrawal of consent</Pending></li></ul> },
  { title: "7. How long we keep data", body: <>
    <p>The owner chose the 30-day and 5-minute periods on 2026-12-12. They have not had legal review.</p>
    <ul>
      <li>Account and most records: until you delete the account.<Pending>owner approval</Pending></li>
      <li>Uploaded statement file: 30 days, then removed, or sooner if the app restarts. Confirmed rows stay until deletion.</li>
      <li>Download file: 5 minutes.</li>
      <li>Backups: none on the free plan. Any manual copy: no longer than 30 days.</li>
      <li>Login-attempt counters: not decided.<Pending>period</Pending></li>
      <li>Support access records: until account deletion.<Pending>owner approval</Pending></li>
      <li>Deletion record: until the app restarts (temporary storage).<Pending>owner approval</Pending></li>
      <li>Logs: not decided.<Pending>period</Pending></li></ul>
    <p>When you delete your account, your data is removed from the live system. There are no automatic backups, so no backup copy stays behind. A legal hold can delay deletion.<Pending>lawyer to confirm wording</Pending></p></> },
  { title: "8. What the product does not do", body: <ul>
    <li>It does not link to your bank.</li>
    <li>It does not file taxes or send anything to a tax authority.</li>
    <li>It does not move money, buy, sell or trade.</li>
    <li>It does not give named investment recommendations. Allocation scenarios are not shown publicly. Card matches are held back.</li>
    <li>It does not read scanned pages or photos.</li>
    <li>It does not train any model on your data. (No such use is authorised.)</li>
    <li>It gives educational estimates. It is not licensed investment, tax or credit advice.</li></ul> },
  { title: "9. Security", body: <p>Passwords are stored as hashes. Statement files and download files are encrypted. Each account can only see its own data. Sign-in has attempt limits. Optional second-step sign-in is available. No system is perfectly safe.<Pending>real key custody, backup encryption and security review status</Pending></p> },
  { title: "10. Age", body: <p>The profile asks for age and accepts 18 to 80.<Pending>minimum age, how age is checked, rule for children</Pending></p> },
  { title: "11. Changes", body: <p><Pending>how users are told of changes and which version applies</Pending> Notice version used in the app today: v1 (consent records store this label).<Pending>align the in-app version label with the final published text</Pending></p> },
];

const TERMS: Section[] = [
  { title: "1. Parties", body: <>
    <p>Operator: Arghyadeep Deb, an individual, India.<Pending>city</Pending></p>
    <p>Contact:<Pending>support email (the Privacy Policy lists the one used for pilot support)</Pending> "You" means the person who creates an account.</p></> },
  { title: "2. The pilot", body: <>
    <p>Advisor is a free test pilot until March 2027. It is an educational tool, not advice. It may change, stop, or be reset at any time.<Pending>whether data is kept after the pilot, notice period</Pending></p>
    <p>Use fictional figures only. Do not enter real financial or identity information.<Pending>replace this when real-data use is approved</Pending></p></> },
  { title: "3. What the service does", body: <ul>
    <li>Lets you enter profile figures and see surplus, a health score and a plan.</li>
    <li>Lets you upload CSV statements or text-based PDF statements, check every row, and confirm them. Only confirmed rows count. CSV is the most reliable format. Scanned or password-protected PDFs are not supported.</li>
    <li>Builds monthly reports from confirmed rows, and lets you export CSV or PDF.</li>
    <li>Lets you set budgets, bills, goals and debts.</li>
    <li>Answers questions about your own figures. Replies and report summaries come from fixed rules, or from an AI model only if you allow it. The AI explains numbers. It cannot change them.</li>
    <li>Shows a fixed fictional sample that is never saved.</li></ul> },
  { title: "4. What the service does not do", body: <ul>
    <li>It does not link to your bank or fetch data from any bank.</li>
    <li>It does not file taxes or act for you with any authority.</li>
    <li>It does not move money, place orders, buy or sell.</li>
    <li>It does not give named investment recommendations or promise returns.</li>
    <li>It does not read scanned pages or photos.</li>
    <li>It does not check your credit score with a bureau. A score is what you type in.</li></ul> },
  { title: "5. Not advice", body: <p>Output is educational estimates from the figures you give. It is not licensed investment, tax, legal or credit advice. Unknown inputs stay unknown. Results may be wrong or out of date. Talk to a qualified professional before a real money decision.<Pending>lawyer to confirm wording and whether any registration is relevant</Pending></p> },
  { title: "6. Your account", body: <ul>
    <li>You must give true details for your account.<Pending>minimum age and how it is checked</Pending></li>
    <li>Keep your password safe. Use a long, unique one (minimum 10 characters).</li>
    <li>You are responsible for what happens under your sign-in.</li>
    <li>Tell us if you think someone else got in.<Pending>security contact</Pending></li></ul> },
  { title: "7. Your data", body: <p>How we handle it is in the <a href="#/privacy">Privacy Policy</a>. In short: you can download your data (JSON), change your privacy choices, allow or stop support access to one file, and delete your account from Settings. Deleting is final. Copies in backups may remain for a period not yet approved.<Pending>retention and backup wording</Pending></p> },
  { title: "8. Rules for use", body: <p>You will not: try to read another person's data, upload malware, overload the service, scrape it, reverse engineer it, or use it for unlawful purposes. Uploads are limited in size and type. The service may refuse or quarantine a file.<Pending>any further rules the lawyer adds</Pending></p> },
  { title: "9. Household sharing", body: <p>Where switched on, you can give another adult read access to a view you choose. You can stop it.<Pending>whether household sharing is offered in the pilot</Pending></p> },
  { title: "10. Price", body: <p>The pilot is free until March 2027.<Pending>any future price, refund rule, invoicing entity</Pending> No billing exists in the product today.</p> },
  { title: "11. Support", body: <p>Email support<Pending>support email</Pending>. We aim to reply within 1 to 2 days.<Pending>languages</Pending> The pilot is provided without a promise of response time unless stated here.</p> },
  { title: "12. Our responsibility", body: <p><Pending>warranty disclaimer and limit of liability; lawyer to write</Pending> Nothing here limits any right you have by law that cannot be limited.</p> },
  { title: "13. Ending", body: <p>You can delete your account at any time. We may suspend or end an account for breach of these terms or to protect the service.<Pending>notice rules</Pending></p> },
  { title: "14. Complaints", body: <p><Pending>grievance contact and timelines; see the Privacy Policy</Pending></p> },
  { title: "15. Law and disputes", body: <p>Governing law:<Pending>not decided</Pending> Place of courts or arbitration:<Pending>not decided</Pending></p> },
  { title: "16. Changes", body: <p><Pending>how changes are announced and when they apply</Pending></p> },
  { title: "17. Acceptance", body: <p><Pending>how acceptance is recorded. The sign-up screen has no acceptance checkbox today.</Pending></p> },
];

function LegalPage({ title, subtitle, sections, other }: { title: string; subtitle: string; sections: Section[]; other: ReactNode }) {
  return (
    <div className="legal" style={{ maxWidth: 820, margin: "0 auto", padding: "16px 16px 48px" }}>
      <nav aria-label="Legal pages"><a href="#/">Home</a> · {other}</nav>
      <PageHeader title={title} subtitle={subtitle} />
      {NOTE}
      {sections.map((s) => (
        <Card key={s.title} title={s.title}>{s.body}</Card>
      ))}
      <style>{".legal-pending{color:#8a5a00;font-style:normal;font-size:.9em}"}</style>
    </div>
  );
}

export const Privacy = () => <LegalPage title="Privacy Policy" subtitle="Pilot draft for a fictional-data test. Based on the data-flow inventory and hosting facts of December 2026." sections={PRIVACY} other={<a href="#/terms">Terms of Service</a>} />;
export const Terms = () => <LegalPage title="Terms of Service" subtitle="Pilot draft for a fictional-data test." sections={TERMS} other={<a href="#/privacy">Privacy Policy</a>} />;
