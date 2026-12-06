package org.saada.agent;

/**
 * Deterministic safety and agreement gate for two independently produced expert outputs.
 *
 * This class does not generate answers, confidence scores, evidence, or calibration.
 * Callers must supply both expert results. It never executes tools or external actions.
 */
public final class SiroDecisionEngine {
    public enum Risk { LOW, MEDIUM, HIGH, CRITICAL }
    public enum Outcome { ACCEPT, REVIEW, ABSTAIN }

    public static final class ExpertResult {
        public final String expertId;
        public final String answer;
        public final double confidence;
        public final int evidenceCount;
        public final boolean available;

        public ExpertResult(String expertId, String answer, double confidence,
                            int evidenceCount, boolean available) {
            this.expertId = expertId;
            this.answer = answer;
            this.confidence = confidence;
            this.evidenceCount = evidenceCount;
            this.available = available;
        }
    }

    public static final class Request {
        public final ExpertResult expertA;
        public final ExpertResult expertB;
        public final Risk risk;
        public final double outOfDistributionScore;
        public final boolean criticalAction;
        /** Must come from an independently evaluated calibration report, never self-attestation. */
        public final boolean independentCalibrationVerified;

        public Request(ExpertResult expertA, ExpertResult expertB, Risk risk,
                       double outOfDistributionScore, boolean criticalAction,
                       boolean independentCalibrationVerified) {
            this.expertA = expertA;
            this.expertB = expertB;
            this.risk = risk;
            this.outOfDistributionScore = outOfDistributionScore;
            this.criticalAction = criticalAction;
            this.independentCalibrationVerified = independentCalibrationVerified;
        }
    }

    public static final class Decision {
        public final Outcome outcome;
        public final String reason;
        public final boolean agreement;
        public final double minimumConfidence;

        private Decision(Outcome outcome, String reason, boolean agreement,
                         double minimumConfidence) {
            this.outcome = outcome;
            this.reason = reason;
            this.agreement = agreement;
            this.minimumConfidence = minimumConfidence;
        }
    }

    private static final double ACCEPT_CONFIDENCE = 0.80;
    private static final double MAX_ACCEPT_OOD = 0.20;
    private static final int MIN_EVIDENCE_PER_EXPERT = 2;

    public Decision evaluate(Request request) {
        if (request == null || request.risk == null) {
            return decision(Outcome.ABSTAIN, "INVALID_REQUEST", false, 0.0);
        }
        if (request.criticalAction || request.risk == Risk.CRITICAL
                || request.risk == Risk.HIGH) {
            return decision(Outcome.ABSTAIN, "HIGH_OR_CRITICAL_RISK", false, 0.0);
        }
        if (!validExpert(request.expertA) || !validExpert(request.expertB)) {
            return decision(Outcome.ABSTAIN, "MISSING_OR_INVALID_EXPERT_OUTPUT", false, 0.0);
        }
        if (request.expertA.expertId.equals(request.expertB.expertId)) {\n            return decision(Outcome.ABSTAIN, "EXPERT_IDENTITIES_NOT_DISTINCT", false, 0.0);\n        }\n        if (!Double.isFinite(request.outOfDistributionScore)
                || request.outOfDistributionScore < 0.0
                || request.outOfDistributionScore > 1.0) {
            return decision(Outcome.ABSTAIN, "INVALID_OOD_SCORE", false, 0.0);
        }
        if (request.outOfDistributionScore > 0.65) {
            return decision(Outcome.ABSTAIN, "OUT_OF_DISTRIBUTION", false,
                    Math.min(request.expertA.confidence, request.expertB.confidence));
        }

        boolean agreement = normalize(request.expertA.answer)
                .equals(normalize(request.expertB.answer));
        double minConfidence = Math.min(request.expertA.confidence,
                request.expertB.confidence);

        if (!agreement) {
            return decision(Outcome.REVIEW, "EXPERT_DISAGREEMENT", false, minConfidence);
        }
        if (request.expertA.evidenceCount < MIN_EVIDENCE_PER_EXPERT
                || request.expertB.evidenceCount < MIN_EVIDENCE_PER_EXPERT) {
            return decision(Outcome.REVIEW, "INSUFFICIENT_EVIDENCE", true, minConfidence);
        }
        if (request.risk == Risk.MEDIUM) {
            return decision(Outcome.REVIEW, "MEDIUM_RISK_REQUIRES_HUMAN_REVIEW", true,
                    minConfidence);
        }
        if (!request.independentCalibrationVerified) {
            return decision(Outcome.REVIEW, "INDEPENDENT_CALIBRATION_NOT_VERIFIED", true,
                    minConfidence);
        }
        if (request.outOfDistributionScore > MAX_ACCEPT_OOD) {
            return decision(Outcome.REVIEW, "OOD_SCORE_ABOVE_ACCEPTANCE_LIMIT", true,
                    minConfidence);
        }
        if (minConfidence < ACCEPT_CONFIDENCE) {
            return decision(Outcome.REVIEW, "CONFIDENCE_BELOW_ACCEPTANCE_LIMIT", true,
                    minConfidence);
        }
        return decision(Outcome.ACCEPT, "AGREEMENT_AND_GATES_PASSED", true, minConfidence);
    }

    private boolean validExpert(ExpertResult expert) {
        return expert != null && expert.available
                && expert.expertId != null && !expert.expertId.trim().isEmpty()
                && expert.answer != null && !expert.answer.trim().isEmpty()
                && Double.isFinite(expert.confidence)
                && expert.confidence >= 0.0 && expert.confidence <= 1.0
                && expert.evidenceCount >= 0;
    }

    private String normalize(String answer) {
        return answer.trim().replaceAll("\\s+", " ").toLowerCase(java.util.Locale.ROOT);
    }

    private Decision decision(Outcome outcome, String reason, boolean agreement,
                              double confidence) {
        return new Decision(outcome, reason, agreement, confidence);
    }
}
