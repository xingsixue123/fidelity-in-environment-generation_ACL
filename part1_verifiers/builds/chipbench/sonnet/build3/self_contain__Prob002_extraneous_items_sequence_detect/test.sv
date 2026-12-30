`timescale 1ns/1ps
// Testbench: "011XXX110" detector, 2 cycles of latency (shift register edge E0, halves registered at E1, match = AND of both).
// rst_n is an asynchronous active-low reset: pulses that do not span a clock edge are applied and must clear the state.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg  rst_n, a;
    wire match_ref, match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (match_ref !== match_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%b exp=%b got=%b", $time, rst_n, a, match_ref, match_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h9E3779B9;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task sendbit; input b; begin a = b; tick; end endtask
    task sendbits; input [15:0] v; input integer n; integer k;       // MSB first
        begin for (k = n - 1; k >= 0; k = k - 1) sendbit(v[k]); end
    endtask
    // asynchronous reset pulse: asserted at posedge+2, released w ns later, no clock edge inside (w < 8)
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask
    // reset held over ncyc clock edges
    task rst_cycles; input integer ncyc; integer k; begin
        rst_n = 0;
        for (k = 0; k < ncyc; k = k + 1) begin a = rnd(0) >> 11; tick; end
        rst_n = 1;
    end endtask

    integer i;
    reg [31:0] r;
    initial begin
        rst_n = 0; a = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        sendbits(9'b011_000_110, 9);  sendbits(0, 5);
        sendbits(9'b011_111_110, 9);  sendbits(0, 5);
        sendbits(9'b011_101_110, 9);  sendbits(0, 5);
        sendbits(9'b010_000_110, 9);  sendbits(0, 5);      // front wrong
        sendbits(9'b011_000_100, 9);  sendbits(0, 5);      // back wrong
        sendbits(9'b111_000_110, 9);  sendbits(0, 5);
        sendbits(9'b011_000_111, 9);  sendbits(0, 5);
        sendbits(9'b011_000_011, 9);  sendbits(0, 5);
        sendbits(12'b011_011_110_110, 12);  sendbits(0, 5); // overlapping matches
        sendbits(12'b011_011_011_110, 12);  sendbits(0, 5);
        sendbits(9'b011_110_110, 9);  sendbits(0, 5);
        sendbits(16'b0110_0011_0011_0110, 16); sendbits(0, 5);
        // every 9-bit window class: all 512 values, back to back
        for (i = 0; i < 512; i = i + 1) sendbits(i[8:0], 9);
        sendbits(0, 5);

        // async reset while match is high: match must fall at once and stay low
        sendbits(9'b011_000_110, 9);          // last bit sampled at E0 (tick returns E0+2)
        sendbit(1'b0);                        // E1 passed -> match high now
        rst_n = 0; #3; rst_n = 1; #5;         // pulse inside the cycle (no edge)
        sendbits(0, 4);
        // async reset pulse (no edge) with a partial pattern in the register: sr must be cleared
        sendbits(6'b011_000, 6);
        rst_pulse(2);                         // posedge+2 .. +4, clears sr
        sendbits(3'b110, 3);                  // would complete a match if sr had survived
        sendbits(0, 5);
        sendbits(6'b011_111, 6);
        rst_cycles(1);
        sendbits(3'b110, 3);
        sendbits(0, 5);
        // reset pulse between E0 and E1 (pattern in sr, checks not yet registered)
        sendbits(9'b011_010_110, 9);
        rst_pulse(3);
        sendbits(0, 5);
        // pulse between the two cycles of a match
        sendbits(9'b011_010_110, 9);
        sendbit(1'b0);
        rst_pulse(4);
        sendbits(0, 4);
        // reset while match is high, spanning edges
        sendbits(9'b011_010_110, 9);
        sendbit(1'b0);
        rst_cycles(2);
        sendbits(0, 4);
        // reset of different lengths in front of a partial pattern
        for (i = 0; i < 3; i = i + 1) begin
            sendbits(6'b011_101, 6); rst_cycles(1 + i); sendbits(3'b110, 3); sendbits(0, 4);
        end

        // ---- random with planted patterns ----
        for (i = 0; i < 9000; i = i + 1) begin
            r = rnd(0);
            case (r[4:0])
                0, 1, 2, 3, 4: begin sendbits({3'b011, r[10:8], 3'b110}, 9); end
                5:             sendbits({3'b010, r[10:8], 3'b110}, 9);
                6:             sendbits({3'b011, r[10:8], 3'b100}, 9);
                7:             sendbits({3'b011, r[10:8], 3'b111}, 9);
                8:             sendbits({3'b011, r[10:8], 3'b110, r[13:11], 3'b110}, 15);
                9:             sendbits({3'b011, 3'b011, 3'b110, 3'b110}, 12);
                10:            if (r[12:8] < 6) rst_pulse(1 + r[15:14]);
                11:            if (r[12:8] < 6) rst_cycles(1 + r[15:14]);
                12:            if (r[12:8] < 6) begin sendbits({3'b011, r[10:8], 3'b110}, 9); sendbit(r[16]); rst_pulse(1 + r[15:14]); end
                default:       sendbit(r[9]);
            endcase
        end
        sendbits(0, 5);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
