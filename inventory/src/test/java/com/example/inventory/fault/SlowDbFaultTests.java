package com.example.inventory.fault;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

// Tests run on H2, so this exercises the Thread.sleep fallback. The pg_sleep branch needs a real Postgres.
@SpringBootTest(properties = "inventory.faults.slow-db-delay=300ms")
@AutoConfigureMockMvc
class SlowDbFaultTests {

	@Autowired
	private MockMvc mockMvc;

	@Autowired
	private FaultState faultState;

	@AfterEach
	void reset() {
		faultState.set(FaultState.SLOW_DB, false);
	}

	private String createItem() throws Exception {
		String productId = "p-" + UUID.randomUUID();
		mockMvc.perform(post("/api/inventory")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"productId\":\"" + productId + "\",\"availableQuantity\":10}"))
				.andExpect(status().isCreated());
		return productId;
	}

	private Duration timeReserve(String productId) throws Exception {
		long start = System.nanoTime();
		mockMvc.perform(post("/api/inventory/" + productId + "/reserve")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"quantity\":1}"))
				.andExpect(status().isOk());
		return Duration.ofNanos(System.nanoTime() - start);
	}

	@Test
	void reserveIsSlowOnlyWhileFaultIsOn() throws Exception {
		String productId = createItem();

		faultState.set(FaultState.SLOW_DB, true);
		assertThat(timeReserve(productId)).isGreaterThanOrEqualTo(Duration.ofMillis(300));

		faultState.set(FaultState.SLOW_DB, false);
		assertThat(timeReserve(productId)).isLessThan(Duration.ofMillis(300));
	}

	@Test
	void slowDbIsAKnownFault() {
		assertThat(faultState.snapshot()).containsKey(FaultState.SLOW_DB);
	}
}
