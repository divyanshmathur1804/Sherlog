package com.example.inventory.fault;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record SetFaultRequest(@NotBlank String name, @NotNull Boolean enabled) {
}
