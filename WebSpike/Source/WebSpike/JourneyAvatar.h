#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "JourneyAvatar.generated.h"

class UPoseableMeshComponent;
class USkeletalMesh;
class UAnimSequence;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UInstancedStaticMeshComponent;
class UStaticMesh;

/**
 * Khizer on his feet. Each frame the pose is sampled from two clips, a standing idle and a walk on the spot, and
 * blended bone by bone by how much he is walking, so he comes to a stop in the idle clip without a cut. A turn of
 * the head toward the camera is laid over that, and a wave of the right hand. He stands with his soles on the
 * actor's origin.
 *
 * He can also gather out of thin air (SetAppear): sparks drift in from around him and settle on his limbs, feet
 * first, while his materials (M_AvatarReveal) draw him in from the ground up behind a glowing edge.
 */
UCLASS()
class WEBSPIKE_API AJourneyAvatar : public AActor
{
	GENERATED_BODY()

public:
	AJourneyAvatar();

	void Setup(USkeletalMesh* InMesh, UAnimSequence* InIdle, UAnimSequence* InWalk, UAnimSequence* InWave, const TArray<TObjectPtr<UMaterialInterface>>& Materials,
		UStaticMesh* SparkMesh, const TArray<TObjectPtr<UMaterialInterface>>& SparkMaterials);

	/** How long gathering takes until he is whole (seconds); the glow that follows takes GlowSeconds more. */
	static constexpr float AppearSeconds = 1.9f;
	static constexpr float GlowSeconds = 0.8f;
	static constexpr float WaveRate = 1.f;         // the wave clip is played as it was recorded

	/** Seconds into gathering: below 0 nothing of him shows, from AppearSeconds + GlowSeconds on he is simply there. Call after Pose. */
	void SetAppear(float Seconds);

	/** How far below the mesh's origin its soles are (cm, unscaled): the actor is lifted by this to stand on the ground. */
	float GetSoleDepth() const { return SoleDepth; }

	/**
	 * WalkWeight 0 stands, 1 walks; Phase is the walk cycle in radians (2 pi = two steps); LookYaw turns the head
	 * and shoulders (degrees, positive to his right). WaveTime is seconds since he began to wave: the wave clip plays
	 * once from the chest up and gives way to the idle again (without a clip, Wave 0..1 raises his right hand in code).
	 */
	void Pose(float DeltaSeconds, float WalkWeight, float Phase, float LookYaw, float Wave = 0.f, float WaveTime = 0.f);

	UPROPERTY(VisibleAnywhere, Category = "Avatar")
	TObjectPtr<UPoseableMeshComponent> Mesh;

private:
	enum EBone { Hips, Spine, Spine1, Spine2, Neck, Head, LUpLeg, LLeg, LFoot, RUpLeg, RLeg, RFoot, LArm, LForeArm, RArm, RForeArm, BoneCount };

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Idle;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Walk;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> WaveClip;

	TArray<bool> bChest;           // per mesh bone: the spine or anything that hangs from it

	float SoleDepth = 0.f;
	float MeshHeight = 180.f;

	struct FSpark
	{
		int32 Bone = 0;                // settles on this bone, Along the way to its parent, Jitter off the line
		float Along = 0.f;
		FVector Jitter = FVector::ZeroVector;
		FVector From = FVector::ZeroVector;   // where it starts, relative to where it settles
		float Wait = 0.f;              // 0..1: a little later than its height alone would have it
		float Size = 0.3f;
		float Spin = 1.f;              // radians it circles him on the way in
	};
	TArray<FSpark> Sparks;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> SparkSets;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Skins;

	float Shown = -100.f;          // what SetAppear last drew
	int32 Hand = INDEX_NONE;       // the right hand's bone

	TArray<int32> SkeletonIndex;   // per mesh bone: its index in the clip's skeleton
	TArray<int32> Role;            // per mesh bone: EBone or -1
	TArray<FTransform> Local;
	TArray<FTransform> Space;
	int32 BoneOf[BoneCount];
	float IdleTime = 0.f;
	bool bAxes = false;
	FVector Right = FVector::RightVector;
	FVector Up = FVector::UpVector;
	FVector Forward = FVector::ForwardVector;
	float IdleYaw = 0.f;           // how far the idle clip stands turned from straight ahead (radians about Up)
	float YawSign = 1.f;           // sign of a turn about Up that carries Forward toward Right
};
