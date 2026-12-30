`timescale 1 ps/1 ps
`default_nettype wire

// Clock: posedges at 5,15,25,... negedges at 10,20,...; samples at 4,9,14,... (1 unit before every edge).
// wave_choice changes between a falling edge and the following sample (never on a rising edge);
// the value of wave visible at that moment is the "current value" the newly selected waveform
// continues from at the next rising edge. Reset is toggled only at "safe" times (1..3 units after an
// edge), so every assertion is followed by a sample before the next clock edge (async check).
module tb_stim (
    input                  clk,
    input        [4:0]     wref,        // reference wave (used only to steer directed switches)
    output logic           rst_n,
    output logic [1:0]     wave_choice
);
    // advance to a time 1..3 units after a clock edge (never on an edge or a sample instant)
    task automatic wait_safe();
        while (($time % 5) < 1 || ($time % 5) > 3) #1;
    endtask

    task automatic rst_pulse(input int pre, input int len);
        #(pre); wait_safe(); rst_n = 1'b0;
        #(len); wait_safe(); rst_n = 1'b1;
    endtask

    // switch to waveform c shortly after the next falling edge and stay for n rising edges.
    // Selecting the square wave while wave==20 is not checked (spec ambiguous: "keeps its current value
    // for 10 clocks, then is 20" vs "alternate"), so the square wave is never selected while wave is 20.
    task automatic sel(input logic [1:0] c, input int n);
        logic [1:0] cc;
        @(negedge clk);
        #($urandom_range(0, 3));
        cc = c;
        if (cc == 2'd0 && wave_choice != 2'd0 && wref == 5'd20) cc = 2'd1;
        wave_choice = cc;
        repeat (n) @(posedge clk);
    endtask

    // run until the reference shows value v (checked at a falling edge), then switch to c for n clocks
    task automatic sel_at(input logic [4:0] v, input logic [1:0] c, input int n);
        int k;
        k = 0;
        @(negedge clk);
        while (wref !== v && k < 200) begin @(negedge clk); k++; end
        wave_choice = (c == 2'd0 && wave_choice != 2'd0 && wref == 5'd20) ? 2'd1 : c;
        repeat (n) @(posedge clk);
    endtask

    int i, k, len, c, s, d;
    initial begin
        rst_n = 1'b1;               // before the first reset the output is don't care
        wave_choice = 2'd0;
        #2  rst_n = 1'b0;           // asynchronous reset between edges
        #20 rst_n = 1'b1;           // released mid-phase (t=22), square wave selected
        repeat (67) @(posedge clk); // square from reset: hold 0 x10, 20 x10, 0 x10, ...

        // sawtooth from the current value, several wraps
        sel(2'd1, 50);
        // triangle selected at various points of the sawtooth
        sel_at(5'd10, 2'd2, 3);     // counts down from 10
        sel(2'd1, 4);               // sawtooth continues from current value
        sel_at(5'd20, 2'd2, 30);    // triangle at 20: 19, 18, ..., 0, 1, ...
        sel_at(5'd15, 2'd1, 3);     // triangle (rising) -> sawtooth
        sel(2'd2, 25);              // back to triangle: must count DOWN first
        sel_at(5'd0, 2'd1, 2);
        sel_at(5'd0, 2'd2, 25);     // triangle selected at 0: counts up straight away
        sel_at(5'd19, 2'd1, 1);     // 19 -> 20 via sawtooth
        sel(2'd2, 4);               // triangle at 20
        sel_at(5'd1, 2'd2, 1);
        sel(2'd1, 2);               // sawtooth
        sel(2'd2, 6);               // triangle down to 0 and back up
        sel(2'd2, 110);             // long triangle run (several periods)
        // square selected at various values (holds current value 10 clocks)
        sel_at(5'd7, 2'd0, 45);
        sel(2'd2, 5);               // leave square during the "0" phase / "20" phase
        sel(2'd0, 12);
        sel(2'd1, 1);
        sel(2'd0, 3);               // re-selection restarts the hold
        sel(2'd2, 1);
        sel(2'd0, 33);
        sel(2'd1, 7);
        sel(2'd0, 9);
        sel(2'd0, 1);               // (no change)
        sel(2'd2, 2);
        sel(2'd0, 25);
        sel(2'd1, 21);
        sel_at(5'd0, 2'd0, 22);     // square selected at 0
        sel(2'd2, 3);               // square -> triangle while 20 (count down)
        sel_at(5'd12, 2'd0, 15);
        sel(2'd1, 1);
        sel(2'd0, 120);             // long square run
        sel(2'd1, 90);              // long sawtooth run

        // asynchronous reset in the middle of operation, with every waveform selected at release
        sel(2'd1, 7);
        rst_pulse(2, 3);            // released before the next rising edge; first clock shows 1
        repeat (25) @(posedge clk);
        sel(2'd2, 9);
        rst_pulse(7, 22);           // reset held across several edges with triangle selected
        repeat (30) @(posedge clk);
        sel(2'd0, 14);
        rst_pulse(4, 3);            // reset during the square wave: hold phase restarts
        repeat (35) @(posedge clk);
        sel(2'd1, 5);
        #3 rst_n = 1'b0;
        @(negedge clk) wave_choice = 2'd0;      // choice changed while in reset
        repeat (2) @(posedge clk);
        @(negedge clk) wave_choice = 2'd2;
        #2 rst_n = 1'b1;
        repeat (30) @(posedge clk);
        @(negedge clk) #1 rst_n = 1'b0;
        wave_choice = 2'd1;
        #2 rst_n = 1'b0;
        repeat (3) @(posedge clk);
        #6 wave_choice = 2'd0;
        rst_n = 1'b1;
        repeat (40) @(posedge clk);

        // systematic sweep: switch from every waveform to every other one at many different points
        for (s = 0; s < 3; s++)
            for (d = 0; d < 3; d++)
                if (s != d) begin
                    rst_pulse(2, 3);
                    for (k = 1; k <= 45; k++) begin
                        sel(s, k);
                        sel(d, 1 + (k * 7) % 25);
                    end
                end

        // fast switching (every clock)
        for (i = 0; i < 120; i++) sel(i % 3, 1);
        for (i = 0; i < 120; i++) sel((i + 1) % 3, 1 + (i % 2));
        for (i = 0; i < 200; i++) sel($urandom_range(0, 2), 1);

        // random segments with occasional asynchronous resets
        for (i = 0; i < 400; i++) begin
            c = $urandom_range(0, 2);
            case ($urandom_range(0, 3))
                0: len = $urandom_range(1, 3);
                1: len = $urandom_range(4, 12);
                2: len = $urandom_range(13, 30);
                default: len = $urandom_range(31, 70);
            endcase
            sel(c, len);
            if ($urandom_range(0, 30) == 0) rst_pulse($urandom_range(1, 3), $urandom_range(1, 25));
        end

        // wave_choice = 3 is not defined by the spec: output don't care until the next reset
        sel(2'd3, 6);
        sel(2'd1, 4);
        rst_pulse(2, 15);
        repeat (30) @(posedge clk);
        sel(2'd0, 30);
        sel(2'd2, 30);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_wave = 0, errortime_wave = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic       rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref, wave_dut;

    tb_stim stim1 (.clk(clk), .wref(wave_ref), .rst_n(rst_n), .wave_choice(wave_choice));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref)) begin
                if (errors_wave == 0) errortime_wave = $time;
                errors_wave++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errors_wave, errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
