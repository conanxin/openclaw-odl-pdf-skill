#!/usr/bin/env python3
"""
inspect_openclaw_model_capabilities.py
Inspect local OpenClaw current configuration — redacted output only.
No secrets, no tokens, no API keys.
"""

import json
import os
import sys
from pathlib import Path

CONFIG_PATH = Path.home() / ".openclaw" / "openclaw.json"


def load_openclaw_config():
    """Load OpenClaw config, returning redacted summary."""
    if not CONFIG_PATH.exists():
        return {"error": "openclaw.json not found", "status": "BLOCKED"}
    
    try:
        with open(CONFIG_PATH) as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        return {"error": f"JSON parse error: {e}", "status": "BLOCKED"}
    
    summary = {
        "status": "PARTIAL",
        "config_found": True,
        "gateway_port": None,
        "auth_mode": None,
        "providers": [],
        "default_model": None,
        "fallback_models": [],
        "embedding_endpoint_found": False,
        "chat_completion_found": False,
        "models_configured": [],
        "provider_count": 0,
        "notes": [],
    }
    
    # Gateway config
    gateway = config.get("gateway", {})
    summary["gateway_port"] = gateway.get("port")
    auth = gateway.get("auth", {})
    summary["auth_mode"] = auth.get("mode")
    
    # Agents config
    agents = config.get("agents", {})
    defaults = agents.get("defaults", {})
    model_config = defaults.get("model", {})
    if isinstance(model_config, dict):
        summary["default_model"] = model_config.get("primary")
        summary["fallback_models"] = model_config.get("fallbacks", [])
    elif isinstance(model_config, str):
        summary["default_model"] = model_config
    
    # Providers (redacted)
    models_config = config.get("models", {})
    providers_cfg = models_config.get("providers", {})
    
    for provider_name, provider_cfg in providers_cfg.items():
        safe_cfg = {
            "provider": provider_name,
            "baseUrl_pattern": provider_cfg.get("baseUrl", "").split("//")[1].split("/")[0] if "://" in provider_cfg.get("baseUrl", "") else "unknown",
            "api_type": provider_cfg.get("api"),
            "has_apiKey": bool(provider_cfg.get("apiKey")),
            "model_count": len(provider_cfg.get("models", [])),
            "models": [
                {
                    "id": m.get("id"),
                    "name": m.get("name"),
                    "reasoning": m.get("reasoning"),
                    "context_window": m.get("contextWindow"),
                    "input_types": m.get("input", []),
                }
                for m in provider_cfg.get("models", [])
            ],
        }
        summary["providers"].append(safe_cfg)
        summary["models_configured"].extend([m["id"] for m in safe_cfg["models"]])
        
        # Check for embedding endpoint
        base_url = provider_cfg.get("baseUrl", "")
        if "embed" in base_url.lower() or "embedding" in base_url.lower():
            summary["embedding_endpoint_found"] = True
        
        # Check for chat/completion support
        api_type = provider_cfg.get("api", "")
        if api_type in ("openai-completions", "anthropic-messages", "openai-chat"):
            summary["chat_completion_found"] = True
    
    summary["provider_count"] = len(providers_cfg)
    
    # Tools config
    tools = config.get("tools", {})
    web_config = tools.get("web", {})
    search_config = web_config.get("search", {})
    if search_config:
        summary["notes"].append(f"web_search provider: {search_config.get('provider')}")
    
    # Plugins
    plugins = config.get("plugins", {})
    entries = plugins.get("entries", {})
    summary["notes"].append(f"plugins enabled: {list(entries.keys())}")
    
    # Determine final status
    if summary["provider_count"] > 0 and summary["chat_completion_found"]:
        summary["status"] = "PARTIAL"  # Config found, models available, but need to test actual connectivity
    elif summary["provider_count"] > 0:
        summary["status"] = "PARTIAL"
    else:
        summary["status"] = "BLOCKED"
    
    return summary


def test_local_gateway():
    """Test if local gateway is reachable."""
    import urllib.request
    import urllib.error
    
    port = 18789
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
        with urllib.request.urlopen(req, timeout=3) as resp:
            body = resp.read().decode()
            if "ok" in body.lower() or "live" in body.lower():
                return {"reachable": True, "port": port, "health": "ok"}
    except Exception as e:
        return {"reachable": False, "port": port, "error": str(e)}
    
    return {"reachable": False, "port": port}


def main():
    print("=== OpenClaw Model Capability Inspection (Redacted) ===\n")
    
    # Load config
    config_summary = load_openclaw_config()
    
    print(f"Status: {config_summary['status']}")
    print(f"Config found: {config_summary.get('config_found', False)}")
    print(f"Gateway port: {config_summary.get('gateway_port')}")
    print(f"Auth mode: {config_summary.get('auth_mode')}")
    print(f"Default model: {config_summary.get('default_model')}")
    print(f"Fallback models: {config_summary.get('fallback_models', [])}")
    print(f"Provider count: {config_summary.get('provider_count')}")
    print(f"Embedding endpoint found: {config_summary.get('embedding_endpoint_found')}")
    print(f"Chat/completion found: {config_summary.get('chat_completion_found')}")
    print(f"Models configured: {config_summary.get('models_configured', [])}")
    
    # Test gateway
    print("\n--- Local Gateway Test ---")
    gateway_result = test_local_gateway()
    for k, v in gateway_result.items():
        print(f"  {k}: {v}")
    
    print("\n--- Provider Details (Redacted) ---")
    for p in config_summary.get("providers", []):
        print(f"  Provider: {p['provider']}")
        print(f"    baseUrl pattern: {p['baseUrl_pattern']}")
        print(f"    api type: {p['api_type']}")
        print(f"    has_apiKey: {p['has_apiKey']}")
        print(f"    models: {[m['id'] for m in p['models']]}")
    
    print("\n--- Notes ---")
    for note in config_summary.get("notes", []):
        print(f"  - {note}")
    
    if config_summary.get("status") == "BLOCKED":
        print("\n⚠️ BLOCKED: Cannot safely read OpenClaw configuration or gateway not reachable.")
        print("Recommendation: Ensure local OpenClaw gateway is running and configuration is accessible.")
        return 1
    
    if config_summary.get("embedding_endpoint_found"):
        print("\n⚠️ NOTE: Embedding endpoint detected in config — record for ODL-5C candidate.")
    
    print("\n✅ Configuration inspection complete. Models available for rerank testing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())