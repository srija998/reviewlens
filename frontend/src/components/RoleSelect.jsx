// Landing page shown when the app first loads.
// It just asks "who are you?" and tells App.jsx the answer.
export default function RoleSelect({ onSelectRole }) {
  return (
    <div className="role-select">
      <h1>ReviewLens</h1>
      <p>How would you like to continue?</p>
      <div className="role-select__buttons">
        <button onClick={() => onSelectRole("customer")}>Continue as Customer</button>
        <button onClick={() => onSelectRole("cx")}>Continue as CX Team</button>
      </div>
    </div>
  );
}
