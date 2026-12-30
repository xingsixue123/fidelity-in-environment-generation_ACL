`timescale 1 ps/1 ps

// Full subtractor (combinational): all 8 input combinations are applied many
// times in sequential, reverse-Gray and random order; D and Co are compared
// 4 time units after every input change.
module tb();

    logic A, B, Ci;
    wire  D_ref, Co_ref, D_dut, Co_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_D = 0, errortime_D = 0, errors_Co = 0, errortime_Co = 0;

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    task automatic check();
        samples++;
        if ({D_ref, Co_ref} !== ({D_ref, Co_ref} ^ {D_dut, Co_dut} ^ {D_ref, Co_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (D_ref !== (D_ref ^ D_dut ^ D_ref)) begin
            if (errors_D == 0) errortime_D = $time;
            errors_D++;
        end
        if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) begin
            if (errors_Co == 0) errortime_Co = $time;
            errors_Co++;
        end
    endtask

    task automatic apply(input [2:0] v);
        {A, B, Ci} = v;
        #4 check();
        #6;
    endtask

    initial begin
        for (int r = 0; r < 4; r++)
            for (int v = 0; v < 8; v++) apply(v[2:0]);
        for (int v = 7; v >= 0; v--) apply(v[2:0]);
        for (int v = 0; v < 8; v++) apply(v[2:0] ^ (v[2:0] >> 1));   // Gray order
        for (int i = 0; i < 8; i++)                                  // every transition pair
            for (int j = 0; j < 8; j++) begin apply(i[2:0]); apply(j[2:0]); end
        repeat (200) apply($urandom);
        #10 $finish;
    end

    final begin
        if (errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errors_D, errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", errors_Co, errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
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
