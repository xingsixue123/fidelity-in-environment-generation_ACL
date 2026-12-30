`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_wave = 0; int tb_errtime_wave = 0; bit tb_en_wave = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic [1:0] wave_choice;
    wire  [4:0] wave_ref;
    wire  [4:0] wave_dut;


    // keep wave_choice=w until the reference shows value v (at most 60 cycles)
    task automatic tb_until(input logic [1:0] w, input logic [4:0] v);
        @(posedge clk) wave_choice <= w;
        for (int i = 0; i < 60 && wave_ref != v; i++) @(posedge clk);
    endtask
    task automatic tb_run(input logic [1:0] w, input int n);
        @(posedge clk) wave_choice <= w;
        repeat (n - 1) @(posedge clk);
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_wave && $isunknown(wave_ref)) tb_refx++;
        if (tb_en_wave && (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref))) begin
            if (tb_err_wave == 0) tb_errtime_wave = $time;
            tb_err_wave++;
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
        rst_n = 1; wave_choice = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        // square from reset, several periods
        repeat (65) @(posedge clk);
        // sawtooth from 0 / 20, wrap
        tb_run(1, 50);
        // triangle starting from a non-zero value (counts down first), several periods
        tb_run(2, 100);
        // back to square from the middle of a ramp: holds 10 clocks first
        tb_run(1, 7);
        tb_run(0, 45);
        // triangle selected while wave is 0 (counts up straight away)
        tb_until(1, 0);
        tb_run(2, 60);
        // triangle selected at the top value 20, at 1 and at 19
        tb_until(1, 20);
        tb_run(2, 5);
        tb_until(1, 1);
        tb_run(2, 5);
        tb_until(1, 19);
        tb_run(2, 45);
        // triangle re-selected while ramping up: starts counting down again
        tb_until(2, 7);
        tb_run(1, 1);
        tb_run(2, 10);
        // square interrupted before its first change, then resumed (counter restarts)
        tb_run(0, 6);
        tb_run(1, 2);
        tb_run(0, 25);
        tb_run(2, 3);
        tb_run(0, 12);
        // sawtooth selected while wave is 20
        tb_until(0, 20);
        tb_run(1, 5);
        tb_until(2, 20);
        tb_run(1, 3);
        // short dwell times
        repeat (200) tb_run($urandom_range(0,2), $urandom_range(1,4));
        // random dwell times with asynchronous resets
        repeat (150) begin
            tb_run($urandom_range(0,2), $urandom_range(1,60));
            if ($urandom_range(0,9) == 0) begin
                #($urandom_range(1,8)) rst_n = 0;
                repeat ($urandom_range(0,2)) @(posedge clk) wave_choice <= $urandom_range(0,2);
                #($urandom_range(1,8)) rst_n = 1;
            end
        end
        repeat (5) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", tb_err_wave, tb_errtime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
