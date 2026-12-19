package com.example.inventory.exception;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import com.example.inventory.fault.FaultInjectedException;
import com.example.inventory.fault.UnknownFaultException;

@RestControllerAdvice
public class GlobalExceptionHandler {

	@ExceptionHandler(InventoryItemNotFoundException.class)
	public ProblemDetail handleNotFound(InventoryItemNotFoundException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, ex.getMessage());
	}

	@ExceptionHandler({ InventoryItemAlreadyExistsException.class, InsufficientStockException.class })
	public ProblemDetail handleConflict(RuntimeException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.CONFLICT, ex.getMessage());
	}

	@ExceptionHandler(ObjectOptimisticLockingFailureException.class)
	public ProblemDetail handleConcurrentUpdate(ObjectOptimisticLockingFailureException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.CONFLICT,
				"Stock was changed by another request, please retry");
	}

	@ExceptionHandler(FaultInjectedException.class)
	public ProblemDetail handleInjectedFault(FaultInjectedException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.INTERNAL_SERVER_ERROR, ex.getMessage());
	}

	@ExceptionHandler(UnknownFaultException.class)
	public ProblemDetail handleUnknownFault(UnknownFaultException ex) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, ex.getMessage());
	}
}
