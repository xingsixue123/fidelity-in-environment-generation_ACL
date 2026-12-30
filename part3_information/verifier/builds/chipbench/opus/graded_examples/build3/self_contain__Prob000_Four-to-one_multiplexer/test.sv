`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_mux_out = 0, errortime_mux_out = 0;
    int shown = 0;

    logic [1:0] d0, d1, d2, d3, sel;
    wire  [1:0] mux_out_ref, mux_out_dut;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    task automatic check();
        samples++;
        if (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref)) begin
            if (errors_mux_out == 0) errortime_mux_out = $time;
            errors_mux_out++;
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: sel=%b d0=%b d1=%b d2=%b d3=%b  ref=%b dut=%b",
                         $time, sel, d0, d1, d2, d3, mux_out_ref, mux_out_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [9:0] v);   // {sel, d3, d2, d1, d0}
        {sel, d3, d2, d1, d0} = v;
        #5 check();
        #5;
    endtask

    initial begin
        {sel, d3, d2, d1, d0} = 10'b0;
        #10;
        // the prompt's waveform scenario: d0=11 d1=10 d2=01 d3=00, sel 00 -> 01 -> 10 -> 11 (twice)
        repeat (2)
            for (int s = 0; s < 4; s++) apply({s[1:0], 2'b00, 2'b01, 2'b10, 2'b11});
        // exhaustive: every sel with every data combination (2^10 vectors), sel varying fastest
        for (int v = 0; v < 256; v++)
            for (int s = 0; s < 4; s++) apply({s[1:0], v[7:0]});
        // only the data inputs change while sel is held
        for (int s = 0; s < 4; s++)
            for (int v = 0; v < 256; v++) apply({s[1:0], v[7:0]});
        // random
        repeat (500) apply($urandom);
        #1 $finish;
    end

    final begin
        if (errors_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", errors_mux_out, errortime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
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
