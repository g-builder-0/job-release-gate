// Plain-language messages from server errors (CLAUDE.md section 5). All data is synthetic.
import { messageFor } from "./client";

test("the server's detail is shown as it is", () => {
  expect(messageFor(404, { detail: "No job J-99." })).toBe("No job J-99.");
});

test("a signed-out reply says to sign in again", () => {
  expect(messageFor(403, { detail: "Authentication credentials were not provided." })).toBe(
    "You are signed out. Sign in again.",
  );
});

test("field errors name the field and keep the server's words", () => {
  expect(
    messageFor(400, { substitute: ["No part OL-99."], line_number: ["No line 9 on J-80 at revision A."] }),
  ).toBe("substitute: No part OL-99. line number: No line 9 on J-80 at revision A.");
});

test("with no message from the server, the status is given with what to do", () => {
  expect(messageFor(502, null)).toBe(
    "The server answered with status 502. Retry, and if it happens again, check the server log.",
  );
});
