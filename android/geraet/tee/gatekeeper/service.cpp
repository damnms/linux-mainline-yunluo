// SPDX-License-Identifier: Apache-2.0
// AIDL Gatekeeper on top of the vendor's libhardware module (ro.hardware.gatekeeper).

#define LOG_TAG "gatekeeper-beanpod"

#include <aidl/android/hardware/gatekeeper/BnGatekeeper.h>
#include <android-base/logging.h>
#include <android/binder_manager.h>
#include <android/binder_process.h>
#include <endian.h>
#include <hardware/gatekeeper.h>
#include <hardware/hw_auth_token.h>
#include <string.h>

#include <memory>
#include <vector>

using aidl::android::hardware::gatekeeper::BnGatekeeper;
using aidl::android::hardware::gatekeeper::GatekeeperEnrollResponse;
using aidl::android::hardware::gatekeeper::GatekeeperVerifyResponse;
using aidl::android::hardware::gatekeeper::IGatekeeper;
using aidl::android::hardware::security::keymint::HardwareAuthenticatorType;
using ndk::ScopedAStatus;
using Bytes = std::vector<uint8_t>;

namespace {

// Layout of the handle all TEE Gatekeepers return, see system/gatekeeper/include/gatekeeper/password_handle.h
struct __attribute__((packed)) HandleHead {
    uint8_t version;
    uint64_t user_id;
};

ScopedAStatus fail(int32_t code) {
    return ScopedAStatus::fromServiceSpecificError(code);
}

const uint8_t* ptr(const Bytes& b) {
    return b.empty() ? nullptr : b.data();
}

class Gatekeeper : public BnGatekeeper {
  public:
    explicit Gatekeeper(gatekeeper_device_t* dev) : dev_(dev) {}

    ScopedAStatus enroll(int32_t uid, const Bytes& handle, const Bytes& password,
                         const Bytes& desired, GatekeeperEnrollResponse* rsp) override {
        if (desired.empty()) return fail(ERROR_GENERAL_FAILURE);
        uint8_t* out = nullptr;
        uint32_t len = 0;
        int ret = dev_->enroll(dev_, uid, ptr(handle), handle.size(), ptr(password),
                               password.size(), ptr(desired), desired.size(), &out, &len);
        std::unique_ptr<uint8_t[]> owned(out);
        if (ret > 0) {
            rsp->statusCode = ERROR_RETRY_TIMEOUT;
            rsp->timeoutMs = ret;
            return ScopedAStatus::ok();
        }
        HandleHead head;
        if (ret < 0 || !out || len < sizeof(head)) return fail(ERROR_GENERAL_FAILURE);
        memcpy(&head, out, sizeof(head));
        rsp->statusCode = STATUS_OK;
        rsp->secureUserId = static_cast<int64_t>(head.user_id);
        rsp->data.assign(out, out + len);
        return ScopedAStatus::ok();
    }

    ScopedAStatus verify(int32_t uid, int64_t challenge, const Bytes& handle,
                         const Bytes& password, GatekeeperVerifyResponse* rsp) override {
        if (handle.empty()) return fail(ERROR_GENERAL_FAILURE);
        uint8_t* out = nullptr;
        uint32_t len = 0;
        bool reenroll = false;
        int ret = dev_->verify(dev_, uid, challenge, ptr(handle), handle.size(), ptr(password),
                               password.size(), &out, &len, &reenroll);
        std::unique_ptr<uint8_t[]> owned(out);
        if (ret > 0) {
            rsp->statusCode = ERROR_RETRY_TIMEOUT;
            rsp->timeoutMs = ret;
            return ScopedAStatus::ok();
        }
        hw_auth_token_t token;
        if (ret < 0 || !out || len != sizeof(token)) return fail(ERROR_GENERAL_FAILURE);
        memcpy(&token, out, sizeof(token));
        rsp->statusCode = STATUS_OK;
        if (reenroll) rsp->statusCode = STATUS_REENROLL;
        auto& t = rsp->hardwareAuthToken;
        t.challenge = static_cast<int64_t>(token.challenge);
        t.userId = static_cast<int64_t>(token.user_id);
        t.authenticatorId = static_cast<int64_t>(token.authenticator_id);
        // These two are big endian in the token
        t.authenticatorType =
                static_cast<HardwareAuthenticatorType>(be32toh(token.authenticator_type));
        t.timestamp.milliSeconds = static_cast<int64_t>(be64toh(token.timestamp));
        t.mac.assign(token.hmac, token.hmac + sizeof(token.hmac));
        return ScopedAStatus::ok();
    }

    ScopedAStatus deleteUser(int32_t uid) override {
        if (!dev_->delete_user) return fail(ERROR_NOT_IMPLEMENTED);
        return dev_->delete_user(dev_, uid) ? fail(ERROR_GENERAL_FAILURE) : ScopedAStatus::ok();
    }

    ScopedAStatus deleteAllUsers() override {
        if (!dev_->delete_all_users) return fail(ERROR_NOT_IMPLEMENTED);
        return dev_->delete_all_users(dev_) ? fail(ERROR_GENERAL_FAILURE) : ScopedAStatus::ok();
    }

  private:
    gatekeeper_device_t* const dev_;
};

}  // namespace

int main() {
    const hw_module_t* module;
    gatekeeper_device_t* dev;
    int ret = hw_get_module(GATEKEEPER_HARDWARE_MODULE_ID, &module);
    if (!ret) ret = gatekeeper_open(module, &dev);
    // init starts the service again, the TEE may not be up yet
    if (ret) LOG(FATAL) << "no Gatekeeper module: " << ret;

    // One thread: the module is not known to be thread safe
    ABinderProcess_setThreadPoolMaxThreadCount(0);
    auto service = ndk::SharedRefBase::make<Gatekeeper>(dev);
    const std::string name = std::string(IGatekeeper::descriptor) + "/default";
    CHECK_EQ(AServiceManager_addService(service->asBinder().get(), name.c_str()), STATUS_OK);
    ABinderProcess_joinThreadPool();
    return 1;
}
