`timescale 1 ps/1 ps

// 4-bit carry look-ahead adder (combinational): exhaustive test of all 512
// input combinations, outputs S and CO compared 4 time units after each change,
// followed by random fast-changing vectors. {CO,S} must equal A_in + B_in + C_1.
module tb();

    int errors = 0, errortime = 0, samples = 0;
    int errors_S = 0, errortime_S = 0, errors_CO = 0, errortime_CO = 0;

    logic [3:0] A_in, B_in;
    logic       C_1;
    wire  [3:0] S_ref, S_dut;
    wire        CO_ref, CO_dut;

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    task automatic check;
        samples++;
        if ({S_ref, CO_ref} !== ({S_ref, CO_ref} ^ {S_dut, CO_dut} ^ {S_ref, CO_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (S_ref !== (S_ref ^ S_dut ^ S_ref)) begin
            if (errors_S == 0) errortime_S = $time;
            errors_S++;
        end
        if (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref)) begin
            if (errors_CO == 0) errortime_CO = $time;
            errors_CO++;
        end
    endtask

    initial begin
        for (int v = 0; v < 512; v++) begin
            {C_1, B_in, A_in} = v[8:0];
            #4 check();
            #6;
        end
        // reverse order (different transitions) and random vectors
        for (int v = 511; v >= 0; v--) begin
            {C_1, B_in, A_in} = v[8:0];
            #4 check();
            #1;
        end
        repeat (500) begin
            {C_1, B_in, A_in} = $urandom;
            #4 check();
            #1;
        end
        #10 $finish;
    end

    final begin
        if (errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errors_S, errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", errors_CO, errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
