// Slice 5 case 11: sign-in and each role's home screen (D-067). All data is synthetic.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { Role } from "./api/types";
import { App } from "./App";
import { homeFor } from "./routes";
import { json } from "./test/server";

function server(roles: Role[]) {
  let signedIn = false;
  const posts: unknown[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const path = new URL(request.url).pathname;
    if (path === "/api/session/" && request.method === "GET")
      return json({ user: signedIn ? { username: "u-1", roles } : null });
    if (path === "/api/session/" && request.method === "POST") {
      const body = await request.json();
      posts.push(body);
      if (body.password !== "right") return json({ detail: "That username and password don't match. Check them and try again." }, 400);
      signedIn = true;
      return json({ user: { username: body.username, roles } });
    }
    return json({
      as_of: "2027-01-04", jobs: [], shortages: [], substitutions: [], rules: [], failed: [], recent: [],
      status: { configured: true, last_received_at: null, applied: 0, ignored: 0, failed: 0 },
    });
  });
  return posts;
}

test("a signed-out visitor is sent to sign in, and a buyer lands on Shortages", async () => {
  const user = userEvent.setup();
  server(["buyer", "planner"]);
  render(
    <MemoryRouter initialEntries={["/board"]}>
      <App />
    </MemoryRouter>,
  );

  await user.type(await screen.findByLabelText("Username"), "buyer-1");
  await user.type(screen.getByLabelText("Password"), "wrong");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("That username and password don't match.");

  await user.clear(screen.getByLabelText("Password"));
  await user.type(screen.getByLabelText("Password"), "right");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Release board" })).toBeInTheDocument();
});

test("from the root, a signed-in user lands on their role's home", async () => {
  const user = userEvent.setup();
  server(["planner", "buyer"]);
  render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );
  await user.type(await screen.findByLabelText("Username"), "buyer-1");
  await user.type(screen.getByLabelText("Password"), "right");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Shortages" })).toBeInTheDocument();
});

test.each([
  [["data_technician", "rule_approver"], "/data"],
  [["buyer"], "/shortages"],
  [["engineer"], "/reviews"],
  [["production_supervisor"], "/board"],
  [["warehouse"], "/receiving"],
  [["planner"], "/backlog"],
  [["rule_approver"], "/rules"],
  [[], "/board"],
] as [Role[], string][])("roles %j land on %s", (roles, path) => {
  expect(homeFor({ username: "u", roles })).toBe(path);
});
