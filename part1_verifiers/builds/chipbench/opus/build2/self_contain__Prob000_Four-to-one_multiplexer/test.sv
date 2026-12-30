`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_mux_out = 0; int tb_errtime_mux_out = 0; bit tb_en_mux_out = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    wire  [1:0] mux_out_ref;
    wire  [1:0] mux_out_dut;

    RefModule good1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref) );

    TopModule top_module1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_mux_out && $isunknown(mux_out_ref)) tb_refx++;
        if (tb_en_mux_out && (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref))) begin
            if (tb_err_mux_out == 0) tb_errtime_mux_out = $time;
            tb_err_mux_out++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        tb_chk = 1;
        // the waveform of the prompt: fixed data, sel 00 -> 01 -> 10 -> 11
        for (int s = 0; s < 4; s++) @(posedge clk) sel <= s[1:0];
        for (int s = 3; s >= 0; s--) @(posedge clk) sel <= s[1:0];
        // exhaustive over all 1024 input combinations
        for (int i = 0; i < 1024; i++) @(posedge clk) {d0, d1, d2, d3, sel} <= i[9:0];
        repeat (500) @(posedge clk) {d0, d1, d2, d3, sel} <= $urandom;
        @(posedge clk);
        @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", tb_err_mux_out, tb_errtime_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #200000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
