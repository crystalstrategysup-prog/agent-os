# Browser surfaces

AgentOS treats the Codex in-app Browser and Google Chrome with the supported
Playwright Extension as separate browser surfaces.

## Selection

1. Follow an explicit user choice of browser, tab, URL or existing conversation.
2. Preserve an existing workstream binding when it still has the capability the
   task needs.
3. Without a narrower binding, use the in-app Browser for ordinary browsing,
   signed-in web work, short interactions and local web checks.
4. Use Chrome with the Playwright Extension when the task depends on existing
   Chrome state, a Chrome extension, a named persistent Chrome profile or an
   exact Chrome conversation.

There is no portable fallback order involving Safari, Yandex Browser,
Chromium-Gost or another local browser. A host or project may name one for a
specific workflow.

## Binding and evidence

Bind the selected browser, exact tab or conversation URL and required profile
before input, upload, download or submit. Recover a stale tab within the same
selected browser when possible. Change surfaces only after user direction or
current evidence that the required capability is unavailable.

For Chrome, attach the supported Playwright Extension to the intended tab.
Standalone Playwright, CDP discovery and native coordinate control are not
equivalent proof of an extension-bound session.

Browser selection changes transport only. It does not expand the task,
recipient, data scope, authentication rights or mutation authority. Report
untested capabilities as `NOT_TESTED`; do not infer them from another browser's
success or failure.

Host-specific profile paths, extension identifiers and versions belong in a
private host overlay. Do not publish or copy browser profiles or credentials.


## ChatGPT parent session coordination

For explicitly selected cloud-browser Chat/Work orchestration, use the
currently documented browser tool and its visible controls. Follow
[CHATGPT_ORCHESTRATION](CHATGPT_ORCHESTRATION.md) for tab ownership, exact
multiline dispatch, permanent URL readback, settings observations and
uncertain-delivery reconciliation. The cloud surface is separate from a local
extension session. A control click does not prove its postcondition. Reopening
a saved conversation and creating a new parent are distinct effects; use a
fresh tab only when a new assignment or qualified generation requires it.

## Recover a stalled ChatGPT response

An external Codex observer, the active Chief or a delegated observer with
confirmed controls can monitor a selected conversation. Bind its permanent URL,
the original response, the tab and the continuously loaded document. Use the
existing private run and the [recovery events](CHATGPT_SESSIONS_CONTRACT.md#observer-recovery-events).
Keep the saved checkpoint, intended continuation and original external operation
IDs. Maintain separate records of prior authority to stop and continue, any
action-specific approval requirement and the owner's request for notifications.

1. Never reload a working Chat/Work page. A temporary loading limit or HTTP
   429 leaves backend progress unknown. Parallel requests and rate limits were
   observed together; this does not establish the provider's mechanism.
   Compare the same response twice more than five minutes apart. Check visible
   reasoning or answer activity, tools and the actual assigned work files
   at both observations. Progress on any of them resets the interval. Missing
   observations, a pending human reply or a changed response leave the Stop
   unwarranted. Use the original worker receipts and local files while the
   UI is unavailable and keep independent work moving.
2. On a confirmed stall, notify the owner briefly. With current authority for
   this action, commit one Stop intent and click once. A request to report
   deviations preserves existing recovery permission. Wait for a decision only
   for the affected action if permission was revoked or insufficient, the owner
   expressly requires approval, the platform requires a human, authority would
   change or continuation would touch an unresolved external effect.
3. On the same tab without reloading, observe the outcome against the original
   Stop attempt. After confirmed success there is no second click. If the same
   generation is still running and Stop is available again on a fresh check
   about one minute after the first physical Stop, allow one second Stop. Give that asynchronous action about another minute to confirm. An earlier status can say pending. Keep the directly observed outcome and timestamps. Reconcile
   an uncertain attempt before doing anything else to that response.
4. Record whether the original response stopped in the same loaded document.
   If its state remains unknown, preserve that original attempt.
   Reconcile the original sends, tools, child work and possible external effects
   at their own destinations. Retain unresolved operations with their original
   IDs and owners. Stopping the displayed response supplies no evidence that
   child work or an external operation terminated. A branch-specific hold lets
   other authorized work continue.
5. If the original response produced a result, inspect and accept it normally.
   If a Stop was confirmed, use the authorized checkpoint continuation with
   its exact delivery and first-activity evidence. After two actual Stops and
   their separate roughly 60-second waits without a result, create a new Chat
   from the verified checkpoint in the same project and journal. Respect
   current service limits and permitted controls. Preserve possible effects
   and all old children. Reconcile their original identities before assigning
   overlapping writes. Independent scopes can continue immediately.
