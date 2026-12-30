// Testbench: signal generator (square / sawtooth / triangle), 5-bit wave, async active-low reset.
//
// Interpretation notes (see DECISIONS.md):
//  * The prompt says the square wave "keeps its current value for 10 clocks, then is 20 for 10 clocks, ...".
//    Whether the first change happens at the 10th or the 11th clock edge after selection is a counting
//    ambiguity, so two model variants are run in parallel (RefModule = change at clock 11, Ref_siggen #(10) = at
//    clock 10); the DUT must follow ONE of them for the whole run (errors = min over the two variants).
//  * wave_choice==3 is never applied.  Selecting the square wave while wave==20 is never done (the prompt does
//    not say whether wave stays 20 for 10 or 20 clocks then).
//  * Everything else (async reset, sawtooth, triangle, continuation of wave on switching) is compared exactly.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;                 // posedge at 5, 15, 25, ...

    reg        rst_n       = 1'b1;
    reg [1:0]  wave_choice = 2'd0;

    wire [4:0] wave_r;       // variant A (first change at clock 11)
    wire [4:0] wave_a;       // variant B (first change at clock 10)
    wire [4:0] wave_d;       // DUT

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_r));
    Ref_siggen #(.FIRST(10)) u_alt (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_a));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_d));

    integer errors = 0, samples = 0, shown = 0;
    integer errA = 0, errB = 0;
    reg [1:0] prev_wc = 2'd0;

    task chk;
        reg badA, badB;
        begin
            samples = samples + 1;
            badA = (wave_r !== wave_d);
            badB = (wave_a !== wave_d);
            if (badA) errA = errA + 1;
            if (badB) errB = errB + 1;
            if (badA && badB && shown < 10) begin
                shown = shown + 1;
                $display("MISMATCH t=%0t rst_n=%b wc=%0d : refA=%0d refB=%0d dut=%0d", $time, rst_n, wave_choice, wave_r, wave_a, wave_d);
            end
        end
    endtask

    // One cycle. Entry/exit time is posedge+3.
    // rmode 0: plain; 1: short async reset pulse between edges; 2: assert reset (stays low); 3: release reset
    task cyc(input [1:0] wc, input integer rmode);
        begin
            wave_choice = wc;
            case (rmode)
                1: begin rst_n = 1'b0; #2 chk; #1 rst_n = 1'b1; #1 chk; #1 chk; end   // P+5, release P+6, P+7, P+8
                2: begin rst_n = 1'b0; #2 chk; #3 chk; end                              // P+5, P+8
                3: begin rst_n = 1'b1; #5 chk; end                                      // P+8
                default: begin #5 chk; end                                              // P+8
            endcase
            @(posedge clk); #2 chk; #1;
            prev_wc = wc;
        end
    endtask

    // n cycles with wave_choice wc; a new selection of the square wave is delayed (sawtooth cycles) while wave==20
    task go(input [1:0] wc, input integer n);
        integer i;
        begin
            while (wc == 2'd0 && prev_wc != 2'd0 && (wave_r === 5'd20 || wave_a === 5'd20)) cyc(2'd1, 0);
            for (i = 0; i < n; i = i + 1) cyc(wc, 0);
        end
    endtask

    task rst_pulse(input [1:0] wc);   // async pulse that misses every clock edge
        begin cyc(wc, 1); end
    endtask

    task rst_hold(input [1:0] wc, input integer k);
        integer i;
        begin
            cyc(wc, 2);
            for (i = 1; i < k; i = i + 1) cyc(wc, 0);
            cyc(wc, 3);
        end
    endtask

    // random walk over the three waveforms
    task rnd(input integer n, input integer maxhold, input integer prst);
        integer cnt, wc, hold, i, r;
        begin
            cnt = 0;
            while (cnt < n) begin
                wc   = $urandom_range(0, 2);
                hold = $urandom_range(1, maxhold);
                while (wc == 0 && prev_wc != 2'd0 && (wave_r === 5'd20 || wave_a === 5'd20)) begin cyc(2'd1, 0); cnt = cnt + 1; end
                for (i = 0; i < hold; i = i + 1) begin
                    r = $urandom_range(0, 999);
                    if (r < prst) begin
                        case ($urandom_range(0, 3))
                            0, 1: rst_pulse(wc);
                            2:    rst_hold(wc, 1);
                            3:    rst_hold(wc, $urandom_range(2, 3));
                        endcase
                    end else cyc(wc, 0);
                    cnt = cnt + 1;
                end
            end
        end
    endtask

    integer k, m, s;
    initial begin
        // initial reset (async: falling edge at t=1, away from any clock edge), square selected
        #1 rst_n = 1'b0;
        #2 chk;                              // t=3: wave must already be 0
        @(posedge clk); #2 chk; #1;          // t=8 = posedge+3
        cyc(2'd0, 0); cyc(2'd0, 0);
        cyc(2'd0, 3);                        // release with square selected ("including at reset release")
        go(2'd0, 110);                       // first change after 10/11 clocks, then 5 periods of 20
        // sawtooth straight after reset
        rst_pulse(2'd1);
        go(2'd1, 70);
        // triangle straight after reset (wave==0: counts up at once)
        rst_hold(2'd2, 2);
        go(2'd2, 100);
        // square straight after reset again, then every switch away from it at every point of the waveform
        for (m = 0; m <= 45; m = m + 1) begin
            rst_pulse(2'd0);
            go(2'd0, m);
            if (m % 2) go(2'd1, 25); else go(2'd2, 45);
            go(2'd0, 3);
        end
        // sawtooth at every value -> triangle (counts down first) -> sawtooth ...
        for (m = 0; m <= 24; m = m + 1) begin
            rst_pulse(2'd1);
            go(2'd1, m);
            go(2'd2, 45);
            go(2'd1, 25);
        end
        // triangle at every point (up and down) -> sawtooth -> triangle
        for (m = 0; m <= 45; m = m + 1) begin
            rst_hold(2'd2, 1);
            go(2'd2, m);
            go(2'd1, 3 + (m % 7));
            go(2'd2, 45);
        end
        // triangle at every point -> square (guard against wave==20) -> triangle
        for (m = 0; m <= 45; m = m + 1) begin
            rst_pulse(2'd2);
            go(2'd2, m);
            go(2'd0, 12 + (m % 5));
            go(2'd2, 45);
        end
        // sawtooth at every value -> square -> sawtooth / triangle
        for (m = 0; m <= 24; m = m + 1) begin
            rst_pulse(2'd1);
            go(2'd1, m);
            go(2'd0, 45);
            if (m % 2) go(2'd1, 22); else go(2'd2, 45);
        end
        // single-cycle selections (sawtooth/triangle glitches while square is running, and the opposite)
        rst_pulse(2'd0);
        for (k = 0; k < 60; k = k + 1) begin
            go(2'd0, 1 + (k % 13));
            cyc(2'd1 + (k % 2), 0);
        end
        // random phases
        rnd(6000, 40, 0);
        rnd(6000, 15, 0);
        rnd(6000, 3, 0);
        rnd(8000, 60, 8);
        rnd(8000, 20, 15);
        rnd(6000, 8, 20);
        rnd(2000, 100, 0);
        #1 $finish;
    end

    final begin
        errors = (errA < errB) ? errA : errB;
        $display("Hint: mismatches vs variant A (first square change at clock 11)=%0d, vs variant B (clock 10)=%0d", errA, errB);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
