"""Wire ingress and egress codec."""

from __future__ import annotations

import dataclasses as _dataclasses
import json as _json
import types as _types
import typing as _typing

from span.core.rejection import StructuralFault, StructuralValidationError

_PUBLIC_TYPE_TAGS: _typing.Mapping[str, str] = _types.MappingProxyType(
    {
        "span.core.model.administration.InitializeRepositoryRequest": "InitializeRepositoryRequest",
        "span.core.model.administration.InitializeRepositoryResult": "InitializeRepositoryResult",
        "span.core.model.answers.AmbiguousSurface": "AmbiguousSurface",
        "span.core.model.answers.AcceptedDetailUnavailable": "AcceptedDetailUnavailable",
        "span.core.model.answers.Answer": "Answer",
        "span.core.model.answers.AnswerGroup": "AnswerGroup",
        "span.core.model.answers.SurfaceSetResult": "SurfaceSetResult",
        "span.core.model.answers.SurfaceOutcome": "SurfaceOutcome",
        "span.core.model.answers.SurfaceOutcomePart": "SurfaceOutcomePart",
        "span.core.model.answers.SurfaceOutcomesPart": "SurfaceOutcomesPart",
        "span.core.model.commands.SurfaceSetSelector": "SurfaceSetSelector",
        "span.core.model.answers.PlacementsPart": "PlacementsPart",
        "span.core.model.answers.UnresolvedPart": "UnresolvedPart",
        "span.core.model.answers.MemberRepositoryIdsPart": "MemberRepositoryIdsPart",
        "span.core.model.answers.StatusFindingsPart": "StatusFindingsPart",
        "span.core.model.answers.ValidationFindingsPart": "ValidationFindingsPart",
        "span.core.model.answers.GraphFindingsPart": "GraphFindingsPart",
        "span.core.model.answers.MemberDeclarationRefsPart": "MemberDeclarationRefsPart",
        "span.core.model.answers.ParticipationEffectsPart": "ParticipationEffectsPart",
        "span.core.model.answers.AcceptedDependencyEffectsPart": "AcceptedDependencyEffectsPart",
        "span.core.model.answers.DependentEffectRefsPart": "DependentEffectRefsPart",
        "span.core.model.answers.VerificationHistoryPart": "VerificationHistoryPart",
        "span.core.model.answers.EvidenceRefsPart": "EvidenceRefsPart",
        "span.core.model.answers.AuditBasisPart": "AuditBasisPart",
        "span.core.model.answers.VerificationObservationsPart": "VerificationObservationsPart",
        "span.core.model.answers.EnvironmentLimitationsPart": "EnvironmentLimitationsPart",
        "span.core.model.answers.ObservationQualificationsPart": "ObservationQualificationsPart",
        "span.core.model.answers.SupportFindingsPart": "SupportFindingsPart",
        "span.core.model.answers.LimitationsPart": "LimitationsPart",
        "span.core.model.answers.ChallengeDispositionsPart": "ChallengeDispositionsPart",
        "span.core.model.answers.ResolutionConclusionsPart": "ResolutionConclusionsPart",
        "span.core.model.answers.ResolutionWithdrawnPart": "ResolutionWithdrawnPart",
        "span.core.model.answers.ResolutionEvidencePart": "ResolutionEvidencePart",
        "span.core.model.answers.VerificationRunsPart": "VerificationRunsPart",
        "span.core.model.answers.AcceptedRevisionEffectsPart": "AcceptedRevisionEffectsPart",
        "span.core.model.answers.HistoricalUnderstandingVersionsPart": "HistoricalUnderstandingVersionsPart",
        "span.core.model.answers.HistoricalVerificationRunIdsPart": "HistoricalVerificationRunIdsPart",
        "span.core.model.answers.HistoricalChallengeIdsPart": "HistoricalChallengeIdsPart",
        "span.core.model.answers.RecordedRevisionEffectsPart": "RecordedRevisionEffectsPart",
        "span.core.model.answers.AcceptedChallengeDispositionsPart": "AcceptedChallengeDispositionsPart",
        "span.core.model.answers.AffectedSurfacesPart": "AffectedSurfacesPart",
        "span.core.model.answers.AffectedConclusionsPart": "AffectedConclusionsPart",
        "span.core.model.answers.PriorConclusionsPart": "PriorConclusionsPart",
        "span.core.model.answers.ChallengeTargetsPart": "ChallengeTargetsPart",
        "span.core.model.answers.ChallengeEvidencePart": "ChallengeEvidencePart",
        "span.core.model.answers.ConclusionsPart": "ConclusionsPart",
        "span.core.model.answers.GroupsPart": "GroupsPart",
        "span.core.model.answers.GroupConclusionsPart": "GroupConclusionsPart",
        "span.core.model.answers.GapsPart": "GapsPart",
        "span.core.model.answers.HistoricalPart": "HistoricalPart",
        "span.core.model.answers.ChangedEvidencePart": "ChangedEvidencePart",
        "span.core.model.answers.MissingPart": "MissingPart",
        "span.core.model.answers.SourcePointersPart": "SourcePointersPart",
        "span.core.model.answers.PendingRefsPart": "PendingRefsPart",
        "span.core.model.answers.StaleRefsPart": "StaleRefsPart",
        "span.core.model.answers.DescendantsPart": "DescendantsPart",
        "span.core.model.answers.VerificationPart": "VerificationPart",
        "span.core.model.answers.AuditConclusionsPart": "AuditConclusionsPart",
        "span.core.model.answers.ChallengesPart": "ChallengesPart",
        "span.core.model.answers.CurationsPart": "CurationsPart",
        "span.core.model.answers.AmbiguousCandidatesPart": "AmbiguousCandidatesPart",
        "span.core.model.answers.ResultPage": "ResultPage",
        "span.core.model.answers.Challenged": "Challenged",
        "span.core.model.answers.Changed": "Changed",
        "span.core.model.effects.ChangedConclusion": "ChangedConclusion",
        "span.core.model.effects.EffectDisposition": "EffectDisposition",
        "span.core.model.effects.ChangedSurface": "ChangedSurface",
        "span.core.model.answers.FunctionalPyramidRecorded": "FunctionalPyramidRecorded",
        "span.core.model.answers.ConclusionView": "ConclusionView",
        "span.core.model.answers.Gap": "Gap",
        "span.core.model.answers.HistoricalConclusion": "HistoricalConclusion",
        "span.core.model.answers.Rejected": "Rejected",
        "span.core.model.answers.SurfaceDeclared": "SurfaceDeclared",
        "span.core.model.answers.Unavailable": "Unavailable",
        "span.core.model.support.VerificationView": "VerificationView",
        "span.core.model.claims.CapabilityMembershipValue": "CapabilityMembershipValue",
        "span.core.model.claims.ConfigurationEnvironmentValue": "ConfigurationEnvironmentValue",
        "span.core.model.claims.ExecutedVerification": "ExecutedVerification",
        "span.core.model.claims.InvariantConstraintValue": "InvariantConstraintValue",
        "span.core.model.claims.LifecycleStateValue": "LifecycleStateValue",
        "span.core.model.claims.OwnershipCustodyValue": "OwnershipCustodyValue",
        "span.core.model.claims.PurposeValue": "PurposeValue",
        "span.core.model.claims.RecordedConflict": "RecordedConflict",
        "span.core.model.claims.RepresentationContractValue": "RepresentationContractValue",
        "span.core.model.claims.ResponsibilityValue": "ResponsibilityValue",
        "span.core.model.claims.SemanticClaim": "SemanticClaim",
        "span.core.model.claims.SemanticConflict": "SemanticConflict",
        "span.core.model.claims.SemanticRelationship": "SemanticRelationship",
        "span.core.model.claims.TransformationOwnershipValue": "TransformationOwnershipValue",
        "span.core.model.claims.VerificationRecord": "VerificationRecord",
        "span.core.model.claims.VerificationStatus": "VerificationStatus",
        "span.core.model.claims.VerificationValue": "VerificationValue",
        "span.core.model.commands.AskRequest": "AskRequest",
        "span.core.model.commands.ChallengeConclusionRef": "ChallengeConclusionRef",
        "span.core.model.commands.ChallengeRaise": "ChallengeRaise",
        "span.core.model.commands.ConclusionContentDraft": "ConclusionContentDraft",
        "span.core.model.commands.ConfirmConclusion": "ConfirmConclusion",
        "span.core.model.commands.CurateConclusion": "CurateConclusion",
        "span.core.model.commands.ContextBoundTarget": "context_bound",
        "span.core.model.commands.CorrectConclusion": "CorrectConclusion",
        "span.core.model.commands.CreateChallengeCommand": "create_challenge",
        "span.core.model.commands.CreateUnderstandingCommand": "create_understanding",
        "span.core.model.commands.ExplicitTarget": "explicit",
        "span.core.model.commands.GapDraft": "GapDraft",
        "span.core.model.commands.ProposedConclusion": "ProposedConclusion",
        "span.core.model.commands.ReconsiderRequest": "ReconsiderRequest",
        "span.core.model.commands.RecordVerificationCommand": "record_verification",
        "span.core.model.commands.ReplaceConclusion": "ReplaceConclusion",
        "span.core.model.commands.ResolvedChallengeDisposition": "resolved",
        "span.core.model.commands.StartContextRequest": "StartContextRequest",
        "span.core.model.commands.UnresolvedChallengeDisposition": "unresolved",
        "span.core.model.commands.UpdateUnderstandingCommand": "update_understanding",
        "span.core.model.commands.WithdrawConclusion": "WithdrawConclusion",
        "span.core.model.investigation.AdmittedEvidence": "AdmittedEvidence",
        "span.core.model.investigation.AlreadyAdmittedEvidence": "AlreadyAdmittedEvidence",
        "span.core.model.investigation.DiscoveryObservation": "DiscoveryObservation",
        "span.core.model.investigation.EvidenceAdmissionView": "EvidenceAdmissionView",
        "span.core.model.investigation.EvidenceRequest": "EvidenceRequest",
        "span.core.model.investigation.EvidenceSourceFailure": "EvidenceSourceFailure",
        "span.core.model.investigation.InvestigationContext": "InvestigationContext",
        "span.core.model.investigation.InvestigationContextRef": "InvestigationContextRef",
        "span.core.model.investigation.LifecycleRetention": "LifecycleRetention",
        "span.core.model.investigation.OmittedEvidence": "OmittedEvidence",
        "span.core.model.investigation.SourceObservation": "SourceObservation",
        "span.core.model.investigation.SourceRange": "SourceRange",
        "span.core.model.outcomes.ChallengeRecorded": "ChallengeRecorded",
        "span.core.model.outcomes.UnderstandingRecorded": "UnderstandingRecorded",
        "span.core.model.outcomes.RecordedRevisionEffect": "RecordedRevisionEffect",
        "span.core.model.outcomes.VerificationRecorded": "VerificationRecorded",
        "span.core.model.primitives.AnswerId": "AnswerId",
        "span.core.model.primitives.AuthorityApplicability": "AuthorityApplicability",
        "span.core.model.primitives.AuthorityBinding": "AuthorityBinding",
        "span.core.model.primitives.AuthoritySupport": "AuthoritySupport",
        "span.core.model.primitives.BoundInfo": "BoundInfo",
        "span.core.model.primitives.CandidateAuthority": "CandidateAuthority",
        "span.core.model.primitives.ChallengeId": "ChallengeId",
        "span.core.model.primitives.ChallengeTargetRef": "ChallengeTargetRef",
        "span.core.model.primitives.ChallengeRevision": "ChallengeRevision",
        "span.core.model.primitives.ClaimId": "ClaimId",
        "span.core.model.primitives.ClaimRef": "claim",
        "span.core.model.primitives.ConclusionId": "ConclusionId",
        "span.core.model.primitives.ConclusionRevisionNumber": "ConclusionRevisionNumber",
        "span.core.model.primitives.ConclusionRevisionRef": "ConclusionRevisionRef",
        "span.core.model.primitives.DeclaredPrecedence": "DeclaredPrecedence",
        "span.core.model.primitives.DiscoveryObservationId": "DiscoveryObservationId",
        "span.core.model.primitives.EvidenceId": "EvidenceId",
        "span.core.model.primitives.EvidenceIdRef": "EvidenceIdRef",
        "span.core.model.primitives.EvidenceRef": "evidence",
        "span.core.model.primitives.EvidenceScope": "EvidenceScope",
        "span.core.model.primitives.Freshness": "Freshness",
        "span.core.model.primitives.FreshnessItem": "FreshnessItem",
        "span.core.model.primitives.HandleLifespan": "HandleLifespan",
        "span.core.model.primitives.ImpactItem": "ImpactItem",
        "span.core.model.primitives.InvestigationContextId": "InvestigationContextId",
        "span.core.model.primitives.ProposedChange": "ProposedChange",
        "span.core.model.primitives.QueryBounds": "QueryBounds",
        "span.core.model.primitives.RelationshipId": "RelationshipId",
        "span.core.model.primitives.RelationshipRef": "relationship",
        "span.core.model.primitives.RequestId": "RequestId",
        "span.core.model.primitives.SemanticBasis": "SemanticBasis",
        "span.core.model.primitives.ServiceBoundsPolicy": "ServiceBoundsPolicy",
        "span.core.model.primitives.SourceObservationId": "SourceObservationId",
        "span.core.model.primitives.Subject": "Subject",
        "span.core.model.primitives.SubjectCandidate": "SubjectCandidate",
        "span.core.model.primitives.SubjectId": "SubjectId",
        "span.core.model.primitives.SubjectResolution": "SubjectResolution",
        "span.core.model.primitives.SubjectSelector": "SubjectSelector",
        "span.core.model.primitives.UnderstandingId": "UnderstandingId",
        "span.core.model.primitives.UnderstandingVersionNumber": "UnderstandingVersionNumber",
        "span.core.model.primitives.VerificationRunId": "VerificationRunId",
        "span.core.model.recording.AcceptedVerificationEffect": "AcceptedVerificationEffect",
        "span.core.model.primitives.ContentDigest": "ContentDigest",
        "span.core.model.recording.ReceiptDecision": "ReceiptDecision",
        "span.core.model.recording.RecordingIdentity": "RecordingIdentity",
        "span.core.model.recording.RecordingKey": "RecordingKey",
        "span.core.model.recording.RecordReceipt": "RecordReceipt",
        "span.core.model.primitives.RequestBinding": "RequestBinding",
        "span.core.model.repository.RepositoryIdentity": "RepositoryIdentity",
        "span.core.model.repository.RepositoryState": "RepositoryState",
        "span.core.model.functional_pyramid.FunctionalDirectoryScope": "FunctionalDirectoryScope",
        "span.core.model.functional_pyramid.FunctionalDocumentDeclaration": "FunctionalDocumentDeclaration",
        "span.core.model.functional_pyramid.FunctionalDocumentIdentity": "FunctionalDocumentIdentity",
        "span.core.model.functional_pyramid.FunctionalDocumentPlacement": "FunctionalDocumentPlacement",
        "span.core.model.functional_pyramid.FunctionalDocumentRef": "FunctionalDocumentRef",
        "span.core.model.functional_pyramid.FunctionalDocumentRoute": "FunctionalDocumentRoute",
        "span.core.model.functional_pyramid.FunctionalPyramidBootstrap": "FunctionalPyramidBootstrap",
        "span.core.model.functional_pyramid.FunctionalPyramidCandidate": "FunctionalPyramidCandidate",
        "span.core.model.functional_pyramid.FunctionalPyramidCandidateSelector": "FunctionalPyramidCandidateSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidDeclaration": "FunctionalPyramidDeclaration",
        "span.core.model.functional_pyramid.FunctionalPyramidDirectorySelector": "FunctionalPyramidDirectorySelector",
        "span.core.model.functional_pyramid.FunctionalPyramidPath": "FunctionalPyramidPath",
        "span.core.model.functional_pyramid.FunctionalPyramidCoverageView": "FunctionalPyramidCoverageView",
        "span.core.model.functional_pyramid.FunctionalPyramidPlacementView": "FunctionalPyramidPlacementView",
        "span.core.model.functional_pyramid.FunctionalPyramidPublicFinding": "FunctionalPyramidPublicFinding",
        "span.core.model.functional_pyramid.FunctionalPyramidValidationFinding": "FunctionalPyramidValidationFinding",
        "span.core.model.functional_pyramid.FunctionalPyramidId": "FunctionalPyramidId",
        "span.core.model.functional_pyramid.FunctionalPyramidMemberIntent": "FunctionalPyramidMemberIntent",
        "span.core.model.functional_pyramid.FunctionalPyramidMemberView": "FunctionalPyramidMemberView",
        "span.core.model.functional_pyramid.FunctionalPyramidParticipation": "FunctionalPyramidParticipation",
        "span.core.model.functional_pyramid.FunctionalPyramidParticipationEffect": "FunctionalPyramidParticipationEffect",
        "span.core.model.functional_pyramid.FunctionalPyramidReceiptSelector": "FunctionalPyramidReceiptSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidSelector": "FunctionalPyramidSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidStatus": "FunctionalPyramidStatus",
        "span.core.model.functional_pyramid.FunctionalPyramidUnavailable": "FunctionalPyramidUnavailable",
        "span.core.model.functional_pyramid.FunctionalPyramidVersion": "FunctionalPyramidVersion",
        "span.core.model.functional_pyramid.FunctionalPyramidView": "FunctionalPyramidView",
        "span.core.model.functional_pyramid.FunctionalRouteIdentity": "FunctionalRouteIdentity",
        "span.core.model.functional_pyramid.FunctionalRouteProvenance": "FunctionalRouteProvenance",
        "span.core.model.functional_pyramid.FunctionalRouteSupport": "FunctionalRouteSupport",
        "span.core.model.functional_pyramid.RetrievedFunctionalPyramidReceipt": "RetrievedFunctionalPyramidReceipt",
        "span.core.model.support.AuthoritySupportDependency": "AuthoritySupportDependency",
        "span.core.model.support.ConclusionQualification": "ConclusionQualification",
        "span.core.model.support.ConclusionSupport": "ConclusionSupport",
        "span.core.model.support.DependencyFinding": "DependencyFinding",
        "span.core.model.support.DiscoverySupport": "DiscoverySupport",
        "span.core.model.support.ObservationQualification": "ObservationQualification",
        "span.core.model.support.ObservationSupport": "ObservationSupport",
        "span.core.model.support.PremiseSupport": "PremiseSupport",
        "span.core.model.support.SourceSupport": "SourceSupport",
        "span.core.model.support.SourceSupportBasis": "SourceSupportBasis",
        "span.core.model.support.DiscoverySupportBasis": "DiscoverySupportBasis",
        "span.core.model.support.AuthoritySupportBasis": "AuthoritySupportBasis",
        "span.core.model.support.PremiseSupportBasis": "PremiseSupportBasis",
        "span.core.model.support.GovernanceSupportBasis": "GovernanceSupportBasis",
        "span.core.model.support.UnavailableSupportBasis": "UnavailableSupportBasis",
        "span.core.model.support.SupportFinding": "SupportFinding",
        "span.core.model.support.SupportEvaluation": "SupportEvaluation",
        "span.core.model.support.SupportQualification": "SupportQualification",
        "span.core.model.support.SupportUnavailable": "SupportUnavailable",
        "span.core.model.support.UnderstandingQualification": "UnderstandingQualification",
        "span.core.model.support.UnderstandingSupport": "UnderstandingSupport",
        "span.core.model.support.VerificationQualification": "VerificationQualification",
        "span.core.model.support.VerificationSupport": "VerificationSupport",
        "span.core.model.surfaces.PendingConclusionRef": "PendingConclusionRef",
        "span.core.model.surfaces.StaleConclusionRef": "StaleConclusionRef",
        "span.core.model.surfaces.AcceptedDependencyEffect": "AcceptedDependencyEffect",
        "span.core.model.surfaces.AcceptedDependencyEffects": "AcceptedDependencyEffects",
        "span.core.model.surfaces.AcceptedSurfaceEffect": "AcceptedSurfaceEffect",
        "span.core.model.surfaces.Surface": "Surface",
        "span.core.model.surfaces.SurfaceBoundary": "SurfaceBoundary",
        "span.core.model.surfaces.SurfaceKey": "SurfaceKey",
        "span.core.model.surfaces.SurfaceReference": "SurfaceReference",
        "span.core.model.surfaces.SurfaceStatus": "SurfaceStatus",
        "span.core.model.surfaces.SurfaceStatusSubject": "SURFACE",
        "span.core.model.surfaces.QuestionStatusSubject": "QUESTION",
        "span.core.model.surfaces.UnderstandingStatusSubject": "UNDERSTANDING",
        "span.core.model.surfaces.SurfaceStatusSummary": "SurfaceStatusSummary",
        "span.core.model.surfaces.SurfaceStatusUnavailable": "SurfaceStatusUnavailable",
        "span.core.model.understanding.Challenge": "Challenge",
        "span.core.model.understanding.ChallengeFacts": "ChallengeFacts",
        "span.core.model.understanding.ChallengeView": "ChallengeView",
        "span.core.model.understanding.ChallengeResolutionFacts": "ChallengeResolutionFacts",
        "span.core.model.understanding.ChallengeResolutionView": "ChallengeResolutionView",
        "span.core.model.understanding.ChallengeDispositionDecision": "ChallengeDispositionDecision",
        "span.core.model.understanding.AcceptedResolvedChallengeDisposition": "AcceptedResolvedChallengeDisposition",
        "span.core.model.understanding.AcceptedUnresolvedChallengeDisposition": "AcceptedUnresolvedChallengeDisposition",
        "span.core.model.understanding.ChallengeResolution": "ChallengeResolution",
        "span.core.model.understanding.ConclusionRevision": "ConclusionRevision",
        "span.core.model.understanding.AcceptedRevisionEffect": "AcceptedRevisionEffect",
        "span.core.model.understanding.AcceptedUnderstandingEffect": "AcceptedUnderstandingEffect",
        "span.core.model.understanding.AcceptedChallengeOpeningEffect": "AcceptedChallengeOpeningEffect",
        "span.core.model.understanding.AcceptedChallengeDispositionRef": "AcceptedChallengeDispositionRef",
        "span.core.model.understanding.CurationDisposition": "CurationDisposition",
        "span.core.model.understanding.CurrentUnderstandingSelector": "CurrentUnderstandingSelector",
        "span.core.model.understanding.PendingCuration": "PendingCuration",
        "span.core.model.understanding.PendingCurationItem": "PendingCurationItem",
        "span.core.model.understanding.PendingCurationSelector": "PendingCurationSelector",
        "span.core.model.understanding.ReassessRequest": "ReassessRequest",
        "span.core.model.understanding.ReceiptRetrievalSelector": "ReceiptRetrievalSelector",
        "span.core.model.understanding.RecordedQuestionGap": "RecordedQuestionGap",
        "span.core.model.understanding.RecordedQuestionSelector": "RecordedQuestionSelector",
        "span.core.model.understanding.ResolvedChallengeRecord": "ResolvedChallengeRecord",
        "span.core.model.understanding.RetrievedReceipt": "RetrievedReceipt",
        "span.core.model.understanding.AcceptedVerificationReceipt": "AcceptedVerificationReceipt",
        "span.core.model.understanding.AcceptedUnderstandingReceipt": "AcceptedUnderstandingReceipt",
        "span.core.model.understanding.AcceptedChallengeReceipt": "AcceptedChallengeReceipt",
        "span.core.model.primitives.HistoricalAcceptanceDetailUnavailable": "HistoricalAcceptanceDetailUnavailable",
        "span.core.model.primitives.UnderstandingVersionRef": "UnderstandingVersionRef",
        "span.core.model.understanding.RetrievedUnderstanding": "RetrievedUnderstanding",
        "span.core.model.understanding.AuditConclusion": "AuditConclusion",
        "span.core.model.understanding.SupportedAuditContent": "SupportedAuditContent",
        "span.core.model.understanding.WithdrawnAuditContent": "WithdrawnAuditContent",
        "span.core.model.understanding.SupportedConclusion": "SupportedConclusion",
        "span.core.model.understanding.Understanding": "Understanding",
        "span.core.model.understanding.UnderstandingSnapshotSelector": "UnderstandingSnapshotSelector",
        "span.core.model.understanding.UnderstandingVersion": "UnderstandingVersion",
        "span.core.model.understanding.UnresolvedChallengeRecord": "UnresolvedChallengeRecord",
        "span.core.model.understanding.WithdrawnConclusion": "WithdrawnConclusion",
        "span.core.model.verification.ProposedVerificationRun": "ProposedVerificationRun",
        "span.core.model.verification.VerificationRun": "VerificationRun",
        "span.core.model.verification.VerificationRunFacts": "VerificationRunFacts",
        "span.core.model.verification.VerificationScope": "VerificationScope",
        "span.core.schema.record_wire.AddConclusionWire": "AddConclusion",
        "span.core.schema.record_wire.AdmittedDiscoverySupportWire": "admitted_discovery",
        "span.core.schema.record_wire.AdmittedSourceSupportWire": "admitted_source",
        "span.core.schema.record_wire.AuthoritySupportWire": "authority",
        "span.core.schema.record_wire.ConclusionRefWire": "ConclusionRef",
        "span.core.schema.record_wire.ConfirmConclusionWire": "ConfirmConclusion",
        "span.core.schema.record_wire.CorrectConclusionWire": "CorrectConclusion",
        "span.core.schema.record_wire.CurateConclusionWire": "CurateConclusion",
        "span.core.schema.record_wire.DiscoveryBoundarySupportWire": "discovery",
        "span.core.schema.record_wire.DiscoveryScopeWire": "DiscoveryScope",
        "span.core.schema.record_wire.GapWire": "GapInput",
        "span.core.schema.record_wire.IdentityWire": "IdentityInput",
        "span.core.schema.record_wire.PremiseSupportWire": "premise",
        "span.core.schema.record_wire.RangeWire": "Range",
        "span.core.schema.record_wire.RecordActionsWire": "RecordActions",
        "span.core.schema.record_wire.RecordRequestWire": "RecordRequest",
        "span.core.schema.record_wire.RecordWireResolver": "RecordWireResolver",
        "span.core.schema.record_wire.ReplaceActionWire": "ReplaceConclusion",
        "span.core.schema.record_wire.ResolvedDispositionWire": "resolved",
        "span.core.schema.record_wire.SourceSupportWire": "source",
        "span.core.schema.record_wire.SurfaceBoundaryWire": "SurfaceBoundaryInput",
        "span.core.schema.record_wire.SurfaceKeyWire": "SurfaceKeyInput",
        "span.core.schema.record_wire.SurfaceWire": "SurfaceInput",
        "span.core.schema.record_wire.UnresolvedDispositionWire": "unresolved",
        "span.core.schema.record_wire.VerificationRunWire": "VerificationRunInput",
        "span.core.schema.record_wire.WithdrawActionWire": "WithdrawConclusion",
        "span.shell.mcp.models.ServiceContext": "ServiceContext",
        "span.shell.mcp.models.ToolError": "ToolError",
        "span.shell.mcp.models.ToolResult": "ToolResult",
    }
)

_PUBLIC_SCHEMA_NAMES: _typing.Mapping[str, str] = _types.MappingProxyType(
    {
        "span.core.model.administration.InitializeRepositoryRequest": "InitializeRepositoryRequest",
        "span.core.model.administration.InitializeRepositoryResult": "InitializeRepositoryResult",
        "span.core.model.answers.AmbiguousSurface": "AmbiguousSurface",
        "span.core.model.answers.AcceptedDetailUnavailable": "AcceptedDetailUnavailable",
        "span.core.model.answers.Answer": "Answer",
        "span.core.model.answers.AnswerGroup": "AnswerGroup",
        "span.core.model.answers.SurfaceSetResult": "SurfaceSetResult",
        "span.core.model.answers.SurfaceOutcome": "SurfaceOutcome",
        "span.core.model.answers.SurfaceOutcomePart": "SurfaceOutcomePart",
        "span.core.model.answers.SurfaceOutcomesPart": "SurfaceOutcomesPart",
        "span.core.model.commands.SurfaceSetSelector": "SurfaceSetSelector",
        "span.core.model.answers.PlacementsPart": "PlacementsPart",
        "span.core.model.answers.UnresolvedPart": "UnresolvedPart",
        "span.core.model.answers.MemberRepositoryIdsPart": "MemberRepositoryIdsPart",
        "span.core.model.answers.StatusFindingsPart": "StatusFindingsPart",
        "span.core.model.answers.ValidationFindingsPart": "ValidationFindingsPart",
        "span.core.model.answers.GraphFindingsPart": "GraphFindingsPart",
        "span.core.model.answers.MemberDeclarationRefsPart": "MemberDeclarationRefsPart",
        "span.core.model.answers.ParticipationEffectsPart": "ParticipationEffectsPart",
        "span.core.model.answers.AcceptedDependencyEffectsPart": "AcceptedDependencyEffectsPart",
        "span.core.model.answers.DependentEffectRefsPart": "DependentEffectRefsPart",
        "span.core.model.answers.VerificationHistoryPart": "VerificationHistoryPart",
        "span.core.model.answers.EvidenceRefsPart": "EvidenceRefsPart",
        "span.core.model.answers.AuditBasisPart": "AuditBasisPart",
        "span.core.model.answers.VerificationObservationsPart": "VerificationObservationsPart",
        "span.core.model.answers.EnvironmentLimitationsPart": "EnvironmentLimitationsPart",
        "span.core.model.answers.ObservationQualificationsPart": "ObservationQualificationsPart",
        "span.core.model.answers.SupportFindingsPart": "SupportFindingsPart",
        "span.core.model.answers.LimitationsPart": "LimitationsPart",
        "span.core.model.answers.ChallengeDispositionsPart": "ChallengeDispositionsPart",
        "span.core.model.answers.ResolutionConclusionsPart": "ResolutionConclusionsPart",
        "span.core.model.answers.ResolutionWithdrawnPart": "ResolutionWithdrawnPart",
        "span.core.model.answers.ResolutionEvidencePart": "ResolutionEvidencePart",
        "span.core.model.answers.VerificationRunsPart": "VerificationRunsPart",
        "span.core.model.answers.AcceptedRevisionEffectsPart": "AcceptedRevisionEffectsPart",
        "span.core.model.answers.HistoricalUnderstandingVersionsPart": "HistoricalUnderstandingVersionsPart",
        "span.core.model.answers.HistoricalVerificationRunIdsPart": "HistoricalVerificationRunIdsPart",
        "span.core.model.answers.HistoricalChallengeIdsPart": "HistoricalChallengeIdsPart",
        "span.core.model.answers.RecordedRevisionEffectsPart": "RecordedRevisionEffectsPart",
        "span.core.model.answers.AcceptedChallengeDispositionsPart": "AcceptedChallengeDispositionsPart",
        "span.core.model.answers.AffectedSurfacesPart": "AffectedSurfacesPart",
        "span.core.model.answers.AffectedConclusionsPart": "AffectedConclusionsPart",
        "span.core.model.answers.PriorConclusionsPart": "PriorConclusionsPart",
        "span.core.model.answers.ChallengeTargetsPart": "ChallengeTargetsPart",
        "span.core.model.answers.ChallengeEvidencePart": "ChallengeEvidencePart",
        "span.core.model.answers.ConclusionsPart": "ConclusionsPart",
        "span.core.model.answers.GroupsPart": "GroupsPart",
        "span.core.model.answers.GroupConclusionsPart": "GroupConclusionsPart",
        "span.core.model.answers.GapsPart": "GapsPart",
        "span.core.model.answers.HistoricalPart": "HistoricalPart",
        "span.core.model.answers.ChangedEvidencePart": "ChangedEvidencePart",
        "span.core.model.answers.MissingPart": "MissingPart",
        "span.core.model.answers.SourcePointersPart": "SourcePointersPart",
        "span.core.model.answers.PendingRefsPart": "PendingRefsPart",
        "span.core.model.answers.StaleRefsPart": "StaleRefsPart",
        "span.core.model.answers.DescendantsPart": "DescendantsPart",
        "span.core.model.answers.VerificationPart": "VerificationPart",
        "span.core.model.answers.AuditConclusionsPart": "AuditConclusionsPart",
        "span.core.model.answers.ChallengesPart": "ChallengesPart",
        "span.core.model.answers.CurationsPart": "CurationsPart",
        "span.core.model.answers.AmbiguousCandidatesPart": "AmbiguousCandidatesPart",
        "span.core.model.answers.ResultPage": "ResultPage",
        "span.core.model.answers.Challenged": "Challenged",
        "span.core.model.answers.Changed": "Changed",
        "span.core.model.effects.ChangedConclusion": "ChangedConclusion",
        "span.core.model.effects.EffectDisposition": "EffectDisposition",
        "span.core.model.effects.ChangedSurface": "ChangedSurface",
        "span.core.model.answers.FunctionalPyramidRecorded": "FunctionalPyramidRecorded",
        "span.core.model.answers.ConclusionView": "ConclusionView",
        "span.core.model.answers.Gap": "Gap",
        "span.core.model.answers.HistoricalConclusion": "HistoricalConclusion",
        "span.core.model.answers.Rejected": "Rejected",
        "span.core.model.answers.SurfaceDeclared": "SurfaceDeclared",
        "span.core.model.answers.Unavailable": "Unavailable",
        "span.core.model.support.VerificationView": "VerificationView",
        "span.core.model.claims.CapabilityMembershipValue": "CapabilityMembershipValue",
        "span.core.model.claims.ConfigurationEnvironmentValue": "ConfigurationEnvironmentValue",
        "span.core.model.claims.ExecutedVerification": "ExecutedVerification",
        "span.core.model.claims.InvariantConstraintValue": "InvariantConstraintValue",
        "span.core.model.claims.LifecycleStateValue": "LifecycleStateValue",
        "span.core.model.claims.OwnershipCustodyValue": "OwnershipCustodyValue",
        "span.core.model.claims.PurposeValue": "PurposeValue",
        "span.core.model.claims.RecordedConflict": "RecordedConflict",
        "span.core.model.claims.RepresentationContractValue": "RepresentationContractValue",
        "span.core.model.claims.ResponsibilityValue": "ResponsibilityValue",
        "span.core.model.claims.SemanticClaim": "SemanticClaim",
        "span.core.model.claims.SemanticConflict": "SemanticConflict",
        "span.core.model.claims.SemanticRelationship": "SemanticRelationship",
        "span.core.model.claims.TransformationOwnershipValue": "TransformationOwnershipValue",
        "span.core.model.claims.VerificationRecord": "VerificationRecord",
        "span.core.model.claims.VerificationStatus": "VerificationStatus",
        "span.core.model.claims.VerificationValue": "VerificationValue",
        "span.core.model.commands.AskRequest": "AskRequest",
        "span.core.model.commands.ChallengeConclusionRef": "ChallengeConclusionRef",
        "span.core.model.commands.ChallengeRaise": "ChallengeRaise",
        "span.core.model.commands.ConclusionContentDraft": "ConclusionContentDraft",
        "span.core.model.commands.ConfirmConclusion": "ConfirmConclusion",
        "span.core.model.commands.CurateConclusion": "CurateConclusion",
        "span.core.model.commands.ContextBoundTarget": "ContextBoundTarget",
        "span.core.model.commands.CorrectConclusion": "CorrectConclusion",
        "span.core.model.commands.CreateChallengeCommand": "CreateChallengeCommand",
        "span.core.model.commands.CreateUnderstandingCommand": "CreateUnderstandingCommand",
        "span.core.model.commands.ExplicitTarget": "ExplicitTarget",
        "span.core.model.commands.GapDraft": "GapDraft",
        "span.core.model.commands.ProposedConclusion": "ProposedConclusion",
        "span.core.model.commands.ReconsiderRequest": "ReconsiderRequest",
        "span.core.model.commands.RecordVerificationCommand": "RecordVerificationCommand",
        "span.core.model.commands.ReplaceConclusion": "ReplaceConclusion",
        "span.core.model.commands.ResolvedChallengeDisposition": "ResolvedChallengeDisposition",
        "span.core.model.commands.StartContextRequest": "StartContextRequest",
        "span.core.model.commands.UnresolvedChallengeDisposition": "UnresolvedChallengeDisposition",
        "span.core.model.commands.UpdateUnderstandingCommand": "UpdateUnderstandingCommand",
        "span.core.model.commands.WithdrawConclusion": "WithdrawConclusion",
        "span.core.model.investigation.AdmittedEvidence": "AdmittedEvidence",
        "span.core.model.investigation.AlreadyAdmittedEvidence": "AlreadyAdmittedEvidence",
        "span.core.model.investigation.DiscoveryObservation": "DiscoveryObservation",
        "span.core.model.investigation.EvidenceAdmissionView": "EvidenceAdmissionView",
        "span.core.model.investigation.EvidenceRequest": "EvidenceRequest",
        "span.core.model.investigation.EvidenceSourceFailure": "EvidenceSourceFailure",
        "span.core.model.investigation.InvestigationContext": "InvestigationContext",
        "span.core.model.investigation.InvestigationContextRef": "InvestigationContextRef",
        "span.core.model.investigation.LifecycleRetention": "LifecycleRetention",
        "span.core.model.investigation.OmittedEvidence": "OmittedEvidence",
        "span.core.model.investigation.SourceObservation": "SourceObservation",
        "span.core.model.investigation.SourceRange": "SourceRange",
        "span.core.model.outcomes.ChallengeRecorded": "ChallengeRecorded",
        "span.core.model.outcomes.UnderstandingRecorded": "UnderstandingRecorded",
        "span.core.model.outcomes.RecordedRevisionEffect": "RecordedRevisionEffect",
        "span.core.model.outcomes.VerificationRecorded": "VerificationRecorded",
        "span.core.model.primitives.AnswerId": "AnswerId",
        "span.core.model.primitives.AuthorityApplicability": "AuthorityApplicability",
        "span.core.model.primitives.AuthorityBinding": "AuthorityBinding",
        "span.core.model.primitives.AuthoritySupport": "AuthoritySupport",
        "span.core.model.primitives.BoundInfo": "BoundInfo",
        "span.core.model.primitives.CandidateAuthority": "CandidateAuthority",
        "span.core.model.primitives.ChallengeId": "ChallengeId",
        "span.core.model.primitives.ChallengeTargetRef": "ChallengeTargetRef",
        "span.core.model.primitives.ChallengeRevision": "ChallengeRevision",
        "span.core.model.primitives.ClaimId": "ClaimId",
        "span.core.model.primitives.ClaimRef": "ClaimRef",
        "span.core.model.primitives.ConclusionId": "ConclusionId",
        "span.core.model.primitives.ConclusionRevisionNumber": "ConclusionRevisionNumber",
        "span.core.model.primitives.ConclusionRevisionRef": "ConclusionRevisionRef",
        "span.core.model.primitives.DeclaredPrecedence": "DeclaredPrecedence",
        "span.core.model.primitives.DiscoveryObservationId": "DiscoveryObservationId",
        "span.core.model.primitives.EvidenceId": "EvidenceId",
        "span.core.model.primitives.EvidenceIdRef": "EvidenceIdRef",
        "span.core.model.primitives.EvidenceRef": "EvidenceRef",
        "span.core.model.primitives.EvidenceScope": "EvidenceScope",
        "span.core.model.primitives.Freshness": "Freshness",
        "span.core.model.primitives.FreshnessItem": "FreshnessItem",
        "span.core.model.primitives.HandleLifespan": "HandleLifespan",
        "span.core.model.primitives.ImpactItem": "ImpactItem",
        "span.core.model.primitives.InvestigationContextId": "InvestigationContextId",
        "span.core.model.primitives.ProposedChange": "ProposedChange",
        "span.core.model.primitives.QueryBounds": "QueryBounds",
        "span.core.model.primitives.RelationshipId": "RelationshipId",
        "span.core.model.primitives.RelationshipRef": "RelationshipRef",
        "span.core.model.primitives.RequestId": "RequestId",
        "span.core.model.primitives.SemanticBasis": "SemanticBasis",
        "span.core.model.primitives.ServiceBoundsPolicy": "ServiceBoundsPolicy",
        "span.core.model.primitives.SourceObservationId": "SourceObservationId",
        "span.core.model.primitives.Subject": "Subject",
        "span.core.model.primitives.SubjectCandidate": "SubjectCandidate",
        "span.core.model.primitives.SubjectId": "SubjectId",
        "span.core.model.primitives.SubjectResolution": "SubjectResolution",
        "span.core.model.primitives.SubjectSelector": "SubjectSelector",
        "span.core.model.primitives.UnderstandingId": "UnderstandingId",
        "span.core.model.primitives.UnderstandingVersionNumber": "UnderstandingVersionNumber",
        "span.core.model.primitives.VerificationRunId": "VerificationRunId",
        "span.core.model.recording.AcceptedVerificationEffect": "AcceptedVerificationEffect",
        "span.core.model.primitives.ContentDigest": "ContentDigest",
        "span.core.model.recording.ReceiptDecision": "ReceiptDecision",
        "span.core.model.recording.RecordingIdentity": "RecordingIdentity",
        "span.core.model.recording.RecordingKey": "RecordingKey",
        "span.core.model.recording.RecordReceipt": "RecordReceipt",
        "span.core.model.primitives.RequestBinding": "RequestBinding",
        "span.core.model.repository.RepositoryIdentity": "RepositoryIdentity",
        "span.core.model.repository.RepositoryState": "RepositoryState",
        "span.core.model.functional_pyramid.FunctionalDirectoryScope": "FunctionalDirectoryScope",
        "span.core.model.functional_pyramid.FunctionalDocumentDeclaration": "FunctionalDocumentDeclaration",
        "span.core.model.functional_pyramid.FunctionalDocumentIdentity": "FunctionalDocumentIdentity",
        "span.core.model.functional_pyramid.FunctionalDocumentPlacement": "FunctionalDocumentPlacement",
        "span.core.model.functional_pyramid.FunctionalDocumentRef": "FunctionalDocumentRef",
        "span.core.model.functional_pyramid.FunctionalDocumentRoute": "FunctionalDocumentRoute",
        "span.core.model.functional_pyramid.FunctionalPyramidBootstrap": "FunctionalPyramidBootstrap",
        "span.core.model.functional_pyramid.FunctionalPyramidCandidate": "FunctionalPyramidCandidate",
        "span.core.model.functional_pyramid.FunctionalPyramidCandidateSelector": "FunctionalPyramidCandidateSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidDeclaration": "FunctionalPyramidDeclaration",
        "span.core.model.functional_pyramid.FunctionalPyramidDirectorySelector": "FunctionalPyramidDirectorySelector",
        "span.core.model.functional_pyramid.FunctionalPyramidPath": "FunctionalPyramidPath",
        "span.core.model.functional_pyramid.FunctionalPyramidCoverageView": "FunctionalPyramidCoverageView",
        "span.core.model.functional_pyramid.FunctionalPyramidPlacementView": "FunctionalPyramidPlacementView",
        "span.core.model.functional_pyramid.FunctionalPyramidPublicFinding": "FunctionalPyramidPublicFinding",
        "span.core.model.functional_pyramid.FunctionalPyramidValidationFinding": "FunctionalPyramidValidationFinding",
        "span.core.model.functional_pyramid.FunctionalPyramidId": "FunctionalPyramidId",
        "span.core.model.functional_pyramid.FunctionalPyramidMemberIntent": "FunctionalPyramidMemberIntent",
        "span.core.model.functional_pyramid.FunctionalPyramidMemberView": "FunctionalPyramidMemberView",
        "span.core.model.functional_pyramid.FunctionalPyramidParticipation": "FunctionalPyramidParticipation",
        "span.core.model.functional_pyramid.FunctionalPyramidParticipationEffect": "FunctionalPyramidParticipationEffect",
        "span.core.model.functional_pyramid.FunctionalPyramidReceiptSelector": "FunctionalPyramidReceiptSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidSelector": "FunctionalPyramidSelector",
        "span.core.model.functional_pyramid.FunctionalPyramidStatus": "FunctionalPyramidStatus",
        "span.core.model.functional_pyramid.FunctionalPyramidUnavailable": "FunctionalPyramidUnavailable",
        "span.core.model.functional_pyramid.FunctionalPyramidVersion": "FunctionalPyramidVersion",
        "span.core.model.functional_pyramid.FunctionalPyramidView": "FunctionalPyramidView",
        "span.core.model.functional_pyramid.FunctionalRouteIdentity": "FunctionalRouteIdentity",
        "span.core.model.functional_pyramid.FunctionalRouteProvenance": "FunctionalRouteProvenance",
        "span.core.model.functional_pyramid.FunctionalRouteSupport": "FunctionalRouteSupport",
        "span.core.model.functional_pyramid.RetrievedFunctionalPyramidReceipt": "RetrievedFunctionalPyramidReceipt",
        "span.core.model.support.AuthoritySupportDependency": "AuthoritySupportDependency",
        "span.core.model.support.ConclusionQualification": "ConclusionQualification",
        "span.core.model.support.ConclusionSupport": "ConclusionSupport",
        "span.core.model.support.DependencyFinding": "DependencyFinding",
        "span.core.model.support.DiscoverySupport": "DiscoverySupport",
        "span.core.model.support.ObservationQualification": "ObservationQualification",
        "span.core.model.support.ObservationSupport": "ObservationSupport",
        "span.core.model.support.PremiseSupport": "PremiseSupport",
        "span.core.model.support.SourceSupport": "SourceSupport",
        "span.core.model.support.SourceSupportBasis": "SourceSupportBasis",
        "span.core.model.support.DiscoverySupportBasis": "DiscoverySupportBasis",
        "span.core.model.support.AuthoritySupportBasis": "AuthoritySupportBasis",
        "span.core.model.support.PremiseSupportBasis": "PremiseSupportBasis",
        "span.core.model.support.GovernanceSupportBasis": "GovernanceSupportBasis",
        "span.core.model.support.UnavailableSupportBasis": "UnavailableSupportBasis",
        "span.core.model.support.SupportFinding": "SupportFinding",
        "span.core.model.support.SupportEvaluation": "SupportEvaluation",
        "span.core.model.support.SupportQualification": "SupportQualification",
        "span.core.model.support.SupportUnavailable": "SupportUnavailable",
        "span.core.model.support.UnderstandingQualification": "UnderstandingQualification",
        "span.core.model.support.UnderstandingSupport": "UnderstandingSupport",
        "span.core.model.support.VerificationQualification": "VerificationQualification",
        "span.core.model.support.VerificationSupport": "VerificationSupport",
        "span.core.model.surfaces.PendingConclusionRef": "PendingConclusionRef",
        "span.core.model.surfaces.StaleConclusionRef": "StaleConclusionRef",
        "span.core.model.surfaces.AcceptedDependencyEffect": "AcceptedDependencyEffect",
        "span.core.model.surfaces.AcceptedDependencyEffects": "AcceptedDependencyEffects",
        "span.core.model.surfaces.AcceptedSurfaceEffect": "AcceptedSurfaceEffect",
        "span.core.model.surfaces.Surface": "Surface",
        "span.core.model.surfaces.SurfaceBoundary": "SurfaceBoundary",
        "span.core.model.surfaces.SurfaceKey": "SurfaceKey",
        "span.core.model.surfaces.SurfaceReference": "SurfaceReference",
        "span.core.model.surfaces.SurfaceStatus": "SurfaceStatus",
        "span.core.model.surfaces.SurfaceStatusSubject": "SurfaceStatusSubject",
        "span.core.model.surfaces.QuestionStatusSubject": "QuestionStatusSubject",
        "span.core.model.surfaces.UnderstandingStatusSubject": "UnderstandingStatusSubject",
        "span.core.model.surfaces.SurfaceStatusSummary": "SurfaceStatusSummary",
        "span.core.model.surfaces.SurfaceStatusUnavailable": "SurfaceStatusUnavailable",
        "span.core.model.understanding.Challenge": "Challenge",
        "span.core.model.understanding.ChallengeFacts": "ChallengeFacts",
        "span.core.model.understanding.ChallengeView": "ChallengeView",
        "span.core.model.understanding.ChallengeResolutionFacts": "ChallengeResolutionFacts",
        "span.core.model.understanding.ChallengeResolutionView": "ChallengeResolutionView",
        "span.core.model.understanding.ChallengeDispositionDecision": "ChallengeDispositionDecision",
        "span.core.model.understanding.AcceptedResolvedChallengeDisposition": "AcceptedResolvedChallengeDisposition",
        "span.core.model.understanding.AcceptedUnresolvedChallengeDisposition": "AcceptedUnresolvedChallengeDisposition",
        "span.core.model.understanding.ChallengeResolution": "ChallengeResolution",
        "span.core.model.understanding.ConclusionRevision": "ConclusionRevision",
        "span.core.model.understanding.AcceptedRevisionEffect": "AcceptedRevisionEffect",
        "span.core.model.understanding.AcceptedUnderstandingEffect": "AcceptedUnderstandingEffect",
        "span.core.model.understanding.AcceptedChallengeOpeningEffect": "AcceptedChallengeOpeningEffect",
        "span.core.model.understanding.AcceptedChallengeDispositionRef": "AcceptedChallengeDispositionRef",
        "span.core.model.understanding.CurationDisposition": "CurationDisposition",
        "span.core.model.understanding.CurrentUnderstandingSelector": "CurrentUnderstandingSelector",
        "span.core.model.understanding.PendingCuration": "PendingCuration",
        "span.core.model.understanding.PendingCurationItem": "PendingCurationItem",
        "span.core.model.understanding.PendingCurationSelector": "PendingCurationSelector",
        "span.core.model.understanding.ReassessRequest": "ReassessRequest",
        "span.core.model.understanding.ReceiptRetrievalSelector": "ReceiptRetrievalSelector",
        "span.core.model.understanding.RecordedQuestionGap": "RecordedQuestionGap",
        "span.core.model.understanding.RecordedQuestionSelector": "RecordedQuestionSelector",
        "span.core.model.understanding.ResolvedChallengeRecord": "ResolvedChallengeRecord",
        "span.core.model.understanding.RetrievedReceipt": "RetrievedReceipt",
        "span.core.model.understanding.AcceptedVerificationReceipt": "AcceptedVerificationReceipt",
        "span.core.model.understanding.AcceptedUnderstandingReceipt": "AcceptedUnderstandingReceipt",
        "span.core.model.understanding.AcceptedChallengeReceipt": "AcceptedChallengeReceipt",
        "span.core.model.primitives.HistoricalAcceptanceDetailUnavailable": "HistoricalAcceptanceDetailUnavailable",
        "span.core.model.primitives.UnderstandingVersionRef": "UnderstandingVersionRef",
        "span.core.model.understanding.RetrievedUnderstanding": "RetrievedUnderstanding",
        "span.core.model.understanding.AuditConclusion": "AuditConclusion",
        "span.core.model.understanding.SupportedAuditContent": "SupportedAuditContent",
        "span.core.model.understanding.WithdrawnAuditContent": "WithdrawnAuditContent",
        "span.core.model.understanding.SupportedConclusion": "SupportedConclusion",
        "span.core.model.understanding.Understanding": "Understanding",
        "span.core.model.understanding.UnderstandingSnapshotSelector": "UnderstandingSnapshotSelector",
        "span.core.model.understanding.UnderstandingVersion": "UnderstandingVersion",
        "span.core.model.understanding.UnresolvedChallengeRecord": "UnresolvedChallengeRecord",
        "span.core.model.understanding.WithdrawnConclusion": "WithdrawnConclusion",
        "span.core.model.verification.ProposedVerificationRun": "ProposedVerificationRun",
        "span.core.model.verification.VerificationRun": "VerificationRun",
        "span.core.model.verification.VerificationRunFacts": "VerificationRunFacts",
        "span.core.model.verification.VerificationScope": "VerificationScope",
        "span.core.schema.record_wire.AddConclusionWire": "AddConclusion",
        "span.core.schema.record_wire.AdmittedDiscoverySupportWire": "AdmittedDiscoverySupport",
        "span.core.schema.record_wire.AdmittedSourceSupportWire": "AdmittedSourceSupport",
        "span.core.schema.record_wire.AuthoritySupportWire": "AuthoritySupport",
        "span.core.schema.record_wire.ConclusionRefWire": "ConclusionRef",
        "span.core.schema.record_wire.ConfirmConclusionWire": "ConfirmConclusion",
        "span.core.schema.record_wire.CorrectConclusionWire": "CorrectConclusion",
        "span.core.schema.record_wire.CurateConclusionWire": "CurateConclusion",
        "span.core.schema.record_wire.DiscoveryBoundarySupportWire": "DiscoveryBoundarySupport",
        "span.core.schema.record_wire.DiscoveryScopeWire": "DiscoveryScope",
        "span.core.schema.record_wire.GapWire": "GapInput",
        "span.core.schema.record_wire.IdentityWire": "IdentityInput",
        "span.core.schema.record_wire.PremiseSupportWire": "PremiseSupport",
        "span.core.schema.record_wire.RangeWire": "Range",
        "span.core.schema.record_wire.RecordActionsWire": "RecordActions",
        "span.core.schema.record_wire.RecordRequestWire": "RecordRequest",
        "span.core.schema.record_wire.RecordWireResolver": "RecordWireResolver",
        "span.core.schema.record_wire.ReplaceActionWire": "ReplaceConclusion",
        "span.core.schema.record_wire.ResolvedDispositionWire": "ResolvedDisposition",
        "span.core.schema.record_wire.SourceSupportWire": "SourceSupport",
        "span.core.schema.record_wire.SurfaceBoundaryWire": "SurfaceBoundaryInput",
        "span.core.schema.record_wire.SurfaceKeyWire": "SurfaceKeyInput",
        "span.core.schema.record_wire.SurfaceWire": "SurfaceInput",
        "span.core.schema.record_wire.UnresolvedDispositionWire": "UnresolvedDisposition",
        "span.core.schema.record_wire.VerificationRunWire": "VerificationRunInput",
        "span.core.schema.record_wire.WithdrawActionWire": "WithdrawConclusion",
        "span.shell.mcp.models.ServiceContext": "ServiceContext",
        "span.shell.mcp.models.ToolError": "ToolError",
        "span.shell.mcp.models.ToolResult": "ToolResult",
    }
)


def _type_key(cls: type) -> str:
    return f"{cls.__module__}.{cls.__qualname__}"


def public_type_tag(cls: type) -> str:
    key = _type_key(cls)
    try:
        return _PUBLIC_TYPE_TAGS[key]
    except KeyError:
        raise TypeError(
            "public union member has no declared protocol discriminator"
        ) from None


def reusable_selector(cls: type) -> bool:
    """An ask selector retains its protocol identity at every use site."""
    from span.core.model.commands import AskSelector

    return cls in _typing.get_args(AskSelector)


def public_schema_name(cls: type) -> str:
    key = _type_key(cls)
    try:
        return _PUBLIC_SCHEMA_NAMES[key]
    except KeyError:
        raise TypeError("schema carrier has no declared public protocol name") from None


def from_wire(root: object, payload: dict) -> object:
    """Strict ingress for the compact agent-facing grammar (J-8/S6.2)."""
    from span.core import model as _m

    if not isinstance(payload, dict):
        raise StructuralValidationError(
            (StructuralFault("root", "shape", "request payload must be an object"),)
        )
    if "$type" in payload:
        raise StructuralValidationError(
            (
                StructuralFault(
                    "$type",
                    "root discriminator",
                    "top-level $type is never supplied on the wire",
                ),
            )
        )
    tagged = _inject(root, payload, "")
    return _m.from_canonical(_typing.cast(type, root), tagged)


def _inject(hint: object, value: object, path: str) -> object:
    if value is None:
        return None
    origin = _typing.get_origin(hint)
    args = _typing.get_args(hint)
    if origin is _typing.Union or origin is _types.UnionType:
        dms = [a for a in args if isinstance(a, type) and _dataclasses.is_dataclass(a)]
        non_none = [a for a in args if a is not type(None)]
        if len(dms) >= 2:
            if not isinstance(value, dict) or not isinstance(value.get("$type"), str):
                accepted = ", ".join(public_type_tag(member) for member in dms)
                raise StructuralValidationError(
                    (
                        StructuralFault(
                            f"{path + '.' if path else ''}$type",
                            "discriminator",
                            f"missing $type discriminator (accepted: {accepted})",
                        ),
                    )
                )
            tag = value["$type"]
            member = next((mm for mm in dms if public_type_tag(mm) == tag), None)
            if member is None:
                raise StructuralValidationError(
                    (
                        StructuralFault(
                            f"{path + '.' if path else ''}$type",
                            "discriminator",
                            f"unknown $type {tag!r}",
                        ),
                    )
                )
            return _inject_dataclass(member, value, path, keep_tag=True)
        if len(dms) == 1 and len(non_none) == 1:
            return _inject_dataclass(dms[0], value, path, keep_tag=False)
        if len(non_none) == 1:
            return _inject(non_none[0], value, path)
        return value
    if isinstance(hint, type) and _dataclasses.is_dataclass(hint):
        return _inject_dataclass(hint, value, path, keep_tag=False)
    if origin in (tuple, list):
        if not isinstance(value, list):
            raise StructuralValidationError(
                (
                    StructuralFault(
                        path or "root",
                        "shape",
                        "expected a list",
                    ),
                )
            )
        item = args[0] if args else None
        # Aggregate sibling faults so one call reports every bad member
        # instead of the caller discovering them one round trip at a
        # time; a single fault keeps its exact previous text.
        injected: list[object] = []
        faults: list[StructuralFault] = []
        for i, v in enumerate(value):
            try:
                injected.append(_inject(item, v, f"{path}[{i}]"))
            except StructuralValidationError as exc:
                faults.extend(exc.faults)
                injected.append(v)
        if faults:
            raise StructuralValidationError(tuple(faults))
        return injected
    return value


def _inject_dataclass(cls: type, value: object, path: str, *, keep_tag: bool) -> dict:
    from span.core.model.canonical import field_hints

    if not isinstance(value, dict):
        raise StructuralValidationError(
            (StructuralFault(path or "root", "shape", "expected an object"),)
        )
    hints = field_hints(cls)
    fields = {field.name: field for field in _dataclasses.fields(cls)}
    faults: list[StructuralFault] = []
    if "$type" in value and not keep_tag and value["$type"] != public_type_tag(cls):
        # A redundant tag that names the only candidate carrier is accepted:
        # it carries no ambiguity. A tag naming anything else is a mistake.
        faults.append(
            StructuralFault(
                f"{path + '.' if path else ''}$type",
                "discriminator",
                (
                    "unexpected $type at unambiguous position; this position "
                    f"accepts {public_schema_name(cls)} without a $type"
                ),
            )
        )
    # The tagging pass is the first ingress pass, so it also reports the
    # field-shape faults the strict decoder would raise later; otherwise
    # a tag fault and an unknown/missing field cost two round trips.
    # Texts match the decoder's for the single-fault case.
    unknown = sorted(key for key in value if key != "$type" and key not in fields)
    for key in unknown:
        coordinate = f"{path}.{key}" if path else key
        faults.append(
            StructuralFault(
                coordinate,
                "unknown field",
                f"unknown field {coordinate!r}",
            )
        )
    for field in fields.values():
        if field.name in value:
            continue
        if (
            field.default is _dataclasses.MISSING
            and field.default_factory is _dataclasses.MISSING  # type: ignore[misc]
        ):
            coordinate = f"{path}.{field.name}" if path else field.name
            faults.append(
                StructuralFault(
                    coordinate,
                    "required field",
                    f"missing required field {coordinate!r}",
                )
            )
    out: dict = {"$type": cls.__name__}
    for key, v in value.items():
        if key == "$type" or key not in fields:
            continue
        child_path = f"{path}.{key}" if path else key
        try:
            out[key] = _inject(hints.get(key), v, child_path)
        except StructuralValidationError as exc:
            faults.extend(exc.faults)
            out[key] = v
    if faults:
        raise StructuralValidationError(tuple(faults))
    return out


def _union_wire(value: object, args: tuple[object, ...], *, strict: bool) -> object:
    members = [
        arg for arg in args if isinstance(arg, type) and _dataclasses.is_dataclass(arg)
    ]
    if isinstance(value, dict):
        tag = value.get("$type")
        member = next((item for item in members if item.__name__ == tag), None)
        if member is not None:
            return _compact_dataclass(
                member, value, keep_tag=len(members) >= 2, strict=strict
            )
        if not strict and len(members) == 1:
            return _compact_dataclass(members[0], value, keep_tag=False, strict=False)
        if strict:
            raise TypeError("canonical value is not a declared union member")
        return value
    for arg in args:
        if arg in members:
            continue
        try:
            return to_wire(value, arg, strict=strict)
        except TypeError:
            continue
    if strict:
        raise TypeError("canonical value is not a declared union member")
    return value


def to_wire(value: object, hint: object, *, strict: bool = True) -> object:
    """Project only values admitted by the declared compact grammar (S6.4)."""
    origin = _typing.get_origin(hint)
    args = _typing.get_args(hint)
    if origin in (_typing.Union, _types.UnionType):
        return _union_wire(value, args, strict=strict)
    if value is None and not strict:
        return None
    if isinstance(hint, type) and _dataclasses.is_dataclass(hint):
        return _compact_dataclass(hint, value, keep_tag=False, strict=strict)
    if origin in (tuple, list):
        if not isinstance(value, list):
            raise TypeError("expected canonical list")
        item = args[0] if args else None
        return [to_wire(v, item, strict=strict) for v in value]
    if strict:
        from span.core.model.canonical import from_canonical
        from span.core.model.primitives import CanonicalDecodeError

        try:
            from_canonical(_typing.cast(type, hint), value)
        except (CanonicalDecodeError, ValueError, TypeError) as exc:
            raise TypeError("canonical value does not match its declared type") from exc
    return value


def result_member(result: object, grammar: object) -> type:
    """Require the exact root carrier in the operation's declared result grammar."""
    members = (
        _typing.get_args(grammar)
        if _typing.get_origin(grammar) in (_typing.Union, _types.UnionType)
        else (grammar,)
    )
    cls = type(result)
    if cls not in members or not _dataclasses.is_dataclass(cls):
        raise TypeError("result is not a declared operation result member")
    return cls


def canonical_result_payload(
    result: object, grammar: object | None = None
) -> dict[str, object]:
    """The single result projection shared by fitting and MCP delivery."""
    from span.core.model.canonical import to_canonical

    cls = result_member(result, type(result) if grammar is None else grammar)
    payload = to_wire_root(cls, to_canonical(result))
    if not isinstance(payload, dict):
        raise TypeError("a canonical result must be an object")
    return payload


def encode_result_payload(payload: dict[str, object]) -> str:
    """Exact JSON text for the structured and textual delivery channels."""
    return _json.dumps(payload, sort_keys=True)


def to_wire_root(cls: type, canonical: object) -> object:
    """Egress root: retain the root result ``$type`` (S6.4)."""
    return _compact_dataclass(cls, canonical, keep_tag=True)


def _compact_dataclass(
    cls: type, value: object, *, keep_tag: bool, strict: bool = True
) -> object:
    from span.core.model.canonical import field_hints

    if not isinstance(value, dict):
        if strict:
            raise TypeError("expected a canonical object")
        return value
    hints = field_hints(cls)
    if strict:
        fields = {field.name: field for field in _dataclasses.fields(cls)}
        if value.get("$type") != cls.__name__ or value.keys() - {"$type", *fields}:
            raise TypeError("canonical object does not match its declared carrier")
        if any(
            field.name not in value
            and field.default is _dataclasses.MISSING
            and field.default_factory is _dataclasses.MISSING
            for field in fields.values()
        ):
            raise TypeError("canonical object is missing a required field")
    out: dict = {}
    for key, v in value.items():
        if key == "$type":
            if keep_tag or reusable_selector(cls):
                out[key] = public_type_tag(cls)
            continue
        out[key] = to_wire(v, hints.get(key), strict=strict)
    return out


def compact_payload(root: type, payload: dict) -> dict:
    """Compact a fully-tagged transport payload to the agent-facing grammar.

    Wire projection mirroring ``from_wire``: a single-dataclass
    field drops ``$type`` except for reusable ask selectors; a genuine
    dataclass union keeps it. Unknown
    transport-only keys pass through unchanged.
    """
    compacted = _compact_dataclass(root, payload, keep_tag=False, strict=False)
    return compacted if isinstance(compacted, dict) else payload
