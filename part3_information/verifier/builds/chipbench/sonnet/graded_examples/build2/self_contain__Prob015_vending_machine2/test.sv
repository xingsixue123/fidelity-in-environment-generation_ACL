`timescale 1ns/1ps
// Vending machine testbench. Inputs change 1ns after posedge (resets also at other offsets inside the cycle).
// Outputs compared at +4, +9 after every posedge and 0.2ns after every stimulus change (outputs are combinational in sel and
// asynchronously forced to 0 by rst low).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5,15,25,...

    reg rst, d1, d2, sel;
    wire o1r, o2r, o3r, o1d, o2d, o3d;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1r), .out2(o2r), .out3(o3r));
    TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(o1d), .out2(o2d), .out3(o3d));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            if (started) begin
                samples = samples + 1;
                if ({o1r, o2r, o3r} !== {o1d, o2d, o3d}) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("MISMATCH t=%0t tag=%0d rst=%b d1=%b d2=%b sel=%b ref=%b%b%b dut=%b%b%b", $time, tag, rst, d1, d2, sel,
                                 o1r, o2r, o3r, o1d, o2d, o3d);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        started <= 1;                          // comparisons begin after the first edge (rst low from time 0)
        #4 check(1);
        #5 check(2);
    end

    // ---- stimulus helpers: always called at posedge+1 and return at posedge+1 of the following cycle ----
    task automatic step(input a, input b, input s);
        begin
            d1 = a; d2 = b; sel = s;
            #0.2 check(3);
            @(posedge clk); #1;
        end
    endtask

    // asynchronous reset pulse inside a cycle that does not touch any clock edge: assert at +off, release dur later
    task automatic glitch(input real off, input real dur);
        begin
            #(off - 1.0) rst = 0; #0.2 check(4);
            #(dur) rst = 1; #0.2 check(5);
            @(posedge clk); #1;
        end
    endtask

    // reset held low over n clock edges (asserted at +off of this cycle, released at +1 after the n-th edge)
    task automatic hold_reset(input real off, input integer n);
        integer j;
        begin
            #(off - 1.0) rst = 0; #0.2 check(6);
            for (j = 0; j < n; j = j + 1) begin
                @(posedge clk); #1;
                d1 = $urandom; d2 = $urandom; sel = $urandom;     // inputs wiggle while in reset
                #0.2 check(7);
            end
            rst = 1; #0.2 check(8);
        end
    endtask

    integer i, j, s, k, a, b, c, ev, off, hold;
    reg [2:0] q;
    real  roff, rdur;

    initial begin
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        @(posedge clk); #1;
        step(1, 0, 0); step(0, 1, 1); step(1, 1, 0);    // inputs active while reset low: stay at 0
        rst = 1; #0.2 check(9);
        step(0, 0, 0);

        // ---- directed: every way to pay beverage 1 (1.5) / beverage 2 (2.5), exact and with overpay, both sel values ----
        for (s = 0; s < 2; s = s + 1) begin
            // exact 1.5 via d1 d1 d1 ; d1 d2 ; d2 d1 ; then idle
            step(1,0,s); step(1,0,s); step(1,0,s); step(0,0,s); step(0,0,s); step(0,0,s);
            step(1,0,s); step(0,1,s); step(0,0,s); step(0,0,s);
            step(0,1,s); step(1,0,s); step(0,0,s); step(0,0,s);
            // 2.0 via d2 d2 ; d2 d1 d1 ; then 2.5 and 3.0 via d1s
            step(0,1,s); step(0,1,s); step(0,0,s); step(0,0,s);
            step(0,1,s); step(1,0,s); step(1,0,s); step(0,0,s); step(0,0,s);
            step(1,0,s); step(1,0,s); step(1,0,s); step(1,0,s); step(1,0,s); step(1,0,s); step(1,0,s); step(0,0,s);
            step(0,1,s); step(0,1,s); step(0,1,s); step(0,1,s); step(0,1,s); step(0,0,s); step(0,0,s);
            // both coins every cycle (only d1 counts)
            step(1,1,s); step(1,1,s); step(1,1,s); step(1,1,s); step(1,1,s); step(1,1,s); step(1,1,s); step(0,0,s);
            // coin presented in the vend cycle is not counted, then continues
            step(1,0,s); step(1,0,s); step(1,0,s); step(0,1,s); step(0,1,s); step(0,1,s); step(0,0,s); step(0,0,s);
            // sel toggles while accumulating
            step(0,1,0); step(0,0,1); step(0,0,0); step(0,0,1); step(0,1,1); step(0,0,1); step(0,0,0); step(0,0,0);
        end
        // 1.0 then 0.5 with sel=1 (2.5 reached by 1.0+1.0+0.5 / 1.5+1.0 ...), 2.0+0.5, 1.5+1.0 with sel=1
        step(0,1,1); step(0,1,1); step(1,0,1); step(0,0,1); step(0,0,1); step(0,0,0);
        step(1,0,1); step(1,0,1); step(1,0,1); step(0,1,1); step(0,0,1); step(0,0,1); step(0,0,0);
        step(0,1,1); step(0,1,1); step(0,1,1); step(0,0,1); step(0,0,1); step(0,0,0);   // 3.0 with sel=1: out2+out3
        step(0,1,1); step(0,1,1); step(0,0,0); step(0,0,0); step(0,0,0);                // 2.0 with sel flipped -> out1+out3
        step(0,0,0); step(0,0,0);

        // ---- asynchronous reset: outputs and amount cleared at once, with and without clock edges inside ----
        // vend output active, reset in mid cycle
        step(1,0,0); step(1,0,0); step(1,0,0);                                   // amount 1.5 -> out1=1 now
        glitch(3.0, 1.0); step(0,0,0); step(0,0,0);                              // glitch: cleared, no vend afterwards
        step(1,0,0); step(1,0,0); step(1,0,0);
        #3 rst = 0; #0.2 check(10); #3 rst = 1; #0.2 check(11); @(posedge clk); #1;
        step(0,0,0); step(0,0,0);
        // partial amount, glitch reset (no edge), then check that the amount really restarted from zero
        step(0,1,1); step(0,1,1);                                                // 2.0, sel=1 (not yet vending)
        glitch(5.5, 1.5); step(0,0,0); step(0,0,0); step(0,0,0);                // after reset sel=0 must not vend
        step(0,1,1); step(0,1,1); step(0,1,1);                                   // 3.0 sel=1 -> out2,out3 now
        glitch(2.0, 2.0); step(0,0,1); step(0,0,1);
        step(0,1,1); step(0,1,1); step(1,0,1);                                   // 2.5 -> out2
        hold_reset(2.0, 1); step(0,0,1); step(0,0,1);                            // asserted across one edge
        step(0,1,0); step(0,0,0); step(0,0,0);                                   // 1.0 + nothing
        hold_reset(6.0, 2); step(0,0,0); step(0,0,0);
        // reset held over an edge while d1 = 1: amount stays 0
        d1 = 1; d2 = 0; sel = 0; rst = 0; #0.2 check(12);
        @(posedge clk); #1; @(posedge clk); #1; rst = 1; #0.2 check(13); d1 = 0;
        step(0,0,0); step(0,0,0);
        // reset released in mid-cycle with d1 high: counted at the next edge
        d1 = 1; sel = 0; rst = 0; #0.2 check(14); @(posedge clk); #1;
        #4.0 rst = 1; #0.2 check(15); @(posedge clk); #1; d1 = 0; step(0,0,0); step(1,0,0); step(0,0,0); step(0,0,0); step(0,0,0);

        // ---- exhaustive: all sequences of 5 cycles ({sel,d2,d1} per cycle) after an asynchronous reset glitch ----
        for (s = 0; s < 32768; s = s + 1) begin
            step(0, 0, s[14]);
            glitch(5.5 + (s % 3), 1.0);               // zero the amount (between edges, d1=d2=0 at the next edge)
            for (k = 0; k < 5; k = k + 1) begin
                q = s >> (3 * k);
                step(q[0], q[1], q[2]);
            end
        end
        step(0,0,0);

        // ---- constrained random: various input densities, random resets (glitch / spanning edges / released mid-cycle) ----
        for (i = 0; i < 32000; i = i + 1) begin
            case ((i / 5000) % 8)
                0: begin d1 = ($urandom % 2); d2 = ($urandom % 2); sel = ($urandom % 2); end
                1: begin d1 = ($urandom % 4) == 0; d2 = ($urandom % 4) == 0; sel = ($urandom % 2); end
                2: begin d1 = ($urandom % 4) != 0; d2 = ($urandom % 8) == 0; sel = ($urandom % 3) == 0; end
                3: begin d1 = ($urandom % 8) == 0; d2 = ($urandom % 3) == 0; sel = ($urandom % 5) != 0; end
                4: begin d1 = ($urandom % 3) == 0; d2 = ($urandom % 3) == 0; if (($urandom % 8) == 0) sel = ~sel; end
                5: begin d1 = ($urandom % 2); d2 = ($urandom % 2); if (($urandom % 16) == 0) sel = ~sel; end
                6: begin d1 = ($urandom % 6) == 0; d2 = 0; sel = ($urandom % 2); end
                default: begin d1 = 0; d2 = ($urandom % 3) == 0; sel = ($urandom % 2); end
            endcase
            #0.2 check(20);
            ev = $urandom % 40;
            if (ev == 0) begin                              // glitch reset between edges
                roff = 1.0 + ($urandom % 40) / 10.0;        // asserted 1.0..4.9 ns after the input change
                rdur = 0.5 + ($urandom % 15) / 10.0;        // released 0.5..1.9 ns later (>=1ns before the next edge)
                #(roff) rst = 0; #0.2 check(21);
                #(rdur) rst = 1; #0.2 check(22);
                @(posedge clk); #1;
            end else if (ev == 1) begin                     // reset held across 1..3 edges, released just after an edge
                hold_reset(1.5 + ($urandom % 70) / 10.0, 1 + ($urandom % 3));
                @(posedge clk); #1;
            end else if (ev == 2) begin                     // reset asserted at +1, released mid-cycle in the next cycle
                rst = 0; #0.2 check(23);
                @(posedge clk); #1;
                #(1.0 + ($urandom % 50) / 10.0) rst = 1; #0.2 check(24);
                @(posedge clk); #1;
            end else begin
                @(posedge clk); #1;
            end
        end
        rst = 1; step(0,0,0); step(0,0,0);
        // ---- final: normal vend after all the resets ----
        step(1,0,0); step(0,1,0); step(0,0,0); step(0,0,0);
        step(0,1,1); step(0,1,1); step(1,0,1); step(0,0,1); step(0,0,1);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
