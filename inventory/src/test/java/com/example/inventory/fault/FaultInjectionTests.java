package com.example.inventory.fault;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class FaultInjectionTests {

	@Autowired
	private MockMvc mockMvc;

	@Autowired
	private FaultState faultState;

	@AfterEach
	void reset() {
		faultState.set(FaultState.RESERVE_FAILURE, false);
	}

	private void setFault(String name, boolean enabled) throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"" + name + "\",\"enabled\":" + enabled + "}"));
	}

	private String createItem() throws Exception {
		String productId = "p-" + UUID.randomUUID();
		mockMvc.perform(post("/api/inventory")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"productId\":\"" + productId + "\",\"availableQuantity\":10}"))
				.andExpect(status().isCreated());
		return productId;
	}

	private org.springframework.test.web.servlet.ResultActions reserve(String productId) throws Exception {
		return mockMvc.perform(post("/api/inventory/" + productId + "/reserve")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"quantity\":1}"));
	}

	@Test
	void reserveFailsWith500WhileFaultIsOnAndRecoversWhenOff() throws Exception {
		String productId = createItem();

		reserve(productId).andExpect(status().isOk());

		setFault("reserve-failure", true);
		reserve(productId).andExpect(status().isInternalServerError());

		setFault("reserve-failure", false);
		reserve(productId).andExpect(status().isOk());
	}

	@Test
	void faultStateIsListed() throws Exception {
		setFault("reserve-failure", true);
		mockMvc.perform(get("/api/admin/faults"))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.['reserve-failure']").value(true));
	}

	@Test
	void unknownFaultIsRejected() throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"nope\",\"enabled\":true}"))
				.andExpect(status().isBadRequest());
	}
}
