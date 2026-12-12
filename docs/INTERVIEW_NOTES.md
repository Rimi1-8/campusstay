# Interview discussion guide

Run the project, inspect the routes and modify a feature before the interview. Use measured results in your resume; sample rows and tests do not measure real adoption.

## A short project introduction

"CampusStay helps students compare PGs near a college by cost, room type, rules and recently owner-confirmed availability. I used a Streamlit interface, a separate FastAPI backend and a relational SQLite database. Owners submit listings, administrators review them, and students can filter, save and compare published options."

## Decisions to understand

| Question | Discussion |
|---|---|
| Why Streamlit? | The Python UI let me finish and test the domain workflows quickly. The tradeoff is limited layout/browser control compared with a custom frontend. |
| Why keep FastAPI separate? | It gives all clients one place for ownership checks, validation and discovery logic. It can support another frontend later. Two services add deployment overhead compared with a single application. |
| Why SQLite? | It is easy to run locally and supports relational constraints and transactions. A larger multi-instance deployment would need another storage plan. |
| Why property and room tables? | Prices, sharing, vacancy and confirmation dates differ across room types at the same property. |
| Why separate vacancy confirmation from editing? | Correcting a description must not make an old vacancy appear fresh. |
| What is the difficult search case? | A cheap full room and expensive vacant room must not combine into a cheap vacant result. All room constraints apply to the same row. |
| What does admin approval mean? | A content review only. Availability is owner-reported and approval does not certify safety or legal ownership. |
| How are costs compared? | Mandatory recurring fees are included in the monthly estimate; refundable deposits and one-time fees are part of the initial estimate. Unknown/usage-based extras remain explicit. |
| What if somebody calls an API directly? | Every protected endpoint verifies the token, role and applicable property ownership; the UI is not the permission boundary. |
| How does the ranking work? | It is deterministic and explainable: recent confirmation category, then distance, price and stable ID. No model or training data is needed. |
| What happens on logout? | The current Streamlit session clears its token. An already issued JWT remains valid until its one-hour expiry; revocation is a future enhancement. |
| What would you optimise first? | Measure first. For larger listing volumes, remove per-property metadata queries and move grouping, pagination and proximity queries into the database. |

## Demonstrate a failure case

Run the room-filter regression test and explain why filtering only at property level would return a misleading result. Show that an unrelated owner receives HTTP 403 when attempting a write. Show a stale vacancy before and after an explicit confirmation. These are more concrete than describing hypothetical millions of users.

## Next independent work

Interview students and owners; add one campus with permission; replace illustrations with owner-provided photographs; observe whether owners actually maintain availability. Extend the tests for the feature you choose next. Document the tradeoff and the evidence that guided your decision.

## Reference documentation

- [Streamlit multipage applications](https://docs.streamlit.io/develop/concepts/multipage-apps/overview)
- [Streamlit Session State](https://docs.streamlit.io/develop/concepts/architecture/session-state)
- [FastAPI relational database tutorial](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [FastAPI password hashing and JWT tutorial](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/)
