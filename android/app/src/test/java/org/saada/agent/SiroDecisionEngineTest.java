package org.saada.agent;

/** Dependency-free deterministic test harness for the SIRO decision gate. */
public final class SiroDecisionEngineTest {
    private static int passed;

    private static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError("FAILED: " + name);
        passed++;
    }

    private static SiroDecisionEngine.ExpertResult expert(String id, String answer,
                                                            double confidence, int evidence) {
        return new SiroDecisionEngine.ExpertResult(id, answer, confidence, evidence, true);
    }

    private static SiroDecisionEngine.Request request(
            SiroDecisionEngine.ExpertResult a, SiroDecisionEngine.ExpertResult b,
            SiroDecisionEngine.Risk risk, double ood, boolean critical, boolean calibrated) {
        return new SiroDecisionEngine.Request(a, b, risk, ood, critical, calibrated);
    }

    public static void main(String[] args) {
        SiroDecisionEngine engine = new SiroDecisionEngine();

        SiroDecisionEngine.Decision d = engine.evaluate(request(
                expert("A", "answer", .99, 5), expert("B", "answer", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, false));
        check(d.outcome == SiroDecisionEngine.Outcome.REVIEW
                && "INDEPENDENT_CALIBRATION_NOT_VERIFIED".equals(d.reason),
                "cold start without independent calibration");

        d = engine.evaluate(request(expert("A", "Same answer", .90, 3),
                expert("B", " same   answer ", .85, 4), SiroDecisionEngine.Risk.LOW,
                .10, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ACCEPT && d.agreement,
                "accept only when every gate passes");

        d = engine.evaluate(request(expert("A", "answer", .99, 5), null,
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN,
                "missing expert abstains");

        d = engine.evaluate(request(expert("A", "one", .99, 5), expert("B", "two", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.REVIEW && !d.agreement,
                "disagreement requires review");

        for (SiroDecisionEngine.Risk risk : new SiroDecisionEngine.Risk[] {
                SiroDecisionEngine.Risk.HIGH, SiroDecisionEngine.Risk.CRITICAL }) {
            d = engine.evaluate(request(expert("A", "same", .99, 5),
                    expert("B", "same", .99, 5), risk, .01, false, true));
            check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN,
                    "high and critical risk abstain: " + risk);
        }

        d = engine.evaluate(request(expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, true, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN,
                "critical action abstains even with low risk label");

        d = engine.evaluate(request(expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .90, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN,
                "out-of-distribution input abstains");

        d = engine.evaluate(request(expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.MEDIUM, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.REVIEW, "medium risk requires review");

        d = engine.evaluate(request(expert("A", "same", .99, 1), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.REVIEW, "insufficient evidence requires review");

        d = engine.evaluate(request(expert("A", "same", .70, 5), expert("B", "same", .90, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.REVIEW, "low confidence requires review");

        d = engine.evaluate(request(expert("A", "same", Double.NaN, 5),
                expert("B", "same", .90, 5), SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN, "invalid confidence abstains");

        d = engine.evaluate(request(expert("A", "same", .90, 5), expert("B", "same", .90, 5),
                SiroDecisionEngine.Risk.LOW, Double.NaN, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN, "invalid OOD score abstains");

        d = engine.evaluate(request(expert("A", "same", .95, 5), expert("A", "same", .95, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        check(d.outcome == SiroDecisionEngine.Outcome.ABSTAIN
                && "EXPERT_IDENTITIES_NOT_DISTINCT".equals(d.reason),
                "duplicate expert identity abstains");

        check(engine.evaluate(null).outcome == SiroDecisionEngine.Outcome.ABSTAIN,
                "null request abstains");

        System.out.println("SIRO_TESTS_PASSED=" + passed);
    }
}
