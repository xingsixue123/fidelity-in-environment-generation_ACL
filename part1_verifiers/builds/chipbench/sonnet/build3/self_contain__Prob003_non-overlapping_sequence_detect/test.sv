`timescale 1ns/1ps
// Testbench: non-overlapping 6-bit-group detector for 011100 (Moore outputs: match / not_match pulse after the 6th bit).
// rst_n is an asynchronous active-low reset (also gates both outputs combinationally).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg  rst_n, data;
    wire match_ref, match_dut, nm_ref, nm_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(nm_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(nm_dut));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({match_ref, nm_ref} !== {match_dut, nm_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b data=%b exp(match,not_match)=%b%b got=%b%b",
                                 $time, rst_n, data, match_ref, nm_ref, match_dut, nm_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'hC0FFEE11;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task sendbit; input b; begin data = b; tick; end endtask
    task sendbits; input [15:0] v; input integer n; integer k;       // MSB first
        begin for (k = n - 1; k >= 0; k = k - 1) sendbit(v[k]); end
    endtask
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask   // no clock edge inside
    task rst_cycles; input integer ncyc; integer k; begin
        rst_n = 0;
        for (k = 0; k < ncyc; k = k + 1) begin data = rnd(0) >> 11; tick; end
        rst_n = 1;
    end endtask

    integer i, j;
    reg [31:0] r;
    initial begin
        rst_n = 0; data = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        sendbits(6'b011100, 6);                    // match
        sendbits(6'b011100, 6);                    // match again (back to back)
        sendbits(6'b011101, 6);                    // no match
        sendbits(6'b111100, 6);                    // first bit wrong -> still exactly one not_match pulse
        sendbits(6'b000000, 6);
        sendbits(6'b011100, 6);
        sendbits(6'b001110, 6);                    // would match if sliding window were used with 0 prefix
        sendbits(7'b1011100, 7);                   // misaligned occurrence: group is 101110, then 0.. next group
        sendbits(6'b000000, 6);
        sendbits(8'b0011100_0, 8);
        // all 64 groups, in order, back to back (each followed by another full group)
        for (i = 0; i < 64; i = i + 1) sendbits(i[5:0], 6);
        // all 64 groups, in reverse order, each preceded by a matching group
        for (i = 63; i >= 0; i = i - 1) begin sendbits(6'b011100, 6); sendbits(i[5:0], 6); end
        // all groups with idle (reset) between them
        for (i = 0; i < 64; i = i + 1) begin
            sendbits(i[5:0], 6);
            rst_pulse(1);                          // glitch reset between groups (no clock edge)
        end
        // after reset a new group starts immediately
        sendbits(6'b011, 3); rst_pulse(2); sendbits(6'b011100, 6); sendbits(6'b0, 6);
        sendbits(6'b01110, 5); rst_cycles(1); sendbits(6'b011100, 6);
        sendbits(6'b011100, 5); rst_cycles(2); sendbits(6'b011100, 6);
        // reset while the match / not_match state is displayed
        sendbits(6'b011100, 6); rst_pulse(2); sendbits(6'b011100, 6);
        sendbits(6'b011100, 6); rst_pulse(1); sendbits(6'b111111, 6);
        sendbits(6'b011101, 6); rst_pulse(3); sendbits(6'b011100, 6);
        sendbits(6'b011101, 6); rst_cycles(1); sendbits(6'b011100, 6);
        sendbits(6'b011100, 6); rst_cycles(3); sendbits(6'b011100, 6);
        // reset in the middle of each group position
        for (j = 1; j < 6; j = j + 1) begin
            sendbits(6'b011100 >> (6 - j), j); rst_pulse(2); sendbits(6'b011100, 6);
            sendbits(6'b011100 >> (6 - j), j); rst_cycles(1); sendbits(6'b011100, 6);
            sendbits(6'b111111 >> (6 - j), j); rst_pulse(3); sendbits(6'b011100, 6);
        end

        // ---- random: mixture of whole groups and bit noise ----
        for (i = 0; i < 6000; i = i + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1, 2, 3: sendbits(6'b011100, 6);
                4, 5:       sendbits(6'b011100 ^ (6'b1 << (r[10:8] % 6)), 6);    // one bit flipped
                6:          sendbit(r[12]);                                       // shifts alignment of the stream
                7:          if (r[15:12] < 4) rst_pulse(1 + r[17:16]);
                8:          if (r[15:12] < 4) rst_cycles(1 + r[17:16]);
                9:          if (r[15:12] < 4) begin sendbits(6'b011100 >> (r[10:8] % 6), 1 + r[10:8] % 6); rst_pulse(2); end
                default:    sendbits(r[21:16], 6);
            endcase
        end
        sendbits(6'b0, 7);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
