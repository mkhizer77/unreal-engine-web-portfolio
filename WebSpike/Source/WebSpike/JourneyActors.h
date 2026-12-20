#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BerlinKit.h"
#include "JourneyActors.generated.h"

class USplineComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class USkeletalMesh;
class UAnimSequence;
class UMaterialInterface;
class UTexture2D;

UENUM(BlueprintType)
enum class EJourneyMode : uint8
{
	Walk,
	Scooter,
	Train,
};

/** One stretch of the journey, starting at a spline point. */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyStage
{
	GENERATED_BODY()

	/** Spline point index where this stage starts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	int32 StartPoint = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	EJourneyMode Mode = EJourneyMode::Walk;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Title;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Subtitle;

	/** How far one scroll step carries you, relative to walking. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float SpeedScale = 1.f;

	/** Camera offset in the path frame: X back, Y right, Z up (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FVector CameraOffset = FVector(520.0, 0.0, 230.0);

	/** How far ahead on the path the camera looks (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float LookAhead = 900.f;

	/** Height above the path the camera aims at, at the look-ahead point (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float LookHeight = 140.f;

	/** Sideways shift of the look target in the path frame (Y right, cm): turns the view, e.g. along a river. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float LookSide = 0.f;

	/** Horizontal field of view for this stretch (degrees). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float FieldOfView = 62.f;

	/**
	 * Lens shift: how far below the middle of the frame the horizon sits, as a share of half the frame's height in
	 * a 16:9 frame. The camera stays level, so upright things stay upright in the picture (as in a drawing).
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float LensShift = 0.f;

	/**
	 * 1 frames the view the way a 16:9 picture covers the window (CSS object-fit: cover): the field of view is
	 * this stage's across a 16:9 frame, cropped top and bottom in a wider window and left and right in a narrower
	 * one. 0 leaves the engine's default, which keeps the height of the view and shows more to the sides in a
	 * wider window.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float CoverFit = 0.f;

	/** Light preset this stage blends into (0 night, 1 dawn, 2 day, 3 sunset). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	int32 TimeOfDay = 3;

	/** Distance over which the light blends in from the previous stage (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float LightBlend = 2500.f;
};

/** A place name that appears on screen when the rider passes a spline point. */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyLabel
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	int32 AtPoint = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Title;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Subtitle;
};

/** A line of a card's list: a short label (years, a name) and what goes with it. */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyRow
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Label;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Text;
};

/** A button on a card that opens an address (https:, mailto:). */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyLink
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Label;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Url;
};

/** One of several things a single stop tells about in turn (the projects without a stop of their own). */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyPage
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Title;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Meta;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Body;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Tag;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FLinearColor> Palette;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TObjectPtr<UTexture2D> Cover;

	/** Address of a video (YouTube, Vimeo or a file); empty: no video button. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Video;

	/** Address of a page about it (a store, a case study), and what the button that opens it says. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Link;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString LinkLabel;
};

/**
 * One piece of information shown on the way: a card in the 2D overlay (kicker, title, meta, body, tag, palette)
 * and, optionally, its title standing in the world as glowing letters ahead of the camera.
 */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyCard
{
	GENERATED_BODY()

	/** Distance along the route (cm) the card belongs to. It is on screen from At - Lead to At + Trail. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float At = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float Lead = 1600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float Trail = 1400.f;

	/** Small line above the title, e.g. "SKILL 03 / 08". */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Kicker;

	/** Empty: no 2D card, only the letters in the world. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Title;

	/** One short line under the title, always shown. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Summary;

	// The rest is folded away until the visitor opens the card (the button, Enter, or by stopping: bOpensWhenStopped).
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Meta;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Body;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyRow> Rows;

	/** A picture across the top of the details, and the address of a video they offer to play. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TObjectPtr<UTexture2D> Cover;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Video;

	/** Address of a page about it (a store, a case study), and what the button that opens it says. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Link;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString LinkLabel;

	/** If set, the details show these one at a time instead of the card's own, with arrows to turn between them. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyPage> Pages;

	/** Buttons, always shown (the ways to get in touch). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyLink> Links;

	/** The card unfolds by itself when the camera comes to rest here, and folds again when it moves on. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	bool bOpensWhenStopped = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Tag;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FLinearColor> Palette;

	/** The 2D card sits bottom right instead of bottom left. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	bool bRightSide = false;

	/** Held back until the avatar has walked in and turned round (the gate's greeting). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	bool bWaitsForAvatar = false;

	/** The title as it stands in the world (lines split by \\n), for reference; WorldMesh is what is drawn. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	FString WorldText;

	/**
	 * The title as solid letters (build_journey.Letters): middle at the origin, reading along +X with +Y up, the
	 * face at Z = 0 and the body behind it. Empty: nothing stands in the world for this card.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	TObjectPtr<UStaticMesh> WorldMesh;

	/** Something lying on the ground under the title (a checkpoint ring), in the route's frame, Z up. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	TObjectPtr<UStaticMesh> WorldMarker;

	/**
	 * The mesh is street furniture in the route's own frame (X along the route, Z up from the ground), set down
	 * at At + WorldAhead and simply there, instead of letters stood up to face the camera that rise into place.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	bool bWorldOnGround = false;

	/** Where the letters stand, from the route at At: this far further along, to the right, and up (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldAhead = 1700.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldSide = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldHeight = 400.f;

	/** Turn away from squarely facing back down the route (degrees). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldYaw = 0.f;

	/** Tip of the face (degrees, negative: down toward a camera that looks up at it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldPitch = 0.f;

	/** The letters rise out of the ground when the camera is this far from them along the route (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|World")
	float WorldReveal = 5200.f;
};

/** A chapter of the journey, for the rail along the bottom of the screen. */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FJourneyChapter
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Name;

	/** What comes up on entering it: a short line, and under it the chapter's own headline (empty: its name). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Lead;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString Headline;

	/** Distance along the route (cm) where it begins. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float Start = 0.f;
};

/** The route: a spline through Berlin and the stages along it. */
UCLASS()
class WEBSPIKE_API AJourneyPath : public AActor
{
	GENERATED_BODY()

public:
	AJourneyPath();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Journey")
	TObjectPtr<USplineComponent> Spline;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyStage> Stages;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyLabel> Labels;

	/** Draw the walking/riding avatar (off for scenes that place their own figure). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	bool bShowRider = true;

	/** Drive the sun, fog and sky light from the stages (off for scenes that set their own lighting). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	bool bDriveLighting = true;

	/** Header shown top centre for the whole journey. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString HeaderName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	FString HeaderRole;

	/** What is shown along the way, and the chapters it falls into. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyCard> Cards;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	TArray<FJourneyChapter> Chapters;

	/**
	 * The gate's greeting. The camera stops at spline point HoldPoint (-1: no stop); the avatar walks in from behind
	 * it to AvatarStand, turns round, and only then does scrolling carry on. Near the end of the route he stands at
	 * AvatarEnd, turned to AvatarEndYaw.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	int32 HoldPoint = -1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<USkeletalMesh> AvatarMesh;

	/** A standing idle clip. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<UAnimSequence> AvatarIdle;

	/** A walk on the spot (one cycle, two steps), and how far a cycle carries him at scale 1 (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<UAnimSequence> AvatarWalk;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	float AvatarStride = 150.f;

	/** A wave of the hand, played once over the idle from the chest up. Without it the wave is posed in code. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<UAnimSequence> AvatarWave;

	/** Overrides per material slot (empty entries keep the mesh's own material). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TArray<TObjectPtr<UMaterialInterface>> AvatarMaterials;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	float AvatarScale = 1.f;

	/** Actor yaw at which the mesh faces world +X. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	float AvatarMeshYaw = -90.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	FVector AvatarStand = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	bool bAvatarAtEnd = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	FVector AvatarEnd = FVector::ZeroVector;

	/** Direction he faces there (world yaw, degrees). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	float AvatarEndYaw = 180.f;

	/** The sparks he gathers out of at the gate: their mesh, and the materials they are drawn in, by turns. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<UStaticMesh> SparkMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TArray<TObjectPtr<UMaterialInterface>> SparkMaterials;

	/** The evening turns to night between these distances along the route (cm). NightTo <= NightFrom: it does not. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float NightFrom = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey")
	float NightTo = 0.f;

	/** The seated figure of the opening view: hidden once he has got up and walked to the gate. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Journey|Avatar")
	TObjectPtr<AActor> SeatedAvatar;

	/** Sets the spline from world points (linear between them is avoided: curve type stays curved). */
	UFUNCTION(BlueprintCallable, Category = "Journey")
	void SetPoints(const TArray<FVector>& WorldPoints);

	float Length() const;
	int32 StageAt(float Distance) const;
	float StageStart(int32 Stage) const;
	float StageEnd(int32 Stage) const;
	float PointDistance(int32 Point) const;
};

/** A train of identical cars; the journey pawn moves the cars along the path. */
UCLASS()
class WEBSPIKE_API AJourneyTrain : public AActor
{
	GENERATED_BODY()

public:
	AJourneyTrain();

	/** One car in local space, centred on X = 0 and running along +X. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Train")
	TArray<FBerlinPiece> CarPieces;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Train")
	int32 NumCars = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Train")
	float CarLength = 1800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Train")
	float CarGap = 60.f;

	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Train")
	bool LoadCarFromJson(const FString& FilePath);

	UFUNCTION(BlueprintCallable, Category = "Train")
	void Rebuild();

	void SetCarWorldTransform(int32 Car, const FTransform& World);

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

private:
	UPROPERTY(Transient)
	TArray<TObjectPtr<USceneComponent>> Cars;

	TArray<FBerlinPieceSet> Sets;
};

/**
 * Falling snow around the camera. The flakes are one instanced mesh; the material places each one from its
 * instance's random number and moves and wraps it on the GPU (world position offset). The instances themselves are
 * kept together just in front of the lens, so neither they nor their bounds are ever culled.
 */
UCLASS()
class WEBSPIKE_API ASnowfall : public AActor
{
	GENERATED_BODY()

public:
	ASnowfall();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	TObjectPtr<UStaticMesh> FlakeMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	TObjectPtr<UMaterialInterface> FlakeMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	int32 Count = 6000;

	/** Size of the box of snow kept around the camera (the material wraps flakes inside it). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	FVector BoxSize = FVector(3200.0, 3200.0, 1800.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	FVector2D FlakeScale = FVector2D(0.6, 1.4);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Snow")
	int32 Seed = 11;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& Transform) override;

private:
	void Build();
	void FollowCamera();

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> Flakes;
};

/**
 * Many copies of one mesh drawn as a single hierarchical instanced component (one draw per LOD and cluster),
 * so rows of trees, lamps and windows stay cheap in the browser.
 */
UCLASS()
class WEBSPIKE_API AInstancedProps : public AActor
{
	GENERATED_BODY()

public:
	AInstancedProps();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Props")
	TObjectPtr<UStaticMesh> Mesh;

	/** Overrides per material slot (empty entries keep the mesh's own material). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Props")
	TArray<TObjectPtr<UMaterialInterface>> Materials;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Props")
	TArray<FTransform> Instances;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Props")
	bool bCastShadow = true;

	/** Instances further than this from the camera are not drawn (0 = never culled). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Props")
	float CullDistance = 0.f;

	UFUNCTION(BlueprintCallable, Category = "Props")
	void Rebuild();

	virtual void OnConstruction(const FTransform& Transform) override;

private:
	UPROPERTY(VisibleAnywhere, Category = "Props")
	TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Component;
};

/**
 * A big wheel. The rim and spokes turn about the actor's X axis (the hub is at the actor's origin) and the cabins
 * ride round with them, staying upright. It turns only while it is on screen.
 */
UCLASS()
class WEBSPIKE_API AFerrisWheel : public AActor
{
	GENERATED_BODY()

public:
	AFerrisWheel();

	/** The turning part, built about its hub. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	TObjectPtr<UStaticMesh> WheelMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	TArray<TObjectPtr<UMaterialInterface>> WheelMaterials;

	/** One cabin, built hanging from its pivot at the origin. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	TObjectPtr<UStaticMesh> CabinMesh;

	/** Materials of the even and of the odd cabins. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	TArray<TObjectPtr<UMaterialInterface>> CabinMaterialsA;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	TArray<TObjectPtr<UMaterialInterface>> CabinMaterialsB;

	/** Distance of the cabins' pivots from the hub. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	float Radius = 2300.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	int32 NumCabins = 20;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wheel")
	float DegreesPerSecond = 3.f;

	UFUNCTION(BlueprintCallable, Category = "Wheel")
	void Rebuild();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void Pose();

	UPROPERTY(VisibleAnywhere, Category = "Wheel")
	TObjectPtr<UStaticMeshComponent> Wheel;

	UPROPERTY(VisibleAnywhere, Category = "Wheel")
	TObjectPtr<UInstancedStaticMeshComponent> CabinsA;

	UPROPERTY(VisibleAnywhere, Category = "Wheel")
	TObjectPtr<UInstancedStaticMeshComponent> CabinsB;

	float Angle = 0.f;
};

/** People walking back and forth inside a box. */
UCLASS()
class WEBSPIKE_API ABerlinCrowd : public AActor
{
	GENERATED_BODY()

public:
	ABerlinCrowd();

	/** Half size of the area, centred on the actor. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	FVector Extent = FVector(2000.0, 2000.0, 0.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	int32 Count = 24;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	int32 Seed = 7;

	/** 0 walks in any direction; otherwise the yaw people mostly walk along (and back). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	float PreferredYaw = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	bool bUsePreferredYaw = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Crowd")
	float Scale = 1.f;

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	struct FPerson
	{
		FVector2D Pos;
		FVector2D Dir;
		float Speed;
		float Phase;
		float Height;
		float Idle;
		bool bStanding;
		int32 Base[4]; // index of first piece per shape bucket used by this person
	};

	void Spawn();
	void Pose(int32 Index, bool bInitial);

	TArray<FPerson> People;
	FBerlinPieceSet Set;
	FRandomStream Rand;
};
