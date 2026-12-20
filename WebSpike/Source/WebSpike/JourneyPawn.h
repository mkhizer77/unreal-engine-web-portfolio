#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/GameModeBase.h"
#include "BerlinKit.h"
#include "JourneyActors.h"
#include "JourneyPawn.generated.h"

class UCameraComponent;
class AJourneyPath;
class AJourneyTrain;
class AJourneyAvatar;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class SWidget;

/** A lighting preset for the time-of-day keys (1 night, 2 sunrise, 3 day, 4 sunset). */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FTimeOfDay
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	FString Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	FRotator SunRotation = FRotator(-12.f, 180.f, 0.f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	FLinearColor SunColor = FLinearColor(1.f, 0.72f, 0.5f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	float SunIntensity = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	FLinearColor FogColor = FLinearColor(0.9f, 0.55f, 0.45f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	float SkyLightIntensity = 1.f;

	/** Glow of lamps and windows (0 by day). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light")
	float LampGlow = 0.f;
};

/**
 * The scroll-driven journey: scrolling moves the rider along the path, the stage decides whether they walk,
 * ride the scooter or sit in the train, and the camera follows with a per-stage offset.
 */
UCLASS()
class WEBSPIKE_API AJourneyPawn : public APawn
{
	GENERATED_BODY()

public:
	AJourneyPawn();

	UPROPERTY(VisibleAnywhere, Category = "Journey")
	TObjectPtr<UCameraComponent> Camera;

	/** Centimetres one scroll notch carries a walker; stages scale it. */
	UPROPERTY(EditAnywhere, Category = "Journey")
	float StepCm = 420.f;

	UPROPERTY(EditAnywhere, Category = "Journey")
	float Smoothing = 3.2f;

	UPROPERTY(EditAnywhere, Category = "Journey")
	TArray<FTimeOfDay> TimesOfDay;


	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
	virtual void CalcCamera(float DeltaTime, struct FMinimalViewInfo& OutResult) override;

	// Read by the overlay.
	float GetIntroAlpha() const;
	float GetRideAlpha() const;
	float GetLabelAlpha() const;
	float GetHintAlpha() const;
	FText GetLabelTitle() const { return FText::FromString(LabelTitle); }
	TOptional<float> GetProgress() const;
	FText GetHeaderName() const;
	FText GetHeaderRole() const;
	const AJourneyPath* GetPath() const { return Path; }
	/** The card on screen (null: none) and how far it has faded in. */
	const FJourneyCard* GetShownCard() const;
	int32 GetShownCardIndex() const { return ShownCard; }
	float GetCardAlpha() const { return CardAlpha; }
	int32 GetChapter() const;
	/** How much of chapter Index has been travelled (0..1). */
	float GetChapterProgress(int32 Index) const;
	/** Whether the card's folded part is showing, and whether it has one. */
	bool IsCardOpen() const;
	bool CanCardOpen() const;
	void ToggleCard();
	void OpenLink(int32 Index);
	/** Pages of the shown card's details (0: it has none of its own), and the one showing. */
	int32 NumPages() const;
	int32 GetPage() const { return Page; }
	void TurnPage(int32 By);
	void OpenVideo();
	void OpenPage();
	void OpenAddress(const FString& Url);
	/** The menu: a bar of the chapters. Choosing one fades out, puts the camera at its first stop and fades in. */
	bool IsMenuOpen() const { return bMenuOpen; }
	void ToggleMenu() { bMenuOpen = !bMenuOpen; }
	void GoToChapter(int32 Index);
	void GoHome();
	float GetFade() const { return Fade; }
	bool IsMusicOn() const { return bMusic; }
	void ToggleMusic();

	/** The look: the light, the sky, the air and the grade together. NextLook goes on to the next of them. */
	int32 GetLook() const { return LookIndex; }
	FText GetLookName() const;
	void NextLook();

private:
	void OnWheel(float Value);
	void OnForwardAxis(float Value);
	void OnBackAxis(float Value);
	void OnTouchPressed(ETouchIndex::Type Finger, FVector Location);
	void OnTouchMoved(ETouchIndex::Type Finger, FVector Location);
	void OnPrevPage() { TurnPage(-1); }
	void OnNextPage() { TurnPage(1); }
	void JumpTo(float NewDistance);
	void FinishGate();
	int32 Page = 0;
	bool bMenuOpen = false;
	bool bMusic = false;
	float Fade = 0.f;              // 0..1: black over the view while the camera is moved
	float JumpTarget = -1.f;       // where a jump is going (negative: none under way)
	float PendingTarget = -1.f;    // where the camera then walks on to by itself
	void OnClick();
	void ClickAt(const FVector2D& Point);
	double LastClick = 0.0;

	void AddUnits(float Units);
	void BuildRider();
	void PoseRider(const FTransform& Frame, EJourneyMode Mode, float Phase, float Lean);
	void UpdateLighting();
	void UpdateNight();
	void TogglePerf();
	void PerfSwitch(int32 Bit);
	void PerfFarSnow() { PerfSwitch(0); }
	void PerfNearSnow() { PerfSwitch(1); }
	void PerfClouds() { PerfSwitch(2); }
	void PerfLights() { PerfSwitch(3); }
	void TickPerf();
	bool bPerf = false;
	int32 PerfOff = 0, PerfFrames = 0;
	float PerfTime = 0.f;
	void ApplyLight(const FTimeOfDay& T);
	void UpdateLabel();
	FTransform FrameAt(float Distance, bool bKeepPitch) const;

	// The gate's greeting: the camera holds, the avatar walks in from behind it, turns round, and scrolling goes on.
	enum class EGate : uint8 { None, Waiting, Appearing, Greeting, Done };
	void SetupAvatar();
	void UpdateAvatar(float DeltaSeconds);
	void PlaceAvatar(const FVector& Location, float FacingYaw);

	// Letters standing in the world, and the card of the 2D overlay.
	struct FWorldText
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		TObjectPtr<UStaticMeshComponent> Marker;
		FVector Location = FVector::ZeroVector;
		FQuat Rotation = FQuat::Identity;
		float Along = 0.f;                                 // route distance of the place they stand
		float Sink = 0.f;                                  // how far down they start, out of sight in the ground
		float Shown = -1.f;
	};
	void BuildWorldTexts();
	void UpdateWorldTexts(float DeltaSeconds);
	void UpdateCard(float DeltaSeconds);

	UPROPERTY(Transient)
	TObjectPtr<AJourneyAvatar> Avatar;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> TextComponents;

	TArray<FWorldText> WorldTexts;
	EGate Gate = EGate::None;
	float HoldDistance = 0.f;
	float GateTime = 0.f;          // seconds in the current state
	float WalkDone = 0.f;          // centimetres walked
	float WalkLength = 1.f;
	float FrozenWalk = -1.f;       // review aid: -GateWalk=0.5 freezes him half way in
	FVector WalkFrom = FVector::ZeroVector, WalkVia = FVector::ZeroVector, WalkTo = FVector::ZeroVector;
	float AvatarYaw = 0.f, WalkYaw = 0.f, FaceYaw = 180.f;
	float AvatarPhase = 0.f, AvatarWalk = 0.f, AvatarLook = 0.f;
	float GateReveal = 0.f;        // 0..1: the greeting's text, once he has arrived
	bool bAvatarAtEnd = false;
	bool bEndWaved = false;
	float AppearClock = -1.f;      // seconds into his gathering at the gate; below 0 he has not begun, 100 he is there
	float WaveClock = 100.f;       // seconds since he raised his hand

	// Evening into night, and the look
	/** Everything a look sets, as numbers, so one can be run into another. */
	struct FLookState
	{
		FLinearColor Sun, SkyTint, Fog, Horizon, Zenith, Mist;
		FQuat SunRotation = FQuat::Identity;
		float Sky = 1.f, FogDensity = 1.f, Bloom = 1.f, Vignette = 0.4f, Exposure = 0.f, Marker = 1.f;
		FVector4 Saturation = FVector4(1, 1, 1, 1), Contrast = FVector4(1, 1, 1, 1), Gain = FVector4(1, 1, 1, 1), Shadows = FVector4(1, 1, 1, 1);
	};
	FLookState LookAt(int32 Index, float Night) const;
	void ApplyLook(const FLookState& S);
	bool bNightReady = false;
	float LastNight = -1.f;
	int32 LookIndex = 0;
	float LookAlpha = 1.f;         // 0..1 from the look before to this one
	FLookState LookFrom, LookShown, LookOwn;      // LookOwn: the level as it was built, the first look
	float DuskSky = 1.f, DuskFogDensity = 0.03f;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> SkyMaterials;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> HazeMaterials;
	/** The stops' markers: their ring (and how bright it is built) and their glows, turned up in bright looks. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> MarkerRings;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> MarkerGlows;
	float MarkerRingBase = 7.f;
	float CleanTime = 0.f;
	int32 ShownCard = -1;
	float CardAlpha = 0.f;
	int8 CardOverride = 0;         // +1 opened, -1 closed by hand; forgotten when the card changes
	float IdleTime = 0.f;          // seconds since the visitor last scrolled

	UPROPERTY(Transient)
	TObjectPtr<AJourneyPath> Path;

	UPROPERTY(Transient)
	TObjectPtr<AJourneyTrain> Train;

	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> RiderRoot;

	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> ScooterRoot;

	FBerlinPieceSet RiderSet;
	FBerlinPieceSet ScooterSet;

	float Distance = 0.f;
	float TargetDistance = 0.f;
	float WalkPhase = 0.f;
	float TimeSinceLabel = 100.f;
	int32 LabelIndex = -1;
	FString LabelTitle;
	float TouchLastY = 0.f;
	bool bTouching = false;
	bool bCameraInitialised = false;
	float DistanceSpeed = 0.f;     // cm a second, of the camera along the route
	FVector CamLocation = FVector::ZeroVector;
	FRotator CamRotation = FRotator::ZeroRotator;
	FVector CurrentOffset = FVector(520.0, 0.0, 230.0);
	float CurrentLensShift = 0.f;
	float CurrentCoverFit = 0.f;

	int32 ForcedTime = -1;

	// Screenshot tour for reviews: -JourneyShots=0,0.1,0.25 -JourneyShotDir=/path
	TArray<float> Shots;
	int32 ShotIndex = -1;
	float ShotTimer = 0.f;
	FString ShotDir;
	void TickShots(float DeltaSeconds);
	// Model lab: -LabPoses="x_y_z_pitch_yaw_fov;..." -JourneyShotDir=/path renders one frame from each fixed pose.
	TArray<FTransform> LabPoses;
	TArray<float> LabFovs;
	int32 LabIndex = -1;
	float LabTimer = 0.f;
	void TickLab(float DeltaSeconds);
	// Filming: -Film="name:camFrom:camTo:aimFrom:aimTo:fov:seconds[:route fraction for the light];..." (each point x_y_z, cm) -JourneyShotDir=/path writes every
	// frame of each move as <dir>/<name>/f_0001.png at a fixed 60 frames a second, the camera going evenly from one point to
	// the other while it looks at a point that goes evenly from aimFrom to aimTo.
	struct FFilmClip { FString Name; FVector From, To, AimFrom, AimTo; float Fov = 60.f; int32 Frames = 0; float RouteAt = 0.f; };
	TArray<FFilmClip> FilmClips;
	int32 FilmIndex = -1;
	int32 FilmFrame = -1;
	float FilmTimer = 0.f;
	void TickFilm(float DeltaSeconds);
	float LastLightKey = -1.f;

	TSharedPtr<SWidget> Overlay;
};

UCLASS()
class WEBSPIKE_API AJourneyGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AJourneyGameMode();
};
