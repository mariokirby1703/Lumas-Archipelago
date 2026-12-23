// Included in the AP module: no original game resources or extra actors needed.
#include <dCourse.h>

extern "C" bool APPlayerInDemo(void*);
extern char CameraLockEnabled;
extern VEC2 CameraLockPosition;
extern void *StageScreen;

struct APTrapState {
    u32 extraHits, darknessFrames, earthquakeFrames, scrollFrames;
    u32 timerPointer, timerValue;
    bool fastTimer, timerSample, scrollOwned;
    int scrollArea, scrollZone;
    void *scrollBg;
    float scrollX, scrollY;
    int scrollAxis;
};
static APTrapState apTraps;

static bool APTrapPlayerReady(void *player) {
    return player && APInCourse() && !APPlayerInDemo(player)
        && *(u32*)((u8*)player + 0x1090) == *(u32*)((u8*)player + 0x14E0)
        && !APPlayerIsStatus(player, 4) && !APPlayerIsStatus(player, 6)
        && !APPlayerIsStatus(player, 0x53);
}

extern "C" bool APInterceptHit(void *player, void *source, int damage) {
    // Protect normal damaging hits, not pits/lava, poison, crushing or DeathLink.
    // DAMAGE_10 (16), used by our ice trap, only freezes and never spends a hit.
    if (!gameplay || !apTraps.extraHits || !APTrapPlayerReady(player)
        || player != GetSpecificPlayerActor(0)
        || (damage != 0 && damage != 1 && damage != 2 && damage != 8 && damage != 15)
        || *(u32*)((u8*)player + 0x1074) || *(u32*)((u8*)player + 0x1078)) return false;
    --apTraps.extraHits;
    *(u32*)((u8*)player + 0x1074) = 127; // native damage blink/invulnerability timer
    return true;
}

extern "C" void APSuspendTrapCamera() {
    if (apTraps.scrollOwned) CameraLockEnabled = 0;
    apTraps.scrollOwned = false;
    apTraps.scrollBg = 0;
}

extern "C" void APResetLevelTraps() {
    APSuspendTrapCamera();
    apTraps.darknessFrames = apTraps.earthquakeFrames = apTraps.scrollFrames = 0;
    apTraps.fastTimer = apTraps.timerSample = false;
    apTraps.timerPointer = apTraps.timerValue = 0;
    events.inverseFrames = 0;
    // Unused Extra Hit charges survive ordinary course changes in this session.
}

extern "C" void APLeaveLevelTraps() {
    APSuspendTrapCamera();
    apTraps.timerSample = false;
}

extern "C" void APTrapOnDeath() {
    APLeaveLevelTraps();
    // Other deaths do not cancel the challenge: only native Time Up or a clear.
    if (GameTimer && *((u32*)GameTimer + 1) == 0) apTraps.fastTimer = false;
}

static bool APTrapClockRunning() {
    return !GameTimer || !*((u8*)GameTimer + 12); // native timer pause flag
}

static float APClamp(float value, float low, float high) {
    return value < low ? low : (value > high ? high : value);
}

static dCourse_c::zone_s *APTrapZone() {
    int area = GetAreaNum();
    if (!dCourseFull_c::instance || area < 0 || area >= 4) return 0;
    dCourse_c *course = dCourseFull_c::instance->get(area);
    if (!course || course->zoneCount < 1 || course->zoneCount > 64) return 0;
    for (int i = 0; i < course->zoneCount; ++i)
        if (course->zone[i].entryID == GetZoneNum()) return &course->zone[i];
    int index = GetZoneNum();
    return index >= 0 && index < course->zoneCount ? &course->zone[index] : 0;
}

extern "C" int APTrapScrollAxis(int width, int height) {
    return height > width ? 1 : 0; // tall zones scroll up; wide zones scroll right
}

static void APTickTrapScroll(void *player) {
    if (!apTraps.scrollFrames) { APSuspendTrapCamera(); return; }
    ClassWithCameraInfo *view = ClassWithCameraInfo::instance;
    dCourse_c::zone_s *zone = APTrapZone();
    if (!view || !zone || !BG_GM_ptr || view->screenWidth <= 0 || view->screenHeight <= 0
        || zone->xSize <= 0 || zone->ySize <= 0) { APSuspendTrapCamera(); return; }
    int area = GetAreaNum(), zoneID = GetZoneNum();
    if (apTraps.scrollOwned && (area != apTraps.scrollArea || zoneID != apTraps.scrollZone
                               || BG_GM_ptr != apTraps.scrollBg)) APSuspendTrapCamera();
    // Respect level-authored scrolling and other Newer camera owners. Never
    // rewrite the native rail state, which may contain a live path pointer.
    if (!apTraps.scrollOwned && CameraLockEnabled) { APSuspendTrapCamera(); return; }
    float halfW = view->screenWidth * 0.5f, halfH = view->screenHeight * 0.5f;
    float left = zone->xPos + halfW, right = zone->xPos + zone->xSize - halfW;
    float bottom = -zone->yPos - zone->ySize + halfH, top = -zone->yPos - halfH;
    int axis = APTrapScrollAxis(zone->xSize, zone->ySize);
    if ((axis == 0 && right <= left) || (axis == 1 && top <= bottom)) {
        APSuspendTrapCamera(); return; // a screen-sized room has nowhere to scroll
    }
    if (!apTraps.scrollOwned) {
        apTraps.scrollArea = area; apTraps.scrollZone = zoneID;
        apTraps.scrollBg = BG_GM_ptr; apTraps.scrollAxis = axis;
        apTraps.scrollX = view->screenCentreX;
        apTraps.scrollY = view->screenCentreY;
        apTraps.scrollOwned = true;
    }
    if (axis == 0) apTraps.scrollX += 0.5f;
    else apTraps.scrollY += 0.5f;
    // Narrow zones may be letterboxed: keep their perpendicular centre fixed.
    apTraps.scrollX = right > left ? APClamp(apTraps.scrollX, left, right) : (left + right) * 0.5f;
    apTraps.scrollY = top > bottom ? APClamp(apTraps.scrollY, bottom, top) : (top + bottom) * 0.5f;
    CameraLockPosition.x = apTraps.scrollX;
    CameraLockPosition.y = apTraps.scrollY;
    CameraLockEnabled = 1;
    Vec &pos = ((dStageActor_c*)player)->pos;
    // No synthetic crush while ahead of the viewport. Falling behind its left
    // edge, or below its bottom edge in a vertical zone, uses native death.
    bool behind = axis == 0 ? pos.x + 24 < apTraps.scrollX - halfW
                           : pos.y + 32 < apTraps.scrollY - halfH;
    if (behind) APForcedDamage(player, 0, 11);
}

extern "C" void APFastTimerTick() {
    if (!apTraps.fastTimer || !GameTimer) { apTraps.timerSample = false; return; }
    u32 *raw = (u32*)GameTimer + 1;
    u32 value = *raw;
    if (!APTrapClockRunning()) {
        apTraps.timerSample = false; return;
    }
    if (apTraps.timerSample && apTraps.timerPointer == GameTimer && value < apTraps.timerValue) {
        u32 elapsed = apTraps.timerValue - value;
        // Mirror only ordinary fractional countdown. Scripted timer changes,
        // clock pickups and the Time Attack Trap establish a fresh baseline.
        // The native routine only emits Time Up while decrementing a positive
        // value. Leave its final fraction for that routine instead of silently
        // setting zero and suppressing the native death/Time Up event.
        u32 extra = elapsed * 3; // native step plus three extra steps = 4x
        if (elapsed < 4096) *raw = value > extra ? value - extra : (value ? 1 : 0);
    }
    apTraps.timerPointer = GameTimer;
    apTraps.timerValue = *raw;
    apTraps.timerSample = true;
}

extern "C" void APTickLevelTraps(void *player) {
    if (!player || !APInCourse() || APPlayerInDemo(player) || APPlayerIsStatus(player, 4)
        || !APTrapClockRunning()) {
        apTraps.timerSample = false;
        if (!player || !APInCourse() || APPlayerInDemo(player) || APPlayerIsStatus(player, 4))
            APSuspendTrapCamera();
        return;
    }
    APFastTimerTick();
    if (events.inverseFrames) --events.inverseFrames;
    if (apTraps.darknessFrames) --apTraps.darknessFrames;
    if (apTraps.earthquakeFrames) {
        if (!(apTraps.earthquakeFrames % 30) && StageScreen)
            ShakeScreen(StageScreen, 0, 1, 0, 0);
        --apTraps.earthquakeFrames;
    }
    if (apTraps.scrollFrames) {
        APTickTrapScroll(player);
        if (!--apTraps.scrollFrames) APSuspendTrapCamera();
    }
}

// A soft spotlight mask uses only vertex colours, avoiding custom textures or
// assumptions about which native darkness resources a course has loaded.
extern "C" int APDarknessAlpha(int distance, int radius) {
    if (radius <= 0) return 255;
    if (distance <= radius) return 0;
    if (distance >= radius * 2) return 255;
    return (distance - radius) * 255 / radius;
}

extern "C" int APDarknessAlphaSquared(int squared, int radius) {
    if (radius < 1) return 255;
    int inner = radius * radius, outerRadius = radius * 5 / 4;
    int outer = outerRadius * outerRadius;
    if (squared <= inner) return 0;
    if (squared >= outer) return 255;
    return (squared - inner) * 255 / (outer - inner);
}

extern "C" void APTrapDrawPriority(void*, unsigned int);
extern "C" void APApplyTrapCamera() {
    if (!gameplay || !apTraps.scrollOwned || !apTraps.scrollFrames || !APInCourse()) return;
    ClassWithCameraInfo *view = ClassWithCameraInfo::instance;
    void *player = GetSpecificPlayerActor(0);
    if (!view || !player || APPlayerInDemo(player)) return;
    float dx = apTraps.scrollX - view->screenCentreX;
    float dy = apTraps.scrollY - view->screenCentreY;
    // The credits injector alone updates an intermediate BG position, which
    // ordinary camera modes need not use. Apply the final view matrix too.
    nw4r::g3d::Camera camera(GetCameraByID(0));
    Mtx matrix; camera.GetCameraMtx(&matrix);
    for (int row = 0; row < 3; ++row)
        matrix[row][3] -= matrix[row][0] * dx + matrix[row][1] * dy;
    camera.SetCameraMtxDirectly(matrix);
    view->screenLeft += dx; view->screenTop += dy;
    view->screenCentreX = apTraps.scrollX; view->screenCentreY = apTraps.scrollY;
}

class APDarknessRenderer : public m3d::proc_c {
public:
    bool ready;
    mHeapAllocator_c allocator;
    APDarknessRenderer() : ready(false) {}
    void drawOpa() {}
    void drawXlu();
};
static APDarknessRenderer apDarknessRenderer;

extern "C" void APDrawTrapOverlay() {
    APApplyTrapCamera();
    if (!gameplay || !apTraps.darknessFrames || !APInCourse()) return;
    void *player = GetSpecificPlayerActor(0);
    if (!player || APPlayerInDemo(player)) return;
    if (!apDarknessRenderer.ready) {
        apDarknessRenderer.allocator.setup(GameHeaps[0], 0x20);
        apDarknessRenderer.ready = apDarknessRenderer.setup(&apDarknessRenderer.allocator);
        if (apDarknessRenderer.ready) APTrapDrawPriority(apDarknessRenderer.scnObj, 255);
    }
    if (apDarknessRenderer.ready) apDarknessRenderer.scheduleForDrawing();
}

void APDarknessRenderer::drawXlu() {
    if (!gameplay || !apTraps.darknessFrames || !APInCourse()) return;
    ClassWithCameraInfo *view = ClassWithCameraInfo::instance;
    dStageActor_c *player = (dStageActor_c*)GetSpecificPlayerActor(0);
    if (!view || !player || APPlayerInDemo(player) || view->screenWidth <= 0 || view->screenHeight <= 0) return;
    GXClearVtxDesc();
    GXSetVtxDesc(GX_VA_POS, GX_DIRECT); GXSetVtxDesc(GX_VA_CLR0, GX_DIRECT);
    GXSetVtxAttrFmt(GX_VTXFMT0, GX_VA_POS, GX_POS_XYZ, GX_F32, 0);
    GXSetVtxAttrFmt(GX_VTXFMT0, GX_VA_CLR0, GX_CLR_RGBA, GX_RGBA8, 0);
    GXSetNumTexGens(0); GXSetNumIndStages(0);
    for (int i = 0; i < 16; ++i) GXSetTevDirect(i);
    GXSetNumChans(1);
    GXSetChanCtrl(GX_COLOR0A0, GX_DISABLE, GX_SRC_REG, GX_SRC_VTX, GX_LIGHTNULL, GX_DF_NONE, GX_AF_NONE);
    GXSetChanAmbColor(GX_COLOR0A0, (GXColor){255,255,255,255});
    GXSetChanMatColor(GX_COLOR0A0, (GXColor){255,255,255,255});
    GXSetNumTevStages(1);
    GXSetTevSwapModeTable(GX_TEV_SWAP0, GX_CH_RED, GX_CH_GREEN, GX_CH_BLUE, GX_CH_ALPHA);
    GXSetTevSwapMode(GX_TEVSTAGE0, GX_TEV_SWAP0, GX_TEV_SWAP0);
    GXSetTevOrder(GX_TEVSTAGE0, GX_TEXCOORDNULL, GX_TEXMAP_NULL, GX_COLOR0A0);
    GXSetTevOp(GX_TEVSTAGE0, GX_PASSCLR);
    GXSetZCompLoc(GX_FALSE);
    GXSetBlendMode(GX_BM_BLEND, GX_BL_SRCALPHA, GX_BL_INVSRCALPHA, GX_LO_SET);
    GXSetZMode(GX_FALSE, GX_ALWAYS, GX_FALSE);
    GXSetColorUpdate(GX_TRUE); GXSetAlphaUpdate(GX_FALSE);
    GXSetAlphaCompare(GX_ALWAYS, 0, GX_AOP_OR, GX_ALWAYS, 0);
    GXSetFog(GX_FOG_NONE, 0, 0, 0, 0, (GXColor){0,0,0,0});
    GXSetFogRangeAdj(GX_FALSE, 0, 0); GXSetCullMode(GX_CULL_NONE);
    nw4r::g3d::Camera camera(GetCameraByID(GetCurrentCameraID()));
    Mtx matrix; camera.GetCameraMtx(&matrix);
    GXLoadPosMtxImm(matrix, 0); GXSetCurrentMtx(0);
    int radius = (int)(view->screenHeight * 0.18f);
    float dx = view->screenWidth / 48, dy = view->screenHeight / 32;
    for (int y = 0; y < 32; ++y) for (int x = 0; x < 48; ++x) {
        GXBegin(GX_QUADS, GX_VTXFMT0, 4);
        for (int corner = 0; corner < 4; ++corner) {
            float vx = view->screenLeft + (x + (corner == 1 || corner == 2)) * dx;
            float vy = view->screenTop - (y + (corner >= 2)) * dy;
            float ax = vx - player->pos.x, ay = vy - (player->pos.y + 12);
            int alpha = APDarknessAlphaSquared((int)(ax * ax + ay * ay), radius);
            GXPosition3f32(vx, vy, 9000.0f);
            GXColor4u8(0, 0, 0, alpha);
        }
        GXEnd();
    }
}
