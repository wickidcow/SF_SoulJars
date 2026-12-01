#!/usr/bin/env python3
"""Static guardrails for immutable SoulJars release workflow policy."""
from pathlib import Path
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/maven.yml"


class ReleaseImmutabilityContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.publish = WORKFLOW.read_text(encoding="utf-8").split(
            "- name: Publish immutable release", 1
        )[1]

    def test_exact_version_marker_or_existing_explicit_routes(self):
        expected = "        if: >-\n          (github.event_name == 'workflow_dispatch' &&\n           github.ref_name == github.event.repository.default_branch) ||\n          (github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')) ||\n          (github.event_name == 'push' && github.ref == 'refs/heads/master' &&\n           contains(github.event.head_commit.message, '[release-souljars-1.0.5]'))\n"
        self.assertEqual(expected, self.publish[self.publish.index("        if: >-"):self.publish.index("        env:")])
        self.assertIn("git log -1 --format=%B | grep -Fq '[release-souljars-1.0.5]'", self.publish)
        self.assertIn("test \"$ARTIFACT_VERSION\" = '1.0.5'", self.publish)
        self.assertEqual(2, self.publish.count('test "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/master" --jq \'.object.sha\')" = "$GITHUB_SHA"'))
        self.assertIn("elif ! grep -Fq 'HTTP 404'", self.publish)
        self.assertIn('gh api --method POST "repos/$GITHUB_REPOSITORY/git/refs" -f "ref=refs/tags/$TAG" -f "sha=$GITHUB_SHA"', self.publish)
        self.assertIn('gh release create "$TAG" "$JAR" --verify-tag', self.publish)
        self.assertIn('cmp "$JAR" "verified-release/$OUTPUT_NAME"', self.publish)
        self.assertNotIn("gh release edit", self.publish)

    def test_only_explicit_dispatch_or_version_tag_can_publish(self):
        self.assertIn("github.event_name == 'workflow_dispatch' &&", self.publish)
        self.assertIn("github.ref_name == github.event.repository.default_branch", self.publish)
        self.assertIn("github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')", self.publish)
        self.assertIn('"$GITHUB_REF_NAME" != "$TAG"', self.publish)

    def test_existing_source_tag_must_match(self):
        self.assertIn("git ls-remote --tags", self.publish)
        self.assertIn('"$TAG_SOURCE" != "$GITHUB_SHA"', self.publish)
        self.assertIn('"$TAG_SOURCE" == "$GITHUB_SHA"', self.publish)

    def test_published_assets_are_read_only(self):
        self.assertIn('gh release download "$TAG"', self.publish)
        self.assertIn('test -s "$EXISTING"', self.publish)
        self.assertIn('cmp -s "$JAR" "$EXISTING"', self.publish)
        self.assertNotIn("gh release upload", self.publish)
        self.assertNotIn("--clobber", self.publish)
        self.assertIn("refusing overwrite", self.publish)


    def test_shell_continuations_have_exactly_one_backslash(self):
        # A doubled trailing slash becomes a literal argument, not a newline escape.
        for line in self.publish.splitlines():
            if line.endswith("\\"):
                self.assertFalse(line.endswith("\\\\"), "Invalid doubled shell line continuation")


if __name__ == "__main__":
    unittest.main()
