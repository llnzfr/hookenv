import unittest

from hookenv import core


class PlanTests(unittest.TestCase):
    def test_local_variables_are_planned_for_removal(self):
        env = {"GIT_DIR": "/x", "GIT_WORK_TREE": "/y", "PATH": "/usr/bin"}
        plan = core.removal_plan(env, local_vars=["GIT_DIR", "GIT_WORK_TREE"])
        self.assertEqual(plan.names, ["GIT_DIR", "GIT_WORK_TREE"])
        self.assertEqual(plan.source, "fallback")
        child = core.build_env(env, plan)
        self.assertEqual(child, {"PATH": "/usr/bin"})

    def test_keep_preserves_a_local_variable(self):
        env = {"GIT_DIR": "/x", "GIT_INDEX_FILE": "/i"}
        plan = core.removal_plan(env, keep=["GIT_DIR"], local_vars=["GIT_DIR", "GIT_INDEX_FILE"])
        self.assertEqual(plan.names, ["GIT_INDEX_FILE"])
        child = core.build_env(env, plan, keep=["GIT_DIR"])
        self.assertEqual(child, {"GIT_DIR": "/x"})

    def test_config_key_value_pairs_removed_unconditionally(self):
        env = {"GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "poison", "GIT_CONFIG_KEY_1": "a.b", "GIT_CONFIG_VALUE_1": "c"}
        plan = core.removal_plan(env, local_vars=[])
        self.assertEqual(plan.names, ["GIT_CONFIG_KEY_0", "GIT_CONFIG_KEY_1", "GIT_CONFIG_VALUE_0", "GIT_CONFIG_VALUE_1"])
        self.assertEqual(core.build_env(env, plan), {})

    def test_keeping_config_count_keeps_its_pairs(self):
        env = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "user.name",
            "GIT_CONFIG_VALUE_0": "poison",
            "GIT_DIR": "/x",
        }
        plan = core.removal_plan(env, keep=["GIT_CONFIG_COUNT"], local_vars=["GIT_DIR", "GIT_CONFIG_COUNT"])
        self.assertEqual(plan.names, ["GIT_DIR"])
        child = core.build_env(env, plan, keep=["GIT_CONFIG_COUNT"])
        self.assertEqual(child, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "poison"})

    def test_keeping_one_pair_keeps_only_that_name(self):
        env = {"GIT_CONFIG_KEY_0": "a", "GIT_CONFIG_VALUE_0": "b", "GIT_CONFIG_KEY_1": "c"}
        plan = core.removal_plan(env, keep=["GIT_CONFIG_KEY_0"], local_vars=[])
        self.assertNotIn("GIT_CONFIG_KEY_0", plan.names)
        self.assertIn("GIT_CONFIG_VALUE_0", plan.names)

    def test_protected_variables_are_never_removed(self):
        env = {"GIT_DIR": "/x", "GIT_CONFIG_GLOBAL": "/g", "GIT_SSH_COMMAND": "ssh -i k", "GIT_AUTHOR_NAME": "a"}
        local = ["GIT_DIR", "GIT_CONFIG_GLOBAL", "GIT_SSH_COMMAND", "GIT_AUTHOR_NAME", "GIT_CONFIG_SYSTEM"]
        plan = core.removal_plan(env, local_vars=local)
        self.assertEqual(plan.names, ["GIT_DIR"])
        child = core.build_env(env, plan)
        self.assertEqual(child, {"GIT_CONFIG_GLOBAL": "/g", "GIT_SSH_COMMAND": "ssh -i k", "GIT_AUTHOR_NAME": "a"})

    def test_config_pairs_do_not_let_a_protected_name_sneak_in(self):
        env = {"GIT_CONFIG_GLOBAL": "/g"}
        plan = core.removal_plan(env, local_vars=["GIT_CONFIG_GLOBAL"])
        self.assertEqual(plan.names, [])

    def test_empty_value_is_still_removed(self):
        env = {"GIT_DIR": "", "KEEP": "1"}
        plan = core.removal_plan(env, local_vars=["GIT_DIR"])
        self.assertEqual(core.build_env(env, plan), {"KEEP": "1"})

    def test_case_insensitive_matching_on_request(self):
        env = {"git_dir": "/x", "GIT_WORK_TREE": "/y", "keep": "1"}
        plan = core.removal_plan(env, local_vars=["GIT_DIR", "GIT_WORK_TREE"], case_insensitive=True)
        child = core.build_env(env, plan, case_insensitive=True)
        self.assertEqual(child, {"keep": "1"})

    def test_case_sensitive_by_default(self):
        env = {"git_dir": "/x", "GIT_DIR": "/y"}
        plan = core.removal_plan(env, local_vars=["GIT_DIR"], case_insensitive=False)
        child = core.build_env(env, plan, case_insensitive=False)
        self.assertEqual(child, {"git_dir": "/x"})

    def test_fallback_list_has_the_repository_variables(self):
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG_PARAMETERS", "GIT_COMMON_DIR", "GIT_PREFIX"):
            self.assertIn(name, core.FALLBACK_VARS)
        self.assertEqual(len(core.FALLBACK_VARS), len(set(core.FALLBACK_VARS)))

    def test_is_protected(self):
        self.assertTrue(core.is_protected("GIT_CONFIG_GLOBAL"))
        self.assertTrue(core.is_protected("git_ssh_command"))
        self.assertFalse(core.is_protected("GIT_DIR"))
        self.assertFalse(core.is_protected("GIT_CONFIG_COUNT"))


if __name__ == "__main__":
    unittest.main()
