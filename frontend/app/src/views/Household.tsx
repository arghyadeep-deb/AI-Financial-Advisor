import { PageHeader, StatusLine } from "../ui";
import { HouseholdBody } from "./household/Household";
import "./household/household.css";

export function Household() {
  return (
    <>
      <PageHeader
        title="Household"
        subtitle="Net worth from assets and liabilities you type in, and read-only sharing with people you invite, one account at a time."
        status={<StatusLine status="neutral" title="Pilot preview.">Everything here is declared by you and not verified. Joining a household shares nothing by itself, and adult declarations stay unverified. Reminders are in-app only.</StatusLine>}
      />
      <HouseholdBody />
    </>
  );
}
