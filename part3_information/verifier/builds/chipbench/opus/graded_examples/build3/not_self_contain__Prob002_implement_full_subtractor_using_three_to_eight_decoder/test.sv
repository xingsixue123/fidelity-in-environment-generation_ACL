`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_D = 0,  errortime_D = 0;
    int errors_Co = 0, errortime_Co = 0;
    int shown = 0;

    logic A, B, Ci;
    wire  D_ref, D_dut;
    wire  Co_ref, Co_dut;

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    task automatic check();
        bit err;
        err = 0;
        samples++;
        if (D_ref !== (D_ref ^ D_dut ^ D_ref)) begin
            if (errors_D == 0) errortime_D = $time; errors_D++; err = 1; end
        if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) begin
            if (errors_Co == 0) errortime_Co = $time; errors_Co++; err = 1; end
        if (err) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: A=%b B=%b Ci=%b | ref D=%b Co=%b | dut D=%b Co=%b",
                         $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [2:0] v);
        {A, B, Ci} = v;
        #5 check();
        #5;
    endtask

    initial begin
        {A, B, Ci} = 3'b000;
        #10;
        // exhaustive truth table, ascending and descending
        for (int v = 0; v < 8; v++) apply(v[2:0]);
        for (int v = 7; v >= 0; v--) apply(v[2:0]);
        // every ordered transition between input combinations
        for (int i = 0; i < 8; i++)
            for (int j = 0; j < 8; j++) begin
                apply(i[2:0]);
                apply(j[2:0]);
            end
        // random
        repeat (200) apply($urandom);
        #1 $finish;
    end

    final begin
        if (errors_D)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errors_D, errortime_D);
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
