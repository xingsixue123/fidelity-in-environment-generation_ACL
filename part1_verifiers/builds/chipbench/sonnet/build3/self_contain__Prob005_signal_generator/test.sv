`timescale 1ns/1ps
// Testbench: square / sawtooth / triangle generator (wave 0..20), async active-low reset.
// Corner choices (see DECISIONS.md): wave_choice is only ever 0,1,2; square is only selected while wave==0
// (what a square wave does when entered with another value is ambiguous); every other selection (also
// mid-ramp triangle<->sawtooth, triangle direction after re-selection) is checked cycle exactly.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg        rst_n;
    reg  [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (wave_ref !== wave_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b choice=%0d exp=%0d got=%0d", $time, rst_n, wave_choice, wave_ref, wave_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h7F4A7C15;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task run; input integer n; integer k; begin for (k = 0; k < n; k = k + 1) tick; end endtask
    // select a waveform; square only entered when wave is 0 (waits in the current mode until then)
    task select; input [1:0] c; integer guard; begin
        if (c == 2'd0 && wave_choice != 2'd0) begin
            guard = 0;
            while (wave_ref !== 5'd0 && guard < 100) begin tick; guard = guard + 1; end
        end
        wave_choice = c;
    end endtask
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask   // async; total 7ns so it ends before the next clock edge
    task rst_cycles; input integer ncyc; begin rst_n = 0; run(ncyc); rst_n = 1; end endtask

    integer i, n;
    reg [31:0] r;
    initial begin
        rst_n = 0; wave_choice = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        run(65);                                 // square from reset release
        select(1); run(50);                      // sawtooth (from 0 or 20)
        select(2); run(100);                     // triangle from whatever value the sawtooth had
        select(1); run(30);
        select(2); run(33);
        select(1); run(7);                       // triangle mid-ramp -> sawtooth continues from current value
        select(2); run(60);                      // sawtooth value -> triangle first counts down
        select(0); run(47);                      // square entered at 0
        select(2); run(70);                      // triangle from 0 or 20
        select(0); run(25);
        select(1); run(50);
        select(0); run(25);
        select(2); run(1);                       // triangle for a single clock, then back
        select(1); run(3); select(2); run(45); select(1); run(3); select(2); run(45);
        // re-selection of the triangle must restart downwards even if it was counting up when deselected
        for (i = 0; i < 25; i = i + 1) begin
            select(2); run(5 + i % 7); select(1); run(1 + i % 4); select(2); run(30);
        end
        // reset in each mode (async pulse in the middle of the cycle, then a reset spanning edges)
        for (i = 0; i < 3; i = i + 1) begin
            select(i == 0 ? 2'd1 : (i == 1 ? 2'd2 : 2'd1)); run(7 + i * 3);
            rst_pulse(2); run(10);
            select(i == 0 ? 2'd2 : 2'd1); run(7 + i * 5);
            rst_cycles(1); run(10);
            rst_n = 0; #1; rst_n = 1; run(3);
        end
        // reset while square counts, then square from reset again (hold must restart)
        select(0); run(5); rst_pulse(3); run(30);
        run(3); rst_cycles(2); run(30);
        select(1); run(4); select(0); run(14); rst_pulse(1); run(25);
        // reset released at the edge-adjacent offsets
        for (i = 1; i < 8; i = i + 1) begin
            select(1); run(9); rst_n = 0; #(i); rst_n = 1; run(1 + i % 3);
        end

        // ---- random ----
        for (i = 0; i < 900; i = i + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1, 2, 3, 4: begin select(1); n = 1 + r[10:8] * 4; end
                5, 6, 7, 8, 9: begin select(2); n = 1 + r[11:8] * 3; end
                10, 11, 12:    begin select(0); n = 5 + r[12:8]; end
                13:            begin if (r[15:12] < 8) rst_pulse(1 + r[18:16] % 7); n = 3; end
                14:            begin if (r[15:12] < 8) rst_cycles(1 + r[17:16] % 3); n = 3; end
                default:       begin n = 1; end
            endcase
            run(n);
        end
        run(30);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
