#!/usr/bin/env python3
"""
KaiDance B -> A App Store Release Packager
Converts verified Beta build (B.YY.MM.DD.NN) into Apple App Store Production build (A.YY.MM.DD.NN),
stripping/locking test expiration buttons, subscription reset buttons, and admin_master IAP bypass codes.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "index.html"
OUT_DIR = ROOT / "release_appstore"
OUT = OUT_DIR / "index.html"

LOCKDOWN_CSS = """
  <!-- KAI_APPSTORE_PROD_LOCKDOWN_CSS -->
  <style id="kai-appstore-lockdown-css">
    [onclick*="simulateShortExpirationDemo"],
    [onclick*="resetSubscriptionToFreeLocked"] {
      display: none !important;
      visibility: hidden !important;
      pointer-events: none !important;
    }
  </style>
"""

LOCKDOWN_JS = """
  <!-- KAI_APPSTORE_PROD_LOCKDOWN_JS -->
  <script id="kai-appstore-lockdown-js">
    (function () {
      if (typeof window === 'undefined') return;
      window.KAI_BUILD_CHANNEL = 'APPSTORE_PROD';
      var noop = function () { return false; };
      function lockAllDevHooks() {
        try {
          document.querySelectorAll('[onclick*="simulateShortExpirationDemo"], [onclick*="resetSubscriptionToFreeLocked"]').forEach(function (el) {
            el.remove();
          });
        } catch (e) {}
        window.simulateShortExpirationDemo = noop;
        window.resetSubscriptionToFreeLocked = noop;
      }
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', lockAllDevHooks);
      } else {
        lockAllDevHooks();
      }
      window.addEventListener('load', lockAllDevHooks);
    })();
  </script>
"""


def main():
    html = SRC.read_text(encoding="utf-8")

    m = re.search(r"const\s+KAIDANCE_APP_VERSION\s*=\s*'(B\.\d{2}\.\d{2}\.\d{2}\.\d{2})'", html)
    if not m:
        sys.exit("ERROR: Could not find Beta KAIDANCE_APP_VERSION (B.YY.MM.DD.NN) in docs/index.html")
    beta_ver = m.group(1)
    prod_ver = "A" + beta_ver[1:]

    # 1. Flip channel flag and version B -> A
    out = html.replace("const KAI_BUILD_CHANNEL = 'BETA';", "const KAI_BUILD_CHANNEL = 'APPSTORE_PROD';")
    out = out.replace(beta_ver, prod_ver)

    # 2. Neutralize admin_master developer IAP bypass code in App Store build
    out = re.sub(
        r"(\/\/\s*1\.\s*管理員專屬全開密碼\s*\n\s*if\s*\()",
        r"\1(typeof KAI_BUILD_CHANNEL !== 'undefined' && KAI_BUILD_CHANNEL === 'BETA') && (",
        out,
        count=1,
    )
    # Close the extra paren right before the opening brace of that if block
    out = re.sub(
        r"(\(typeof KAI_BUILD_CHANNEL !== 'undefined' && KAI_BUILD_CHANNEL === 'BETA'\) && \([^\n]+)\)\s*\{",
        r"\1)) {",
        out,
        count=1,
    )

    # 3. Inject App Store Lockdown CSS & JS
    assert "</head>" in out and "</body>" in out
    out = out.replace("</head>", LOCKDOWN_CSS + "\n</head>", 1)
    out = out.replace("</body>", LOCKDOWN_JS + "\n</body>", 1)

    # 4. Pre-flight compliance checks
    assert "const KAI_BUILD_CHANNEL = 'APPSTORE_PROD';" in out, "Channel flag not flipped"
    assert prod_ver in out and beta_ver not in out, "Version replacement incomplete"
    assert "KAI_BUILD_CHANNEL === 'BETA'" in out, "admin_master guard not injected"
    assert "kai-appstore-lockdown-js" in out, "Lockdown script missing"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(out, encoding="utf-8")
    print(f"[OK] KaiDance App Store Release built: {beta_ver} -> {prod_ver}")
    print(f"     Output: {OUT} ({OUT.stat().st_size:,} bytes)")
    print("     Locked: simulateShortExpirationDemo(15), resetSubscriptionToFreeLocked(), admin_master bypass code")


if __name__ == "__main__":
    main()
