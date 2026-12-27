# OnboardAI checklist
Stage: built and tested locally. Not live yet.

- [x] Separate sign-up / sign-in / forgot pages, already-registered 409
- [x] Empty sign-in/forgot validation 400, generic forgot confirmation
- [x] Stored users/plans, PBKDF2 passwords, hashed reset codes
- [x] AI checklist by department/role/work mode, readiness score, risks
- [x] Privileged-role approval task, least-privilege access
- [x] Duplicate open plan guard 409
- [x] Plan privacy: creator/admin only; other user update blocked 403
- [x] Audit admin/agent only (401 signed out, 403 normal user)
- [x] Chatbot answers + never-share-passwords guard
- [x] Aggregate-only public stats, in-app notifications, Brevo email path
- [x] Mobile layout, copyright, demo accounts labelled
- [ ] GitHub push, Render deploy, live test as user, fix/retest
- [ ] Presentation + LinkedIn only after live pass and exact wording approval
