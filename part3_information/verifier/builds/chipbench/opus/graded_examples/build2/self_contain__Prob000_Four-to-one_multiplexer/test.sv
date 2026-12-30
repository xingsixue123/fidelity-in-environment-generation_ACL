`timescale 1 ps/1 ps

// Combinational 4:1 mux: exhaustive test of all 2^10 input combinations
// (plus the waveform example from the prompt), output checked 4 time units
// after every input change.
module tb();

    int errors = 0;
    int errortime = 0;
    int samples = 0;

    logic [1:0] d0, d1, d2, d3, sel;
    wire  [1:0] mux_out_ref, mux_out_dut;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    task automatic check;
        samples++;
        if (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        // waveform example of the prompt: d0=11 d1=10 d2=01 d3=00, sel 00->01->10->11
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        for (int s = 0; s < 4; s++) begin
            sel = s[1:0];
            #4 check();
            #6;
        end
        // exhaustive
        for (int v = 0; v < 1024; v++) begin
            {sel, d3, d2, d1, d0} = v[9:0];
            #4 check();
            #6;
        end
        // a few random vectors with fast changes
        repeat (200) begin
            {sel, d3, d2, d1, d0} = $urandom;
            #4 check();
            #1;
        end
        #10 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", errors, errortime);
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
