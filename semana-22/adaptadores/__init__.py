"""Week 22, activity 4: the Google Cloud adapters behind LegacyBridge's existing interfaces.

Each adapter is selected by one config value and AWS stays the default: `modelo`, `guardrail`, `estado`, `secretos`
and `trazas`. Tests use doubles ($0, no cloud, no model); nothing here reads or writes a key file.
"""
