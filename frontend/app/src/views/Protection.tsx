import { LinkButton, PageHeader, StatusLine } from "../ui";
import { ProtectionBody } from "./protection/Protection";
import "./household/household.css";
import "./protection/protection.css";

export function Protection() {
  return (
    <>
      <PageHeader
        title="Protection"
        subtitle="The insurance policies you tell us about, in one place. No adequacy check, no legal succession advice, and no beneficiary identity documents collected."
        action={<LinkButton href="#/reminders">Review reminder preferences</LinkButton>}
        status={<StatusLine status="neutral" title="Pilot preview.">Policies are declared by you and not verified. Renewal reminders are opt-in, in-app only, and follow your reminder preferences.</StatusLine>}
      />
      <ProtectionBody />
    </>
  );
}
