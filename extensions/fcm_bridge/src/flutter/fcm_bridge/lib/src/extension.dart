import "package:flet/flet.dart";
import "package:flutter/widgets.dart";

import "fcm_bridge.dart";

class Extension extends FletExtension {
  @override
  Widget? createWidget(Key? key, Control control) {
    if (control.type == "FcmBridge") {
      return FcmBridgeControl(key: key, control: control);
    }
    return null;
  }
}
