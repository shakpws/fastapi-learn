# Swagger evidence

These PNG files are actual Swagger UI captures from the running FastAPI
application against PostgreSQL 16.2. Requests were exercised in a local
browser using fictional records. Gray blocks mask credentials and generated
curl headers; the server response codes and non-secret result data are visible.

| File | Actual result |
| --- | --- |
| 00-swagger-overview.png | All nine endpoints |
| 01-login.png | 200 successful admin login (token masked) |
| 02-create-event.png | 201 event created |
| 03-list-events.png | 200 filtered event list |
| 04-get-event.png | 200 event detail |
| 05-update-event.png | 200 event updated |
| 06-register-attendee.png | 201 registration created |
| 07-duplicate-registration.png | 409 duplicate email |
| 08-second-registration.png | 201 second attendee |
| 09-capacity-limit.png | 409 event full |
| 10-list-registrations.png | 200 attendee list |
| 11-cancel-registration.png | 204 cancellation |
| 12-delete-event.png | 204 deletion |
| 13-event-not-found.png | 404 deleted event |

The separate docs/api-output.json contains the actual HTTP transcript including
401 and 422 cases. IDs can differ between independently executed demos.
Repeat the Swagger steps in your own environment and record your own video.
