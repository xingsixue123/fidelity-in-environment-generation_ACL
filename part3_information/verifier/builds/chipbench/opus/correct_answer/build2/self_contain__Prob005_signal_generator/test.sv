`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change only right after a negedge (or at explicit off-edge times for async reset).
// The output is compared 1 ps before every clock edge (both edges).
// wave_choice=3 is never applied. Switching INTO the square wave while wave==20 is avoided
// (spec ambiguous: "keep current value 10 clocks, then 20" vs. toggling to 0).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [1:0] wave_choice;
    wire  [4:0] wave_ref, wave_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_wave = 0, errt_wave = 0;

    task automatic check();
        samples++;
        if (wave_ref !== wave_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_wave == 0) errt_wave = $time;
            err_wave++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // select a waveform (called right after a negedge); never enter square while wave==20
    task automatic sel(input logic [1:0] c);
        if (!(c == 2'd0 && wave_choice != 2'd0 && wave_ref == 5'd20))
            wave_choice = c;
    endtask

    task automatic step(input int n);
        repeat (n) @(negedge clk);
    endtask

    task automatic go(input logic [1:0] c, input int n);
        sel(c);
        step(n);
    endtask

    // wait (at negedges) until the reference shows value v, at most maxn cycles
    task automatic wait_val(input logic [4:0] v, input int maxn);
        int k;
        k = 0;
        while (wave_ref !== v && k < maxn) begin @(negedge clk); k++; end
    endtask

    // asynchronous reset asserted 2 ps after a posedge, released at a later negedge
    task automatic async_reset(input logic [1:0] c_during, input logic [1:0] c_after, input int ncyc);
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk);
        wave_choice = c_during;
        step(ncyc);
        rst_n = 1'b1;
        wave_choice = c_after;
    endtask

    // dwell times (cycles) for random switching
    function automatic int dwell(input int i);
        case (i)
            0: dwell = 1;   1: dwell = 2;   2: dwell = 3;   3: dwell = 4;
            4: dwell = 5;   5: dwell = 7;   6: dwell = 8;   7: dwell = 9;
            8: dwell = 10;  9: dwell = 11;  10: dwell = 12; 11: dwell = 15;
            12: dwell = 19; 13: dwell = 20; 14: dwell = 21; default: dwell = 41;
        endcase
    endfunction
    logic [1:0] c;
    int r;
    int seed = 5005;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b1;
        wave_choice = 2'd0;
        #1 rst_n = 1'b0;                      // asynchronous reset from the start
        step(2);
        rst_n = 1'b1;

        // ---- every waveform for several full periods ----
        step(65);                             // square from reset release: 0 x10, 20 x10, ...
        wait_val(5'd20, 30); step(4);         // mid-hold of the high level
        go(2'd1, 70);                         // sawtooth (from 20: wraps to 0) > 3 periods
        wait_val(5'd7, 30);
        go(2'd2, 135);                        // triangle from 7: down to 0, then 3+ periods

        // ---- switches at the peaks / at 0 / mid-ramp ----
        go(2'd1, 1); wait_val(5'd20, 30);     // sawtooth up to 20
        go(2'd2, 25);                         // triangle at 20: counts down
        wait_val(5'd0, 30);
        go(2'd1, 1);                          // at 0 (triangle bottom) -> sawtooth
        wait_val(5'd0, 30);
        go(2'd2, 25);                         // triangle selected at 0: counts up
        wait_val(5'd20, 30);
        go(2'd1, 4);                          // triangle peak -> sawtooth (wraps to 0)
        go(2'd2, 30);                         // triangle at 3: counts down first
        wait_val(5'd10, 40);                  // triangle rising at 10
        go(2'd1, 1); go(2'd2, 6);             // 1 clock of sawtooth, re-select triangle: down
        wait_val(5'd0, 40); step(3);          // triangle rising after bottom
        go(2'd1, 1); go(2'd2, 30);            // re-select triangle mid ramp: down
        wait_val(5'd0, 40);
        go(2'd0, 25);                         // square selected at 0: 0 for 10, 20 for 10...
        wait_val(5'd20, 30); step(2);
        go(2'd2, 3);                          // square high mid-hold -> triangle: 19,18,17
        go(2'd0, 35);                         // square at 17: hold 17, then 20, then 0
        wait_val(5'd0, 30); step(5);
        go(2'd2, 8);                          // square low mid-hold -> triangle: up
        go(2'd0, 5);                          // square mid value, short hold
        go(2'd1, 1);                          // 1 clock sawtooth
        go(2'd0, 23);                         // square re-selected: hold restarts
        go(2'd2, 1); go(2'd0, 12);            // 1 clock triangle, then square again
        go(2'd1, 1); go(2'd0, 1); go(2'd1, 1); go(2'd0, 9); go(2'd2, 2); go(2'd0, 10); go(2'd1, 3);
        go(2'd0, 11); go(2'd2, 1); go(2'd0, 30);
        wait_val(5'd0, 30); step(9);          // last clock of the low hold
        go(2'd1, 5);
        go(2'd0, 9); go(2'd2, 1); go(2'd1, 1); go(2'd2, 1); go(2'd1, 1); go(2'd2, 40);

        // ---- random switching ----
        repeat (260) begin
            r = $urandom_range(0, 9);
            if (r < 2)      wait_val(5'd20, 45);
            else if (r < 4) wait_val(5'd0, 45);
            else if (r < 5) wait_val(5'($urandom_range(1, 19)), 45);
            c = 2'($urandom_range(0, 2));
            sel(c);
            step(dwell($urandom_range(0, 15)));
        end

        // ---- asynchronous resets in the middle of each waveform ----
        go(2'd2, 1); wait_val(5'd13, 45);
        async_reset(2'd2, 2'd2, 2);           // triangle selected through reset: 1,2,3...
        step(50);
        go(2'd1, 1); wait_val(5'd15, 45);
        async_reset(2'd1, 2'd1, 3);           // sawtooth: first clock after reset shows 1
        step(30);
        go(2'd0, 1); wait_val(5'd20, 45); step(4);
        async_reset(2'd0, 2'd0, 2);           // square mid-hold: hold restarts at release
        step(45);
        go(2'd1, 1); wait_val(5'd9, 45);
        async_reset(2'd2, 2'd0, 2);           // selection changed during reset
        step(30);
        go(2'd2, 1); wait_val(5'd6, 45);
        async_reset(2'd0, 2'd1, 2);
        step(25);
        // short reset pulse that does not cover any clock edge
        go(2'd2, 1); wait_val(5'd11, 45);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        step(45);
        go(2'd0, 1); wait_val(5'd20, 45); step(6);
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;   // square counting restarts
        step(30);
        go(2'd1, 1); wait_val(5'd17, 45);
        @(posedge clk); #3 rst_n = 1'b0; #1 rst_n = 1'b1;
        step(25);

        // ---- more random switching after the resets ----
        repeat (120) begin
            r = $urandom_range(0, 9);
            if (r < 2)      wait_val(5'd20, 45);
            else if (r < 4) wait_val(5'd0, 45);
            else if (r < 5) wait_val(5'($urandom_range(1, 19)), 45);
            c = 2'($urandom_range(0, 2));
            sel(c);
            step(dwell($urandom_range(0, 15)));
        end
        #1 $finish;
    end

    final begin
        if (err_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", err_wave, errt_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
