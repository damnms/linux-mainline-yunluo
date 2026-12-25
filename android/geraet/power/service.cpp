// SPDX-License-Identifier: Apache-2.0
// Power HAL with a single feature: it lets the touchscreen wake the tablet on a double tap.
// Everything else is reported as unsupported.

#define LOG_TAG "power-yunluo"

#include <aidl/android/hardware/power/BnPower.h>
#include <android-base/file.h>
#include <android-base/logging.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>
#include <unistd.h>

#include <memory>
#include <string>
#include <vector>

using ndk::ScopedAStatus;
using namespace aidl::android::hardware::power;

namespace {

// Off, the touch controller sleeps and the panel loses its power with the picture.
// yunluo-module.sh gives the file to "system".
constexpr char kWakeup[] =
        "/sys/devices/platform/soc/1100a000.spi/spi_master/spi0/spi0.0/power/wakeup";

ScopedAStatus unsupported() {
    return ScopedAStatus::fromExceptionCode(EX_UNSUPPORTED_OPERATION);
}

bool supported(Mode mode) {
    return mode == Mode::DOUBLE_TAP_TO_WAKE && access(kWakeup, W_OK) == 0;
}

class Power : public BnPower {
  public:
    ScopedAStatus setMode(Mode mode, bool enabled) override {
        if (!supported(mode)) return ScopedAStatus::ok();
        if (!android::base::WriteStringToFile(enabled ? "enabled" : "disabled", kWakeup))
            PLOG(ERROR) << "cannot switch waking by touch";
        return ScopedAStatus::ok();
    }

    ScopedAStatus isModeSupported(Mode mode, bool* out) override {
        *out = supported(mode);
        return ScopedAStatus::ok();
    }

    ScopedAStatus setBoost(Boost, int32_t) override { return ScopedAStatus::ok(); }

    ScopedAStatus isBoostSupported(Boost, bool* out) override {
        *out = false;
        return ScopedAStatus::ok();
    }

    ScopedAStatus createHintSession(int32_t, int32_t, const std::vector<int32_t>&, int64_t,
                                    std::shared_ptr<IPowerHintSession>*) override {
        return unsupported();
    }

    ScopedAStatus createHintSessionWithConfig(int32_t, int32_t, const std::vector<int32_t>&,
                                              int64_t, SessionTag, SessionConfig*,
                                              std::shared_ptr<IPowerHintSession>*) override {
        return unsupported();
    }

    ScopedAStatus getHintSessionPreferredRate(int64_t*) override { return unsupported(); }

    ScopedAStatus getSessionChannel(int32_t, int32_t, ChannelConfig*) override {
        return unsupported();
    }

    ScopedAStatus closeSessionChannel(int32_t, int32_t) override { return ScopedAStatus::ok(); }

    ScopedAStatus getSupportInfo(SupportInfo* out) override {
        *out = {};
        out->usesSessions = false;
        if (supported(Mode::DOUBLE_TAP_TO_WAKE))
            out->modes = int64_t{1} << static_cast<int>(Mode::DOUBLE_TAP_TO_WAKE);
        // The interface asks for at least 1, also without support
        out->compositionData.maxBatchSize = 1;
        return ScopedAStatus::ok();
    }

    ScopedAStatus getCpuHeadroom(const CpuHeadroomParams&, CpuHeadroomResult*) override {
        return unsupported();
    }

    ScopedAStatus getGpuHeadroom(const GpuHeadroomParams&, GpuHeadroomResult*) override {
        return unsupported();
    }

    ScopedAStatus sendCompositionData(const std::vector<CompositionData>&) override {
        return ScopedAStatus::ok();
    }

    ScopedAStatus sendCompositionUpdate(const CompositionUpdate&) override {
        return ScopedAStatus::ok();
    }
};

}  // namespace

int main() {
    ABinderProcess_setThreadPoolMaxThreadCount(0);
    auto service = ndk::SharedRefBase::make<Power>();
    const std::string name = std::string(IPower::descriptor) + "/default";
    CHECK_EQ(AServiceManager_addService(service->asBinder().get(), name.c_str()), STATUS_OK);
    ABinderProcess_joinThreadPool();
    return 1;
}
