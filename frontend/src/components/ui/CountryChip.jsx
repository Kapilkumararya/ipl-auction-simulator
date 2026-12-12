import { countryInfo } from "../../utils/countries";

export function CountryChip({ country, isOverseas }) {
  const { code, flag } = countryInfo(country);
  return (
    <span className="ui-country" title={country}>
      {flag && (
        <span className="ui-country__flag" aria-hidden="true">
          {flag}
        </span>
      )}
      <span className="ui-country__code">{code}</span>
      <span className="sr-only">{country}</span>
      {isOverseas && <span className="ui-country__os">Overseas</span>}
    </span>
  );
}
