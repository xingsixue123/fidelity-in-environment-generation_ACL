`timescale 1 ps/1 ps

// Combinational 4-bit adder with carry-in: exhaustive over all 2^9 input combinations.
module tb();
    logic [3:0] A_in, B_in;
    logic       C_1;
    wire  [3:0] S_ref, S_dut;
    wire        CO_ref, CO_dut;

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_S = 0, errt_S = 0, err_CO = 0, errt_CO = 0;

    task automatic check();
        samples++;
        if ({S_ref, CO_ref} !== {S_dut, CO_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (S_ref !== S_dut) begin
            if (err_S == 0) errt_S = $time;
            err_S++;
        end
        if (CO_ref !== CO_dut) begin
            if (err_CO == 0) errt_CO = $time;
            err_CO++;
        end
    endtask

    initial begin
        for (int i = 0; i < 512; i++) begin
            {C_1, B_in, A_in} = i[8:0];
            #5; check(); #5;
        end
        #1 $finish;
    end

    final begin
        if (err_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", err_S, errt_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (err_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", err_CO, errt_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
