#include "JourneyAvatar.h"

#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"

AJourneyAvatar::AJourneyAvatar()
{
	PrimaryActorTick.bCanEverTick = false;
	Mesh = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetBoundsScale(2.f);
	for (int32& B : BoneOf)
	{
		B = INDEX_NONE;
	}
}

void AJourneyAvatar::Setup(USkeletalMesh* InMesh, UAnimSequence* InIdle, UAnimSequence* InWalk, UAnimSequence* InWave, const TArray<TObjectPtr<UMaterialInterface>>& Materials,
	UStaticMesh* SparkMesh, const TArray<TObjectPtr<UMaterialInterface>>& SparkMaterials)
{
	Idle = InIdle;
	Walk = InWalk;
	WaveClip = InWave;
	if (InMesh)
	{
		const FBoxSphereBounds Bounds = InMesh->GetBounds();
		SoleDepth = FMath::Max(0.f, float(Bounds.BoxExtent.Z - Bounds.Origin.Z));
		MeshHeight = FMath::Max(50.f, float(Bounds.BoxExtent.Z * 2.0));
	}
	Mesh->SetSkinnedAssetAndUpdate(InMesh);
	for (int32 I = 0; I < Materials.Num(); ++I)
	{
		if (Materials[I])
		{
			Mesh->SetMaterial(I, Materials[I]);
		}
	}
	if (!InMesh)
	{
		return;
	}
	static const TCHAR* Names[BoneCount] = {
		TEXT("Hips"), TEXT("Spine"), TEXT("Spine1"), TEXT("Spine2"), TEXT("Neck"), TEXT("Head"),
		TEXT("LeftUpLeg"), TEXT("LeftLeg"), TEXT("LeftFoot"), TEXT("RightUpLeg"), TEXT("RightLeg"), TEXT("RightFoot"),
		TEXT("LeftArm"), TEXT("LeftForeArm"), TEXT("RightArm"), TEXT("RightForeArm") };
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	const int32 Num = Ref.GetNum();
	SkeletonIndex.Init(INDEX_NONE, Num);
	Role.Init(INDEX_NONE, Num);
	Local.SetNum(Num);
	Space.SetNum(Num);
	const USkeleton* Skeleton = Idle ? Idle->GetSkeleton() : nullptr;
	for (int32 B = 0; B < Num; ++B)
	{
		const FName Name = Ref.GetBoneName(B);
		if (Skeleton)
		{
			SkeletonIndex[B] = Skeleton->GetReferenceSkeleton().FindBoneIndex(Name);
		}
		for (int32 R = 0; R < BoneCount; ++R)
		{
			if (Name == FName(Names[R]))
			{
				Role[B] = R;
				BoneOf[R] = B;
			}
		}
	}
	bChest.Init(false, Num);
	for (int32 B = 0; B < Num; ++B)                      // parents come before their children
	{
		const int32 Parent = Ref.GetParentIndex(B);
		bChest[B] = Role[B] == Spine || (Parent >= 0 && bChest[Parent]);
	}
	for (int32 B = 0; B < Num; ++B)
	{
		if (BoneOf[RForeArm] != INDEX_NONE && Ref.GetParentIndex(B) == BoneOf[RForeArm] && Hand == INDEX_NONE)
		{
			Hand = B;
		}
	}

	// His materials, so the gathering can be drawn in them.
	Skins.Reset();
	for (int32 I = 0; I < Mesh->GetNumMaterials(); ++I)
	{
		Skins.Add(Mesh->CreateDynamicMaterialInstance(I));
	}

	// The sparks: each has a place on him where it settles and a place around him where it starts.
	Sparks.Reset();
	SparkSets.Reset();
	TArray<int32> Limbs;
	for (int32 R = 0; R < BoneCount; ++R)
	{
		if (BoneOf[R] != INDEX_NONE && Ref.GetParentIndex(BoneOf[R]) >= 0)
		{
			Limbs.Add(BoneOf[R]);
		}
	}
	if (SparkMesh && Limbs.Num() > 0)
	{
		const int32 Count = 360;
		const int32 Sets = FMath::Max(1, SparkMaterials.Num());
		FRandomStream R(71);
		for (int32 S = 0; S < Sets; ++S)
		{
			UInstancedStaticMeshComponent* Set = NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
			Set->SetStaticMesh(SparkMesh);
			if (SparkMaterials.IsValidIndex(S) && SparkMaterials[S])
			{
				Set->SetMaterial(0, SparkMaterials[S]);
			}
			Set->SetMobility(EComponentMobility::Movable);
			Set->SetCastShadow(false);
			Set->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Set->SetCanEverAffectNavigation(false);
			Set->SetBoundsScale(40.f);
			Set->bNeverDistanceCull = true;
			Set->SetupAttachment(RootComponent);
			Set->RegisterComponent();
			Set->SetVisibility(false);
			TArray<FTransform> Start;
			Start.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector(0.001)), (Count + Sets - 1 - S) / Sets);
			Set->AddInstances(Start, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ false);
			SparkSets.Add(Set);
		}
		for (int32 I = 0; I < Count; ++I)
		{
			FSpark P;
			P.Bone = Limbs[R.RandRange(0, Limbs.Num() - 1)];
			P.Along = R.FRand();
			P.Jitter = R.VRand() * R.FRandRange(2.f, 13.f);
			const float Angle = R.FRandRange(0.f, UE_TWO_PI);
			const float Out = R.FRandRange(70.f, 230.f);
			P.From = FVector(FMath::Cos(Angle) * Out, FMath::Sin(Angle) * Out, R.FRandRange(-30.f, 150.f));
			P.Wait = R.FRand();
			P.Size = R.FRandRange(0.16f, 0.52f) * (R.FRand() < 0.12f ? 1.8f : 1.f);
			P.Spin = R.FRandRange(1.4f, 3.4f) * (R.FRand() < 0.5f ? -1.f : 1.f);
			Sparks.Add(P);
		}
	}

	bAxes = false;
	Pose(0.f, 0.f, 0.f, 0.f);
	SetAppear(1000.f);
}

void AJourneyAvatar::SetAppear(float Seconds)
{
	const float Whole = AppearSeconds + GlowSeconds;
	if ((Seconds >= Whole && Shown >= Whole) || (Seconds < 0.f && Shown < 0.f && Shown > -50.f))
	{
		return;                                   // nothing changes while he is simply there, or not there at all
	}
	Shown = Seconds;
	const float Scale = float(GetActorScale3D().Z);
	const float Height = MeshHeight * Scale;
	const float Feet = float(GetActorLocation().Z) - SoleDepth * Scale;

	// He is drawn in from the ground up: the materials cut everything above the edge, which glows; once he is whole
	// the glow passes over all of him and dies away.
	auto Smooth = [](float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); };
	const float Reveal = Seconds < 0.f ? 0.f : Seconds >= AppearSeconds ? 1.f : FMath::Clamp((Seconds - 0.5f) / 1.25f, 0.f, 0.995f);
	const float Flash = Seconds < 0.f || Seconds >= Whole ? 0.f : Smooth((Seconds - (AppearSeconds - 0.45f)) / 0.4f) * (1.f - Smooth((Seconds - AppearSeconds) / GlowSeconds));
	for (UMaterialInstanceDynamic* Skin : Skins)
	{
		if (Skin)
		{
			Skin->SetScalarParameterValue(TEXT("Reveal"), Reveal);
			Skin->SetScalarParameterValue(TEXT("Flash"), Flash);
			Skin->SetScalarParameterValue(TEXT("FeetZ"), Feet);
			Skin->SetScalarParameterValue(TEXT("Height"), Height);
		}
	}

	// The sparks. One that settles higher up sets out later, so they arrive just ahead of the edge.
	const bool bSparks = Seconds >= 0.f && Seconds < AppearSeconds + 0.1f && SparkSets.Num() > 0 && Space.Num() > 0;
	for (UInstancedStaticMeshComponent* Set : SparkSets)
	{
		Set->SetVisibility(bSparks);
	}
	if (!bSparks)
	{
		return;
	}
	const USkinnedAsset* Asset = Mesh->GetSkinnedAsset();
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	const FTransform& ToWorld = Mesh->GetComponentTransform();
	const float Flight = 0.8f;
	for (int32 I = 0; I < Sparks.Num(); ++I)
	{
		const FSpark& P = Sparks[I];
		const int32 Parent = Ref.GetParentIndex(P.Bone);
		const FVector OnHim = FMath::Lerp(Space[P.Bone].GetLocation(), Space[Parent].GetLocation(), P.Along) + P.Jitter;
		const FVector Target = ToWorld.TransformPosition(OnHim);
		const float H = FMath::Clamp((float(Target.Z) - Feet) / FMath::Max(Height, 1.f), 0.f, 1.f);
		const float U = (Seconds - (0.78f * H + 0.2f * P.Wait)) / Flight;
		FTransform T(FQuat::Identity, Target, FVector(0.001));
		if (U > 0.f && U < 1.f)
		{
			const float E = 1.f - FMath::Pow(1.f - U, 3.f);                  // quick at first, settling at the end
			const FVector Off = FQuat(FVector::UpVector, P.Spin * (1.f - E)).RotateVector(P.From) * (1.f - E);
			const float Size = P.Size * FMath::Min(U / 0.15f, 1.f) * (1.f - 0.8f * Smooth((U - 0.7f) / 0.3f));
			T = FTransform(FQuat::Identity, Target + Off, FVector(FMath::Max(Size, 0.001f)));
		}
		const int32 Set = I % SparkSets.Num();
		const int32 Index = I / SparkSets.Num();
		const bool bLast = I + SparkSets.Num() >= Sparks.Num();
		SparkSets[Set]->UpdateInstanceTransform(Index, T, /*bWorldSpace*/ true, /*bMarkRenderStateDirty*/ bLast, /*bTeleport*/ true);
	}
}

void AJourneyAvatar::Pose(float DeltaSeconds, float WalkWeight, float Phase, float LookYaw, float Wave, float WaveTime)
{
	const USkinnedAsset* Asset = Mesh->GetSkinnedAsset();
	if (!Asset || Local.Num() == 0)
	{
		return;
	}
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	const int32 Num = FMath::Min(Ref.GetNum(), Local.Num());
	const TArray<FTransform>& RefPose = Ref.GetRefBonePose();

	// The idle clip and the walk, bone by bone, blended by how much he is walking (bones a clip has no track for
	// keep the reference pose).
	if (Idle && Idle->GetPlayLength() > 0.f)
	{
		IdleTime = FMath::Fmod(IdleTime + DeltaSeconds, Idle->GetPlayLength());
	}
	const float W = FMath::Clamp(WalkWeight, 0.f, 1.f);
	const FAnimExtractContext Context(static_cast<double>(IdleTime));
	float WalkTime = 0.f;
	if (Walk && Walk->GetPlayLength() > 0.f)
	{
		WalkTime = FMath::Fmod(Phase / UE_TWO_PI, 1.f);
		WalkTime = (WalkTime < 0.f ? WalkTime + 1.f : WalkTime) * Walk->GetPlayLength();
	}
	const FAnimExtractContext WalkContext(static_cast<double>(WalkTime));
	// The wave clip plays once, easing in over the idle and out again before its end.
	float Waving = 0.f;
	float WaveAt = 0.f;
	if (WaveClip && WaveClip->GetPlayLength() > 0.2f && WaveTime >= 0.f)
	{
		const float Length = WaveClip->GetPlayLength() / WaveRate;
		auto Ease = [](float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); };
		Waving = Ease(WaveTime / 0.3f) * (1.f - Ease((WaveTime - (Length - 0.45f)) / 0.45f));
		WaveAt = FMath::Clamp(WaveTime * WaveRate, 0.f, WaveClip->GetPlayLength());
		Wave = 0.f;                                   // the clip does it; nothing is posed in code
	}
	const FAnimExtractContext WaveContext(static_cast<double>(WaveAt));
	for (int32 B = 0; B < Num; ++B)
	{
		Local[B] = RefPose[B];
		if (SkeletonIndex[B] == INDEX_NONE)
		{
			continue;
		}
		if (Idle)
		{
			Idle->GetBoneTransform(Local[B], FSkeletonPoseBoneIndex(SkeletonIndex[B]), Context, false);
		}
		if (Walk && W > 0.001f)
		{
			FTransform Step = RefPose[B];
			Walk->GetBoneTransform(Step, FSkeletonPoseBoneIndex(SkeletonIndex[B]), WalkContext, false);
			Local[B].Blend(Local[B], Step, W);
		}
		if (Waving > 0.001f && bChest[B])
		{
			FTransform Greeting = RefPose[B];
			WaveClip->GetBoneTransform(Greeting, FSkeletonPoseBoneIndex(SkeletonIndex[B]), WaveContext, false);
			Local[B].Blend(Local[B], Greeting, Waving);
		}
	}

	auto Compose = [&](int32 B)
	{
		const int32 Parent = Ref.GetParentIndex(B);
		Space[B] = Parent >= 0 ? Local[B] * Space[Parent] : Local[B];
	};

	// The figure's own axes, measured once from its T-pose: up the spine, across the hips, forward along the feet.
	// The idle clip stands turned a little to one side of that; how far is measured too, so it can be taken out.
	if (!bAxes)
	{
		const bool bHave = BoneOf[Hips] != INDEX_NONE && BoneOf[Head] != INDEX_NONE && BoneOf[LUpLeg] != INDEX_NONE && BoneOf[RUpLeg] != INDEX_NONE;
		if (bHave)
		{
			TArray<FTransform> Rest;
			Rest.SetNum(Num);
			for (int32 B = 0; B < Num; ++B)
			{
				const int32 Parent = Ref.GetParentIndex(B);
				Rest[B] = Parent >= 0 ? RefPose[B] * Rest[Parent] : RefPose[B];
				Compose(B);                                              // and the idle pose, in Space
			}
			auto Across = [&](const TArray<FTransform>& Pose)
			{
				const FVector V = Pose[BoneOf[RUpLeg]].GetLocation() - Pose[BoneOf[LUpLeg]].GetLocation();
				return (V - Up * FVector::DotProduct(V, Up)).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
			};
			Up = (Rest[BoneOf[Head]].GetLocation() - Rest[BoneOf[Hips]].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			Right = Across(Rest);
			Forward = FVector::CrossProduct(Right, Up).GetSafeNormal();
			if (BoneOf[LFoot] != INDEX_NONE && BoneOf[LLeg] != INDEX_NONE)
			{
				// The foot points forward: its end is in front of the ankle. Without toes to go by, the knee's side.
				int32 Toe = INDEX_NONE;
				for (int32 B = 0; B < Num; ++B)
				{
					if (Ref.GetParentIndex(B) == BoneOf[LFoot])
					{
						Toe = B;
					}
				}
				if (Toe != INDEX_NONE && FVector::DotProduct(Rest[Toe].GetLocation() - Rest[BoneOf[LFoot]].GetLocation(), Forward) < 0.0)
				{
					Forward = -Forward;
				}
			}
			YawSign = FVector::DotProduct(FQuat(Up, 0.2f).RotateVector(Forward), Right) > 0.f ? 1.f : -1.f;
			const FVector IdleRight = Across(Space);
			IdleYaw = FMath::Atan2(FVector::DotProduct(FVector::CrossProduct(Right, IdleRight), Up), FVector::DotProduct(Right, IdleRight));
		}
		bAxes = true;
	}

	const float Look = FMath::DegreesToRadians(LookYaw);
	for (int32 B = 0; B < Num; ++B)
	{
		Compose(B);
		if (Role[B] == Hips && IdleYaw != 0.f && W < 1.f)
		{
			// Standing, he is turned back to face squarely forward (the idle clip stands at an angle); walking, the
			// walk clip already does.
			const FQuat Square(Up, -IdleYaw * (1.f - W));
			Space[B].SetRotation((Square * Space[B].GetRotation()).GetNormalized());
			Space[B].SetLocation(Square.RotateVector(Space[B].GetLocation()));
		}
		// The head turns to the camera: a share of the turn in the chest, the neck and the head.
		const float Share = Role[B] == Spine2 ? 0.22f : Role[B] == Neck ? 0.33f : Role[B] == Head ? 0.45f : 0.f;
		if (Share > 0.f && Look != 0.f)
		{
			Space[B].SetRotation((FQuat(Up, YawSign * Look * Share) * Space[B].GetRotation()).GetNormalized());
		}
		// The wave: the right upper arm out and up, the forearm upright and swinging from side to side.
		const bool bUpper = Role[B] == RArm && BoneOf[RForeArm] != INDEX_NONE;
		const bool bFore = Role[B] == RForeArm && Hand != INDEX_NONE;
		if (Wave > 0.001f && (bUpper || bFore))
		{
			const int32 Child = bUpper ? BoneOf[RForeArm] : Hand;
			const FVector Now = Space[B].GetRotation().RotateVector(Local[Child].GetLocation()).GetSafeNormal();
			const float Swing = 0.12f + 0.42f * FMath::Sin(WaveTime * UE_TWO_PI * 1.7f);
			const FVector Want = bUpper ? (Right * 0.86f + Up * 0.38f + Forward * 0.22f).GetSafeNormal()
				: (Up * FMath::Cos(Swing) + Right * FMath::Sin(Swing) + Forward * 0.2f).GetSafeNormal();
			const FQuat Turn = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Now, Want), FMath::Clamp(Wave, 0.f, 1.f));
			Space[B].SetRotation((Turn * Space[B].GetRotation()).GetNormalized());
		}
	}

	TArray<FTransform>& Out = Mesh->BoneSpaceTransforms;
	if (Out.Num() < Num)
	{
		return;
	}
	for (int32 B = 0; B < Num; ++B)
	{
		const int32 Parent = Ref.GetParentIndex(B);
		Out[B] = Parent >= 0 ? Space[B].GetRelativeTransform(Space[Parent]) : Space[B];
	}
	Mesh->MarkRefreshTransformDirty();
}
