# Slice 8 spec: no self-approval

**Status:** Done

## Goal

Nobody can approve a substitution they requested themselves, even if they hold both a requesting role and the engineer role. Two people are always involved in a deviation. All data is synthetic.

## In scope

- The server refuses the approval with a plain message.
- The request screen says why there is no Approve button.

## Out of scope

- Undoing self-approvals made before this change.
- Detecting one person who uses two accounts.
- Rule approvals, which have no separate requester.

## Worked example

User `lead-1` holds the buyer and engineer roles and proposes OL-10 for OL-5 on J-80 line 3 (Example S in `slice-4_spec.md`).

| Who | Action | Expected |
|-----|--------|----------|
| `lead-1` | Approves | Refused (403): "You made this request, so another engineer must approve it." Still requested, and nothing is added to the audit trail. |
| `lead-1` | Rejects | Rejected |
| `engineer-1` | Approves | Approved |

## Cases

1. A requester who is also an engineer cannot approve their own request; the request and the audit trail do not change.
2. They can reject it.
3. A different engineer can approve it.
4. The request screen shows its requester the reason and a Reject button, but no Approve button.
5. The screen shows another engineer both buttons.

## Definition of done

Every case is a test. The full test suite and linters pass.
