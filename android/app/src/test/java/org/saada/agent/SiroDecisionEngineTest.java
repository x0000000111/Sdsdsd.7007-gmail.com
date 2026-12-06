package org.saada.agent;

import org.junit.Test;
import static org.junit.Assert.*;

public class SiroDecisionEngineTest {
    private final SiroDecisionEngine engine = new SiroDecisionEngine();

    private SiroDecisionEngine.ExpertResult expert(String id, String answer,
                                                    double confidence, int evidence) {
        return new SiroDecisionEngine.ExpertResult(id, answer, confidence, evidence, true);
    }

    private SiroDecisionEngine.Request request(
            SiroDecisionEngine.ExpertResult a, SiroDecisionEngine.ExpertResult b,
            SiroDecisionEngine.Risk risk, double ood, boolean critical, boolean calibrated) {
        return new SiroDecisionEngine.Request(a, b, risk, ood, critical, calibrated);
    }

    @Test public void coldStartWithoutIndependentCalibrationNeverAutoAccepts() {
        SiroDecisionEngine.Decision d = engine.evaluate(request(
                expert("A", "answer", .99, 5), expert("B", "answer", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, false));
        assertEquals(SiroDecisionEngine.Outcome.REVIEW, d.outcome);
        assertEquals("INDEPENDENT_CALIBRATION_NOT_VERIFIED", d.reason);
    }

    @Test public void acceptsOnlyWhenEveryGatePasses() {
        SiroDecisionEngine.Decision d = engine.evaluate(request(
                expert("A", "Same answer", .90, 3), expert("B", " same   answer ", .85, 4),
                SiroDecisionEngine.Risk.LOW, .10, false, true));
        assertEquals(SiroDecisionEngine.Outcome.ACCEPT, d.outcome);
        assertTrue(d.agreement);
    }

    @Test public void missingExpertAbstains() {
        SiroDecisionEngine.Decision d = engine.evaluate(request(
                expert("A", "answer", .99, 5), null,
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, d.outcome);
        assertEquals("MISSING_OR_INVALID_EXPERT_OUTPUT", d.reason);
    }

    @Test public void disagreementRequiresReview() {
        SiroDecisionEngine.Decision d = engine.evaluate(request(
                expert("A", "answer one", .99, 5), expert("B", "answer two", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true));
        assertEquals(SiroDecisionEngine.Outcome.REVIEW, d.outcome);
        assertFalse(d.agreement);
    }

    @Test public void highAndCriticalRiskAbstain() {
        for (SiroDecisionEngine.Risk risk : new SiroDecisionEngine.Risk[] {
                SiroDecisionEngine.Risk.HIGH, SiroDecisionEngine.Risk.CRITICAL }) {
            assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(request(
                    expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                    risk, .01, false, true)).outcome);
        }
    }

    @Test public void criticalActionAbstainsEvenWhenRiskLabelIsLow() {
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(request(
                expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, true, true)).outcome);
    }

    @Test public void outOfDistributionInputAbstains() {
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(request(
                expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .90, false, true)).outcome);
    }

    @Test public void mediumRiskAndInsufficientEvidenceRequireReview() {
        assertEquals(SiroDecisionEngine.Outcome.REVIEW, engine.evaluate(request(
                expert("A", "same", .99, 5), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.MEDIUM, .01, false, true)).outcome);
        assertEquals(SiroDecisionEngine.Outcome.REVIEW, engine.evaluate(request(
                expert("A", "same", .99, 1), expert("B", "same", .99, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true)).outcome);
    }

    @Test public void lowConfidenceRequiresReview() {
        assertEquals(SiroDecisionEngine.Outcome.REVIEW, engine.evaluate(request(
                expert("A", "same", .70, 5), expert("B", "same", .90, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true)).outcome);
    }

    @Test public void invalidConfidenceOrOodAbstains() {
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(request(
                expert("A", "same", Double.NaN, 5), expert("B", "same", .90, 5),
                SiroDecisionEngine.Risk.LOW, .01, false, true)).outcome);
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(request(
                expert("A", "same", .90, 5), expert("B", "same", .90, 5),
                SiroDecisionEngine.Risk.LOW, Double.NaN, false, true)).outcome);
    }

    @Test public void nullRequestAbstains() {
        assertEquals(SiroDecisionEngine.Outcome.ABSTAIN, engine.evaluate(null).outcome);
    }
}
