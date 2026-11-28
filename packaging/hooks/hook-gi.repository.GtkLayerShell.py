from PyInstaller.utils.hooks.gi import GiModuleInfo


def hook(hook_api):
    info = GiModuleInfo('GtkLayerShell', '0.1', hook_api=hook_api)
    if not info.available:
        raise RuntimeError('Instale gir1.2-gtklayershell-0.1 antes de gerar o pacote Linux')
    binaries, datas, hiddenimports = info.collect_typelib_data()
    hook_api.add_binaries(binaries)
    hook_api.add_datas(datas)
    hook_api.add_imports(*hiddenimports)
