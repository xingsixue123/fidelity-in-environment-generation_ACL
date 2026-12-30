`timescale 1 ps/1 ps

// Combinational 4:1 mux: exhaustive over all 2^10 input combinations
// (the prompt's example values d0=11,d1=10,d2=01,d3=00 are applied first).
module tb();
    logic [1:0] d0, d1, d2, d3, sel;
    wire  [1:0] mux_out_ref, mux_out_dut;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_o = 0, errt_o = 0;

    task automatic check();
        samples++;
        if (mux_out_ref !== mux_out_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_o == 0) errt_o = $time;
            err_o++;
        end
    endtask

    initial begin
        // example from the prompt
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        for (int s = 0; s < 4; s++) begin
            sel = s[1:0]; #5; check(); #5;
        end
        // exhaustive
        for (int i = 0; i < 1024; i++) begin
            {sel, d3, d2, d1, d0} = i[9:0];
            #5; check(); #5;
        end
        #1 $finish;
    end

    final begin
        if (err_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", err_o, errt_o);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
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
