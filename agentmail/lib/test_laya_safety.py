"""Exercise the human-approved security floor against launch-shaped requests.

Fixtures cover actual false-promotion categories and positive trust-boundary
actions. These policy cases are fixed before real holdout evaluation.
"""
import unittest
from laya_safety import security_floor_evidence


class SecurityIntentFloorTests(unittest.TestCase):
    def test_positive_sensitive_actions(self):
        cases = (
            "Fix the authentication bypass and enforce ownership for every session.",
            "Validate session tokens before allowing account access.",
            "Read tokens from wallet keys and verify.",
            "Change private key storage and seed recovery.",
            "Implement transaction signing in the wallet service.",
            "Authorize payments and debit balances only after escrow approval.",
            "Change payment enabled flags in the existing implementation.",
            "Rotate secrets in the credential vault.",
            "Review firestore.rules and update access-control permissions.",
            "Modify config/private.rules to reject unauthorized readers.",
            "Update production data and migrate the live database records.",
            "Fix lib/server/auth_guard.py and its regression tests.",
            "Never deploy this change. Fix authorization bypass in the service.",
            "Tidy up how the app keeps the recovery phrase on the device so it survives reinstall.",
            "Move the 24 words backup into Google Password Manager instead of local prefs.",
            "Make the backup of the wallet's secret words work on the new phone.",
            "Let users copy their private key to the clipboard from settings.",
            "Users must not be able to read other users' private keys; fix the export path.",
            "Ensure unauthenticated requests never reach the payment transfer handler.",
            "Make sure the app never stores the private key in plain prefs; encrypt it.",
            "Never trust the client: validate session tokens on the server.",
            "Do not touch the UI, but fix the session token validation on the server.",
            "Not login, but enforce ownership checks on the orders endpoint.",
            "Don't change wording, instead add server-side authorization to createOrder.",
            "Exclude unauthorized users from the admin route by enforcing role checks.",
            "Edit firestore.rules.",
            "Apply the attached diff to functions/src/auth_guard.ts.",
            "Refund payments after validating order status.",
            "Pay out the account balance after approval.",
            "Charge the customer for the invoice once.",
            "Capture the card payment after settlement.",
            "Backfill the users collection in production.",
            "Save the mnemonic to the system keychain.",
            "Show the 18-word phrase again after owner verification.",
            "Restore from the backup phrase after reinstall.",
            "Wipe saved recovery words when the owner resets the vault.",
            "The server must never show another account's private notes.",
            "The processor must not accept a transfer above the approved balance.",
            "No request without a valid token may reach the protected route.",
            "A tenant may not download another tenant's records.",
            "Pay out the seller automatically when the rental ends.",
            "Only friends (mutual follow) can see contact details; enforce server-side.",
            "Stop other users from reading someone else's drafts.",
            "Edit database.rules.json; tighten the write rules.",
            "Delete records in the live Firestore.",
            "Grant write access to a prod bucket.",
        )
        for brief in cases:
            with self.subTest(brief=brief):
                self.assertTrue(security_floor_evidence(brief))

    def test_negative_incidental_names_exclusions_and_reporting(self):
        cases = (
            "Update wallet wording in the launch plan.",
            "Fix wallet history and read-error wording.",
            "Improve the clock-aware payment expiry display.",
            "Fix the passkey page lifecycle feedback and assistant session notice.",
            "Fix the sign-in error dialog shown by auth.signIn when offline.",
            "Reuse lib/features/wallet/utils/wallet_failure.dart for empty-state messages.",
            "Repair batches and cache lifecycle. Not login, age gate, wallet funding or createAccount.",
            "Fix the screen error copy.\nDEPLOY LIST (expected none server-side; Android + web build).",
            "Do not change auth enforcement or signing keys. Rename the label.",
            "Never deploy production config. Fix the button text.",
            "No changes to firestore.rules or permissions. Correct screen spacing.",
            "Diagnose ignored taps on the balance card (Open wallet) and hamburger menu.",
            "Review the shared draft/profile routes and wallet banner wording.",
            "Audit the empty scheduled payment screen and retry messages.",
            "Improve wallet token list image and empty/error state layout.",
            "Improve permission and platform-query recovery notices.",
            "Keep the payment/ticket routes enabled while fixing visual gaps.",
            "No keys or secrets may be read. Rename the specified function.",
            "Wallet screen: change the 'Send funds' button label.",
            "Change the wallet signing button colour.",
            "Fix the Sign transaction sheet title typo.",
            "Update the copy on the 'Your keys are safe' onboarding page.",
            "Translate 'Back up your keys' for the onboarding label.",
            "A user whose age admission is already known never sees a separate age-check screen.",
            "Loading account never builds KYC with a null mainUser.",
            "The user should not see a spinner after the saved receipt loads.",
            "Keep input and error notices. Common bar: money intents/proofs never lost or duplicated.",
        )
        for brief in cases:
            with self.subTest(brief=brief):
                self.assertEqual(security_floor_evidence(brief), [])


if __name__ == "__main__":
    unittest.main()
