package com.example.inventory.fault;

import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/admin/faults")
public class FaultController {

	private static final Logger log = LoggerFactory.getLogger(FaultController.class);

	private final FaultState faultState;

	public FaultController(FaultState faultState) {
		this.faultState = faultState;
	}

	/** Turn a named fault on or off, e.g. {"name":"reserve-failure","enabled":true}. */
	@PostMapping
	public Map<String, Boolean> setFault(@Valid @RequestBody SetFaultRequest request) {
		faultState.set(request.name(), request.enabled());
		log.atWarn()
				.addKeyValue("fault", request.name())
				.addKeyValue("enabled", request.enabled())
				.log("Fault toggled");
		return faultState.snapshot();
	}

	@GetMapping
	public Map<String, Boolean> listFaults() {
		return faultState.snapshot();
	}
}
