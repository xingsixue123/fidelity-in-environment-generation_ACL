`timescale 1ns/1ps
// Testbench: 8-bit shift-register sequence detector, match registered one cycle after a_tem == 8'b01110001.
// Reset type (sync/async) is not stated precisely -> reset is always held across >=1 clock edge and the
// comparison is masked from its assertion until the first clock edge inside reset.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg  rst_n, a;
    wire match_ref, match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    integer errors = 0, samples = 0;
    reg chk = 0, mask = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if (match_ref !== match_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%b exp=%b got=%b", $time, rst_n, a, match_ref, match_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h2545F491;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task sendbit; input b; begin a = b; tick; end endtask
    task sendbits; input [15:0] v; input integer n; integer k;       // MSB first
        begin for (k = n - 1; k >= 0; k = k - 1) sendbit(v[k]); end
    endtask
    task do_reset; input integer ncyc; integer k; begin
        rst_n = 0; mask = 1;
        @(posedge clk); #1; mask = 0; #1;                           // first edge inside reset has passed
        for (k = 1; k < ncyc; k = k + 1) begin a = rnd(0) >> 9; tick; end
        rst_n = 1;
    end endtask

    integer i;
    reg [31:0] r;
    initial begin
        rst_n = 0; a = 0;
        #7; chk = 1;                       // first posedge (t=5) was in reset
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        sendbits(16'b0111_0001, 8);                      // match 2 edges after the last bit
        sendbits(16'b0000_0000, 6);
        sendbits(16'b0111_0001, 8);
        sendbits(16'b0111_0001_0111_0001, 16);           // back to back
        sendbits(16'b1111_0001, 8);                      // MSB wrong
        sendbits(16'b0111_0000, 8);                      // LSB wrong
        sendbits(16'b0110_0001, 8);
        sendbits(16'b0011_1000_1, 9);                    // pattern shifted inside longer run
        sendbits(16'b1000_1110, 8);                      // bit-reversed pattern must not match
        sendbits(16'b0, 4);
        // all 256 aligned byte values, MSB first
        for (i = 0; i < 256; i = i + 1) sendbits(i[7:0], 8);
        // reset while a_tem holds the pattern but match is still 0 (edge E0 passed)
        sendbits(16'b0111_0001, 8);
        do_reset(1);
        sendbits(16'b0, 3);
        // reset while match is 1
        sendbits(16'b0111_0001, 8);
        sendbit(1'b0);                                   // now match==1 in the reference
        do_reset(1);
        sendbits(16'b0, 3);
        // reset must clear the shift register: old tail ...1, then 1110001 -> a zero was supplied by reset => match
        sendbits(16'b0101_1, 5);
        do_reset(2);
        sendbits(16'b111_0001, 7);
        sendbits(16'b0, 3);
        // reset must clear the shift register: old tail 0111, reset, 0001 must not match
        sendbits(16'b0111, 4);
        do_reset(1);
        sendbits(16'b0001, 4);
        sendbits(16'b0, 3);
        // pattern split by a reset of various lengths
        for (i = 1; i <= 4; i = i + 1) begin
            sendbits(16'b0111, 4);
            do_reset(i);
            sendbits(16'b1110001, 7);
            sendbits(16'b00, 2);
        end

        // ---- random with planted patterns ----
        for (i = 0; i < 9000; i = i + 1) begin
            r = rnd(0);
            case (r[4:0])
                0, 1, 2, 3:  sendbits(16'b0111_0001, 8);
                4:           sendbits(16'b0111_0000, 8);
                5:           sendbits(16'b1111_0001, 8);
                6:           sendbits(16'b0111_0011, 8);
                7:           sendbits(16'b0011_1000_1, 9);
                8:           sendbits(16'b0110_0001, 8);
                9:           sendbits(16'b0111_0001_0111_0001, 16);
                10:          if (r[12:8] == 0) do_reset(1 + r[14:13]);
                11:          if (r[12:8] == 0) begin sendbits(16'b0111_0001, 8); sendbit(1'b0); do_reset(1); end
                default:     sendbit(r[9]);
            endcase
        end
        sendbits(16'b0, 4);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
