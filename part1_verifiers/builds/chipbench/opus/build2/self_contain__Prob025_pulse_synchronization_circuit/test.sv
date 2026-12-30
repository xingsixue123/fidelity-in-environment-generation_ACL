`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_data_out = 0; int tb_errtime_data_out = 0; bit tb_en_data_out = 1;

    // ---------------- clocks ----------------
    logic clk_fast = 1'b0;
    initial forever #5 clk_fast = ~clk_fast;
    logic clk_slow = 1'b0;
    initial begin #3; forever #50 clk_slow = ~clk_slow; end

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic data_in;
    wire  data_out_ref;
    wire  data_out_dut;


    // clk_fast: period 10 ps, rising edges at 5 + 10k; clk_slow: period 100 ps, rising edges at
    // 53 + 100k (never simultaneous with a clk_fast edge). data_out is compared at every falling
    // edge of clk_fast (t = 10k, never on a clk_slow edge).
    task automatic tb_pulse(input int gap);       // one-cycle pulse, then gap fast cycles low
        @(posedge clk_fast) data_in <= 1'b1;
        @(posedge clk_fast) data_in <= 1'b0;
        repeat (gap) @(posedge clk_fast);
    endtask


    RefModule good1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_data_out && $isunknown(data_out_ref)) tb_refx++;
        if (tb_en_data_out && (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref))) begin
            if (tb_err_data_out == 0) tb_errtime_data_out = $time;
            tb_err_data_out++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk_fast) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst_n = 1; data_in = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (25) @(posedge clk_fast);
        #2 rst_n = 1;
        repeat (30) @(posedge clk_fast);
        // pulses at every phase of the fast clock relative to the slow clock
        for (int ph = 0; ph < 10; ph++) tb_pulse(40 + ph);
        // pulse right after reset release
        #2 rst_n = 0;
        repeat (30) @(posedge clk_fast);
        #2 rst_n = 1;
        tb_pulse(50);
        // reset while a pulse is in flight / while data_out is high
        tb_pulse(8);
        #2 rst_n = 0;
        repeat (20) @(posedge clk_fast);
        #2 rst_n = 1;
        repeat (20) @(posedge clk_fast);
        tb_pulse(17);
        #2 rst_n = 0;
        repeat (5) @(posedge clk_fast);
        #2 rst_n = 1;
        repeat (40) @(posedge clk_fast);
        repeat (300) tb_pulse($urandom_range(31, 90));
        repeat (50) @(posedge clk_fast);
        $finish;
    end

    final begin
        if (tb_err_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", tb_err_data_out, tb_errtime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
