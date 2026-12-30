`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_S = 0,  errortime_S = 0;
    int errors_CO = 0, errortime_CO = 0;
    int shown = 0;

    logic [3:0] A_in, B_in;
    logic       C_1;
    wire  [3:0] S_ref, S_dut;
    wire        CO_ref, CO_dut;

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    task automatic check();
        bit err;
        err = 0;
        samples++;
        if (S_ref !== (S_ref ^ S_dut ^ S_ref)) begin
            if (errors_S == 0) errortime_S = $time; errors_S++; err = 1; end
        if (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref)) begin
            if (errors_CO == 0) errortime_CO = $time; errors_CO++; err = 1; end
        if (err) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: A_in=%h B_in=%h C_1=%b | ref S=%h CO=%b | dut S=%h CO=%b",
                         $time, A_in, B_in, C_1, S_ref, CO_ref, S_dut, CO_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [8:0] v);   // {C_1, B_in, A_in}
        {C_1, B_in, A_in} = v;
        #5 check();
        #5;
    endtask

    initial begin
        {C_1, B_in, A_in} = 9'b0;
        #10;
        // exhaustive (2^9), ascending and descending
        for (int v = 0; v < 512; v++) apply(v[8:0]);
        for (int v = 511; v >= 0; v--) apply(v[8:0]);
        // carry-chain stress: full propagate chains toggled by the carry-in
        for (int a = 0; a < 16; a++) begin
            apply({1'b0, ~a[3:0], a[3:0]});
            apply({1'b1, ~a[3:0], a[3:0]});
            apply({1'b0, ~a[3:0], a[3:0]});
        end
        // random
        repeat (1000) apply($urandom);
        #1 $finish;
    end

    final begin
        if (errors_S)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errors_S, errortime_S);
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
