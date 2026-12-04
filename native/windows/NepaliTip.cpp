#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <msctf.h>
#include <inputscope.h>
#include <wrl/client.h>

#include <atomic>
#include <functional>
#include <new>
#include <string>
#include <utility>

#include "../nepali_engine.h"

using Microsoft::WRL::ComPtr;

namespace {
constexpr GUID ClassId{0x98a95536, 0x77bc, 0x476d, {0xa0, 0xc6, 0x64, 0x47, 0xc1, 0x93, 0x2f, 0xa5}};
constexpr GUID ProfileId{0xe598055f, 0x7429, 0x42e7, {0xb9, 0xb7, 0x27, 0x69, 0x80, 0x1e, 0x6c, 0xf1}};
constexpr LANGID Language = 0x0461; // ne-NP
constexpr wchar_t Product[] = L"Nepali Phonetic";
HMODULE module;
std::atomic<long> liveObjects{0};

class Lifetime {
public:
    Lifetime() { ++liveObjects; }
    virtual ~Lifetime() { --liveObjects; }
    ULONG Add() { return ++references_; }
    ULONG ReleaseObject() { auto n = --references_; if (!n) delete this; return n; }
private:
    std::atomic<ULONG> references_{1};
};

std::wstring Wide(const char* value) {
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value, -1, nullptr, 0);
    if (size <= 1) return {};
    std::wstring result(size, L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value, -1, result.data(), size);
    result.pop_back();
    return result;
}

bool IsCompartmentSet(ITfContext* context, REFGUID identifier) {
    ComPtr<ITfCompartmentMgr> manager;
    ComPtr<ITfCompartment> compartment;
    if (FAILED(context->QueryInterface(IID_PPV_ARGS(&manager))) ||
        FAILED(manager->GetCompartment(identifier, &compartment))) return false;
    VARIANT value{};
    bool set = SUCCEEDED(compartment->GetValue(&value)) && value.vt == VT_I4 && value.lVal != 0;
    VariantClear(&value);
    return set;
}

class EditSession final : public ITfEditSession, public Lifetime {
public:
    explicit EditSession(std::function<HRESULT(TfEditCookie)> edit) : edit_(std::move(edit)) {}
    STDMETHODIMP QueryInterface(REFIID iid, void** output) override {
        if (!output) return E_POINTER;
        *output = nullptr;
        if (iid != IID_IUnknown && iid != IID_ITfEditSession) return E_NOINTERFACE;
        *output = static_cast<ITfEditSession*>(this);
        AddRef();
        return S_OK;
    }
    STDMETHODIMP_(ULONG) AddRef() override { return Add(); }
    STDMETHODIMP_(ULONG) Release() override { return ReleaseObject(); }
    STDMETHODIMP DoEditSession(TfEditCookie cookie) override { return edit_(cookie); }
private:
    std::function<HRESULT(TfEditCookie)> edit_;
};

struct Key {
    NepaliKey action{NI_CANCEL};
    uint32_t character{0};
};

Key Translate(WPARAM key, LPARAM details) {
    BYTE keyboard[256]{};
    if (!GetKeyboardState(keyboard)) return {};
    const bool ctrl = keyboard[VK_CONTROL] & 0x80;
    const bool alt = keyboard[VK_MENU] & 0x80;
    const bool shift = keyboard[VK_SHIFT] & 0x80;
    const bool win = (keyboard[VK_LWIN] | keyboard[VK_RWIN]) & 0x80;
    if (ctrl && shift && !alt && !win && key == VK_SPACE) return {NI_TOGGLE};
    if (ctrl || alt || win) return {};
    switch (key) {
        case VK_BACK: return {NI_BACKSPACE};
        case VK_DOWN: return {NI_NEXT};
        case VK_UP: return {NI_PREVIOUS};
        case VK_RETURN: return {NI_ACCEPT};
        case VK_ESCAPE: return {NI_KEEP_ROMAN};
    }
    WCHAR result[8]{};
    // Flag 4 prevents the test event from modifying the keyboard's dead-key state.
    int size = ToUnicodeEx(static_cast<UINT>(key), (details >> 16) & 0xff,
                           keyboard, result, 8, 4, GetKeyboardLayout(0));
    if (size != 1 || result[0] < 32 || result[0] > 126) return {};
    return {NI_CHARACTER, static_cast<uint32_t>(result[0])};
}

class Tip final : public ITfTextInputProcessorEx, public ITfKeyEventSink,
                  public ITfCompositionSink, public ITfThreadMgrEventSink, public Lifetime {
public:
    Tip() {
        auto* learning = ni_learning_new(nullptr);
        state_ = ni_new(learning, nullptr);
        ni_learning_free(learning);
    }

    ~Tip() override {
        ClosePanel();
        ni_free(state_);
    }

    STDMETHODIMP QueryInterface(REFIID iid, void** output) override {
        if (!output) return E_POINTER;
        *output = nullptr;
        if (iid == IID_IUnknown || iid == IID_ITfTextInputProcessor || iid == IID_ITfTextInputProcessorEx)
            *output = static_cast<ITfTextInputProcessorEx*>(this);
        else if (iid == IID_ITfKeyEventSink)
            *output = static_cast<ITfKeyEventSink*>(this);
        else if (iid == IID_ITfCompositionSink)
            *output = static_cast<ITfCompositionSink*>(this);
        else if (iid == IID_ITfThreadMgrEventSink)
            *output = static_cast<ITfThreadMgrEventSink*>(this);
        else return E_NOINTERFACE;
        AddRef();
        return S_OK;
    }

    STDMETHODIMP_(ULONG) AddRef() override { return Add(); }
    STDMETHODIMP_(ULONG) Release() override { return ReleaseObject(); }

    STDMETHODIMP Activate(ITfThreadMgr* manager, TfClientId id) override {
        return ActivateEx(manager, id, 0);
    }

    STDMETHODIMP ActivateEx(ITfThreadMgr* manager, TfClientId id, DWORD) override {
        if (!manager) return E_INVALIDARG;
        manager_ = manager;
        client_ = id;
        ComPtr<ITfKeystrokeMgr> keys;
        ComPtr<ITfSource> source;
        HRESULT hr = manager_.As(&keys);
        if (SUCCEEDED(hr)) hr = manager_.As(&source);
        if (SUCCEEDED(hr)) hr = keys->AdviseKeyEventSink(client_, this, TRUE);
        if (SUCCEEDED(hr)) hr = source->AdviseSink(IID_ITfThreadMgrEventSink,
                          static_cast<ITfThreadMgrEventSink*>(this), &focusCookie_);
        if (FAILED(hr)) Deactivate();
        return hr;
    }

    STDMETHODIMP Deactivate() override {
        Reset();
        if (manager_) {
            ComPtr<ITfKeystrokeMgr> keys;
            ComPtr<ITfSource> source;
            if (SUCCEEDED(manager_.As(&keys))) keys->UnadviseKeyEventSink(client_);
            if (focusCookie_ != TF_INVALID_COOKIE && SUCCEEDED(manager_.As(&source)))
                source->UnadviseSink(focusCookie_);
        }
        focusCookie_ = TF_INVALID_COOKIE;
        manager_.Reset();
        return S_OK;
    }

    STDMETHODIMP OnSetFocus(BOOL foreground) override {
        if (!foreground) Reset();
        return S_OK;
    }

    STDMETHODIMP OnSetFocus(ITfDocumentMgr*, ITfDocumentMgr*) override { Reset(); return S_OK; }
    STDMETHODIMP OnInitDocumentMgr(ITfDocumentMgr*) override { return S_OK; }
    STDMETHODIMP OnUninitDocumentMgr(ITfDocumentMgr*) override { return S_OK; }
    STDMETHODIMP OnPushContext(ITfContext*) override { return S_OK; }
    STDMETHODIMP OnPopContext(ITfContext* context) override {
        if (context == context_.Get()) Reset();
        return S_OK;
    }

    STDMETHODIMP OnTestKeyDown(ITfContext* context, WPARAM key, LPARAM flags, BOOL* eaten) override {
        if (!eaten) return E_POINTER;
        *eaten = Accepts(context, Translate(key, flags));
        return S_OK;
    }

    STDMETHODIMP OnKeyDown(ITfContext* context, WPARAM key, LPARAM flags, BOOL* eaten) override {
        if (!eaten) return E_POINTER;
        *eaten = FALSE;
        Key action = Translate(key, flags);
        if (!Accepts(context, action)) return S_OK;
        Edit(context, [this, context, action, eaten](TfEditCookie cookie) {
            if (IsLiteralField(cookie, context)) {
                Reset();
                return S_OK;
            }
            *eaten = ni_key(state_, action.action, action.character);
            return Render(cookie, context);
        });
        return S_OK;
    }

    STDMETHODIMP OnTestKeyUp(ITfContext*, WPARAM, LPARAM, BOOL* eaten) override { return Pass(eaten); }
    STDMETHODIMP OnKeyUp(ITfContext*, WPARAM, LPARAM, BOOL* eaten) override { return Pass(eaten); }
    STDMETHODIMP OnPreservedKey(ITfContext*, REFGUID, BOOL* eaten) override { return Pass(eaten); }

    STDMETHODIMP OnCompositionTerminated(TfEditCookie, ITfComposition* composition) override {
        if (composition_.Get() == composition) {
            composition_.Reset();
            context_.Reset();
            ni_key(state_, NI_CANCEL, 0);
            ClosePanel();
        }
        return S_OK;
    }

private:
    static HRESULT Pass(BOOL* eaten) { if (!eaten) return E_POINTER; *eaten = FALSE; return S_OK; }

    bool Accepts(ITfContext* context, Key key) const {
        if (!context || key.action == NI_CANCEL || IsCompartmentSet(context, GUID_COMPARTMENT_KEYBOARD_DISABLED)
            || IsCompartmentSet(context, GUID_COMPARTMENT_EMPTYCONTEXT)) return false;
        if (key.action == NI_TOGGLE) return true;
        if (!ni_nepali(state_)) return false;
        bool composing = context == context_.Get() && *ni_roman(state_);
        if (key.action != NI_CHARACTER) return composing;
        return composing || key.character == '.' ||
               (key.character >= 'A' && key.character <= 'Z') ||
               (key.character >= 'a' && key.character <= 'z');
    }

    static bool IsLiteralField(TfEditCookie cookie, ITfContext* context) {
        TF_SELECTION selection{};
        ULONG fetched = 0;
        if (FAILED(context->GetSelection(cookie, TF_DEFAULT_SELECTION, 1, &selection, &fetched))
            || !fetched) return false;
        ComPtr<ITfRange> range;
        range.Attach(selection.range);
        ComPtr<ITfProperty> property;
        VARIANT value{};
        bool literal = false;
        if (SUCCEEDED(context->GetProperty(GUID_PROP_INPUTSCOPE, &property)) &&
            SUCCEEDED(property->GetValue(cookie, range.Get(), &value)) && value.vt == VT_UNKNOWN) {
            ComPtr<ITfInputScope> scope;
            InputScope* scopes = nullptr;
            UINT count = 0;
            if (value.punkVal && SUCCEEDED(value.punkVal->QueryInterface(IID_PPV_ARGS(&scope))) &&
                SUCCEEDED(scope->GetInputScopes(&scopes, &count))) {
                for (UINT index = 0; index < count; ++index) {
                    switch (scopes[index]) {
                        case IS_PASSWORD: case IS_PRIVATE: case IS_NUMERIC_PIN:
                        case IS_URL: case IS_EMAIL_SMTPEMAILADDRESS: case IS_DIGITS: case IS_NUMBER:
                            literal = true;
                            break;
                    }
                }
            }
            CoTaskMemFree(scopes);
        }
        VariantClear(&value);
        return literal;
    }

    HRESULT Edit(ITfContext* context, std::function<HRESULT(TfEditCookie)> callback,
                 DWORD flags = TF_ES_SYNC | TF_ES_READWRITE) {
        ComPtr<ITfEditSession> edit;
        edit.Attach(new (std::nothrow) EditSession(std::move(callback)));
        if (!edit) return E_OUTOFMEMORY;
        HRESULT result = E_FAIL;
        HRESULT outer = context->RequestEditSession(client_, edit.Get(),
                                                    flags, &result);
        return FAILED(outer) ? outer : result;
    }

    HRESULT Finish(TfEditCookie cookie, const std::wstring& text) {
        auto composition = std::move(composition_);
        auto context = std::move(context_);
        return Complete(cookie, context.Get(), composition.Get(), text);
    }

    static HRESULT Complete(TfEditCookie cookie, ITfContext* context, ITfComposition* composition,
                            const std::wstring& text) {
        ComPtr<ITfRange> range;
        HRESULT hr = composition->GetRange(&range);
        if (SUCCEEDED(hr)) hr = range->SetText(cookie, 0, text.data(), static_cast<LONG>(text.size()));
        if (SUCCEEDED(hr)) PlaceCaret(cookie, context, range.Get());
        HRESULT end = composition->EndComposition(cookie);
        return FAILED(hr) ? hr : end;
    }

    static void PlaceCaret(TfEditCookie cookie, ITfContext* context, ITfRange* range) {
        ComPtr<ITfRange> caret;
        if (SUCCEEDED(range->Clone(&caret)) && SUCCEEDED(caret->Collapse(cookie, TF_ANCHOR_END))) {
            TF_SELECTION selection{};
            selection.range = caret.Get();
            selection.style.ase = TF_AE_NONE;
            context->SetSelection(cookie, 1, &selection);
        }
    }

    void Reset() {
        ni_key(state_, NI_CANCEL, 0);
        ClosePanel();
        auto context = std::move(context_);
        auto composition = std::move(composition_);
        if (context && composition) {
            Edit(context.Get(), [context, composition](TfEditCookie cookie) {
                return Complete(cookie, context.Get(), composition.Get(), L"");
            }, TF_ES_ASYNCDONTCARE | TF_ES_READWRITE);
        }
    }

    HRESULT Render(TfEditCookie cookie, ITfContext* context) {
        std::wstring committed = Wide(ni_commit(state_));
        std::wstring roman = Wide(ni_roman(state_));
        HRESULT hr = S_OK;
        if (composition_ && (roman.empty() || !committed.empty())) {
            hr = Finish(cookie, committed);
        } else if (!committed.empty()) {
            ComPtr<ITfInsertAtSelection> insert;
            hr = context->QueryInterface(IID_PPV_ARGS(&insert));
            if (SUCCEEDED(hr)) hr = insert->InsertTextAtSelection(cookie, TF_IAS_NOQUERY,
                committed.data(), static_cast<LONG>(committed.size()), nullptr);
        }
        if (!roman.empty() && SUCCEEDED(hr)) {
            ComPtr<ITfRange> range;
            if (!composition_) {
                ComPtr<ITfInsertAtSelection> insert;
                ComPtr<ITfContextComposition> manager;
                hr = context->QueryInterface(IID_PPV_ARGS(&insert));
                if (SUCCEEDED(hr)) hr = insert->InsertTextAtSelection(cookie, TF_IAS_QUERYONLY, nullptr, 0, &range);
                if (SUCCEEDED(hr)) hr = context->QueryInterface(IID_PPV_ARGS(&manager));
                if (SUCCEEDED(hr)) hr = manager->StartComposition(cookie, range.Get(), this, &composition_);
                if (SUCCEEDED(hr) && !composition_) hr = E_FAIL;
                if (SUCCEEDED(hr)) context_ = context;
            }
            if (SUCCEEDED(hr)) hr = composition_->GetRange(range.ReleaseAndGetAddressOf());
            if (SUCCEEDED(hr)) hr = range->SetText(cookie, 0, roman.data(), static_cast<LONG>(roman.size()));
            if (SUCCEEDED(hr)) {
                PlaceCaret(cookie, context, range.Get());
                ShowPanel(cookie, context, range.Get());
                return S_OK;
            }
        }
        ClosePanel();
        if (FAILED(hr)) {
            ni_key(state_, NI_CANCEL, 0);
            if (composition_ && context == context_.Get()) Finish(cookie, L"");
        }
        return hr;
    }

    void ShowPanel(TfEditCookie cookie, ITfContext* context, ITfRange* range) {
        ComPtr<ITfContextView> view;
        RECT caret{};
        BOOL clipped = FALSE;
        if (FAILED(context->GetActiveView(&view)) ||
            FAILED(view->GetTextExt(cookie, range, &caret, &clipped)) || clipped) {
            ClosePanel();
            return;
        }
        if (!panel_) {
            panel_ = CreateWindowExW(WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, L"STATIC", L"",
                WS_POPUP | WS_BORDER | SS_LEFT | SS_NOPREFIX, 0, 0, 0, 0, nullptr, nullptr, module, nullptr);
            if (!panel_) return;
            font_ = CreateFontW(-20, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET,
                                OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, 0, L"Kalimati");
            SendMessageW(panel_, WM_SETFONT, reinterpret_cast<WPARAM>(font_), FALSE);
        }

        std::wstring choices = Wide(ni_candidates(state_));
        std::wstring lines;
        size_t start = 0, index = 0;
        while (start < choices.size()) {
            size_t end = choices.find(L'\n', start);
            if (end == std::wstring::npos) end = choices.size();
            lines += (index == ni_selected(state_) ? L"> " : L"  ");
            lines += std::to_wstring(++index) + L". " + choices.substr(start, end - start) + L"\r\n";
            start = end + 1;
        }
        SetWindowTextW(panel_, lines.c_str());
        MONITORINFO info{};
        info.cbSize = sizeof(info);
        if (!GetMonitorInfoW(MonitorFromRect(&caret, MONITOR_DEFAULTTONEAREST), &info)) {
            ClosePanel();
            return;
        }
        int width = min(400, info.rcWork.right - info.rcWork.left);
        int height = static_cast<int>(index) * 27 + 8;
        int left = max(info.rcWork.left, min(caret.left, info.rcWork.right - width));
        int top = caret.bottom + height <= info.rcWork.bottom ? caret.bottom :
                  max(info.rcWork.top, caret.top - height);
        SetWindowPos(panel_, HWND_TOPMOST, left, top, width, height, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    }

    void ClosePanel() {
        if (panel_) DestroyWindow(panel_);
        if (font_) DeleteObject(font_);
        panel_ = nullptr;
        font_ = nullptr;
    }

    NepaliState* state_{nullptr};
    TfClientId client_{0};
    DWORD focusCookie_{TF_INVALID_COOKIE};
    ComPtr<ITfThreadMgr> manager_;
    ComPtr<ITfContext> context_;
    ComPtr<ITfComposition> composition_;
    HWND panel_{nullptr};
    HFONT font_{nullptr};
};

class Factory final : public IClassFactory, public Lifetime {
public:
    STDMETHODIMP QueryInterface(REFIID iid, void** output) override {
        if (!output) return E_POINTER;
        *output = nullptr;
        if (iid != IID_IUnknown && iid != IID_IClassFactory) return E_NOINTERFACE;
        *output = static_cast<IClassFactory*>(this);
        AddRef();
        return S_OK;
    }
    STDMETHODIMP_(ULONG) AddRef() override { return Add(); }
    STDMETHODIMP_(ULONG) Release() override { return ReleaseObject(); }
    STDMETHODIMP CreateInstance(IUnknown* outer, REFIID iid, void** output) override {
        if (!output) return E_POINTER;
        *output = nullptr;
        if (outer) return CLASS_E_NOAGGREGATION;
        auto* instance = new (std::nothrow) Tip();
        if (!instance) return E_OUTOFMEMORY;
        HRESULT hr = instance->QueryInterface(iid, output);
        instance->Release();
        return hr;
    }
    STDMETHODIMP LockServer(BOOL lock) override {
        if (lock) ++liveObjects; else --liveObjects;
        return S_OK;
    }
};

std::wstring ClassPath() {
    wchar_t identifier[39]{};
    StringFromGUID2(ClassId, identifier, 39);
    return std::wstring(L"Software\\Classes\\CLSID\\") + identifier;
}

HRESULT RegisterClass(const std::wstring& path, const wchar_t* dll) {
    HKEY key = nullptr;
    LSTATUS status = RegCreateKeyExW(HKEY_LOCAL_MACHINE, (path + L"\\InprocServer32").c_str(),
                                    0, nullptr, 0, KEY_SET_VALUE, nullptr, &key, nullptr);
    if (status != ERROR_SUCCESS) return HRESULT_FROM_WIN32(status);
    status = RegSetValueExW(key, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(dll),
                            static_cast<DWORD>((wcslen(dll) + 1) * sizeof(wchar_t)));
    if (status == ERROR_SUCCESS) {
        constexpr wchar_t model[] = L"Apartment";
        status = RegSetValueExW(key, L"ThreadingModel", 0, REG_SZ,
            reinterpret_cast<const BYTE*>(model), sizeof(model));
    }
    RegCloseKey(key);
    return HRESULT_FROM_WIN32(status);
}

HRESULT RegisterTip(const wchar_t* dll) {
    ComPtr<ITfInputProcessorProfiles> profiles;
    ComPtr<ITfCategoryMgr> categories;
    HRESULT hr = CoCreateInstance(CLSID_TF_InputProcessorProfiles, nullptr, CLSCTX_INPROC_SERVER,
                                  IID_PPV_ARGS(&profiles));
    if (SUCCEEDED(hr)) hr = CoCreateInstance(CLSID_TF_CategoryMgr, nullptr, CLSCTX_INPROC_SERVER,
                                              IID_PPV_ARGS(&categories));
    if (SUCCEEDED(hr)) hr = profiles->Register(ClassId);
    if (SUCCEEDED(hr)) hr = profiles->AddLanguageProfile(ClassId, Language, ProfileId, Product,
               static_cast<ULONG>(wcslen(Product)), dll, static_cast<ULONG>(wcslen(dll)), 0);
    if (SUCCEEDED(hr)) hr = categories->RegisterCategory(ClassId, GUID_TFCAT_TIP_KEYBOARD, ClassId);
    return hr;
}

HRESULT RemoveTip() {
    ComPtr<ITfInputProcessorProfiles> profiles;
    ComPtr<ITfCategoryMgr> categories;
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_CategoryMgr, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_PPV_ARGS(&categories))))
        categories->UnregisterCategory(ClassId, GUID_TFCAT_TIP_KEYBOARD, ClassId);
    if (SUCCEEDED(CoCreateInstance(CLSID_TF_InputProcessorProfiles, nullptr, CLSCTX_INPROC_SERVER,
                                   IID_PPV_ARGS(&profiles)))) {
        profiles->RemoveLanguageProfile(ClassId, Language, ProfileId);
        profiles->Unregister(ClassId);
    }
    LSTATUS status = RegDeleteTreeW(HKEY_LOCAL_MACHINE, ClassPath().c_str());
    return status == ERROR_FILE_NOT_FOUND ? S_OK : HRESULT_FROM_WIN32(status);
}
} // namespace

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) module = instance;
    return TRUE;
}

extern "C" __declspec(dllexport) HRESULT STDAPICALLTYPE DllGetClassObject(
    REFCLSID clsid, REFIID iid, void** output) {
    if (!output) return E_POINTER;
    *output = nullptr;
    if (clsid != ClassId) return CLASS_E_CLASSNOTAVAILABLE;
    auto* factory = new (std::nothrow) Factory();
    if (!factory) return E_OUTOFMEMORY;
    HRESULT hr = factory->QueryInterface(iid, output);
    factory->Release();
    return hr;
}

extern "C" __declspec(dllexport) HRESULT STDAPICALLTYPE DllCanUnloadNow() {
    return liveObjects == 0 ? S_OK : S_FALSE;
}

extern "C" __declspec(dllexport) HRESULT STDAPICALLTYPE DllRegisterServer() {
    wchar_t path[32768]{};
    DWORD length = GetModuleFileNameW(module, path, _countof(path));
    if (!length || length >= _countof(path)) return E_FAIL;
    HRESULT apartment = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (FAILED(apartment) && apartment != RPC_E_CHANGED_MODE) return apartment;
    HRESULT hr = RegisterClass(ClassPath(), path);
    if (SUCCEEDED(hr)) hr = RegisterTip(path);
    if (FAILED(hr)) RemoveTip();
    if (SUCCEEDED(apartment)) CoUninitialize();
    return hr;
}

extern "C" __declspec(dllexport) HRESULT STDAPICALLTYPE DllUnregisterServer() {
    HRESULT apartment = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (FAILED(apartment) && apartment != RPC_E_CHANGED_MODE) return apartment;
    HRESULT hr = RemoveTip();
    if (SUCCEEDED(apartment)) CoUninitialize();
    return hr;
}
