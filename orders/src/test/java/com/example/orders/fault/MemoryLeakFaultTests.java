package com.example.orders.fault;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.function.BooleanSupplier;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

// Tiny chunks and a fast tick so the test is quick and uses at most 3 MB.
@SpringBootTest(properties = {
		"orders.faults.memory-leak-chunk-mb=1",
		"orders.faults.memory-leak-max-mb=3",
		"orders.faults.memory-leak-interval=50ms" })
@AutoConfigureMockMvc
class MemoryLeakFaultTests {

	@Autowired
	private MockMvc mockMvc;

	@Autowired
	private FaultState faultState;

	@Autowired
	private MemoryLeakFault leak;

	@AfterEach
	void reset() throws InterruptedException {
		faultState.set(FaultState.MEMORY_LEAK, false);
		// The release happens on the fault's scheduler thread at its next tick, not here. Wait for it,
		// otherwise memory leaked by this test is still held when the next test starts.
		assertThat(waitUntil(() -> leak.heldMb() == 0)).as("leak released after reset").isTrue();
	}

	private static boolean waitUntil(BooleanSupplier condition) throws InterruptedException {
		long deadline = System.currentTimeMillis() + 5_000;
		while (System.currentTimeMillis() < deadline) {
			if (condition.getAsBoolean()) {
				return true;
			}
			Thread.sleep(25);
		}
		return condition.getAsBoolean();
	}

	@Test
	void leakGrowsToTheCapAndIsReleasedWhenSwitchedOff() throws Exception {
		assertThat(leak.heldMb()).isZero();

		faultState.set(FaultState.MEMORY_LEAK, true);
		assertThat(waitUntil(() -> leak.heldMb() == 3)).isTrue();
		Thread.sleep(200);
		assertThat(leak.heldMb()).as("must stop at the cap").isEqualTo(3);

		faultState.set(FaultState.MEMORY_LEAK, false);
		assertThat(waitUntil(() -> leak.heldMb() == 0)).isTrue();
	}

	@Test
	void faultCanBeToggledAndListedOverHttp() throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"memory-leak\",\"enabled\":true}"))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.['memory-leak']").value(true));

		mockMvc.perform(get("/api/admin/faults"))
				.andExpect(jsonPath("$.['memory-leak']").value(true));
	}

	@Test
	void unknownFaultIsRejected() throws Exception {
		mockMvc.perform(post("/api/admin/faults")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{\"name\":\"nope\",\"enabled\":true}"))
				.andExpect(status().isBadRequest());
	}
}
