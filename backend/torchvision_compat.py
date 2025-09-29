"""
Compatibility patch for pytorchvideo with newer torchvision versions.
This module creates the missing torchvision.transforms.functional_tensor module.
"""

import sys
import torchvision.transforms.functional as F

# Create a module that redirects to torchvision.transforms.functional
class FunctionalTensorCompat:
    def __getattr__(self, name):
        # Try to get the attribute from F_t first
        if hasattr(F.F_t, name):
            return getattr(F.F_t, name)
        # Fall back to the main functional module
        return getattr(F, name)

# Create and register the missing module
sys.modules['torchvision.transforms.functional_tensor'] = FunctionalTensorCompat()