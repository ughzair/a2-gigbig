# ADR 0003: Signed approval for every write

An interrupt alone protects the graph path only. The write tools also require an HMAC over the
exact payload, so a different agent, a retry with changed text or a prompt injection cannot send.
