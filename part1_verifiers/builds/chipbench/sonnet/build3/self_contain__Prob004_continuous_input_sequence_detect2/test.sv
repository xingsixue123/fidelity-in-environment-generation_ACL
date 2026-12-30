`timescale 1ns/1ps
// Testbench: valid-qualified, non-overlapping "0110" detector (Moore, accept state).
// Reset type is not stated -> reset always spans >=1 clock edge and the compare is masked until the first edge in reset.
// Unspecified corner: the bit presented in the accept cycle. The stimulus never presents a valid 0 in that cycle
// (valid 1, or valid=0, only) so both readings of "detections do not overlap" are accepted.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg  rst_n, data, data_valid;
    wire match_ref, match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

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
                        $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b exp=%b got=%b", $time, rst_n, data, data_valid, match_ref, match_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h1B873593;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    // present one (data, valid) pair for one cycle; forbidden combination in the accept cycle is rewritten
    task put; input d; input v; begin
        data = d; data_valid = v;
        if (match_ref === 1'b1 && v && !d) data = 1'b1;          // accept cycle: no valid 0
        tick;
    end endtask
    task vbit; input d; begin put(d, 1'b1); end endtask
    task vbits; input [15:0] val; input integer n; integer k;       // valid bits, MSB first
        begin for (k = n - 1; k >= 0; k = k - 1) vbit(val[k]); end
    endtask
    task idle; input integer n; input junk; integer k; begin for (k = 0; k < n; k = k + 1) put(junk ? rnd(0) >> 5 : 1'b0, 1'b0); end endtask
    task do_reset; input integer ncyc; integer k; begin
        rst_n = 0; mask = 1;
        @(posedge clk); #1; mask = 0; #1;
        for (k = 1; k < ncyc; k = k + 1) begin data = rnd(0) >> 9; data_valid = rnd(0) >> 3; tick; end
        rst_n = 1; data_valid = 0;
    end endtask

    integer i, j;
    reg [31:0] r;
    initial begin
        rst_n = 0; data = 0; data_valid = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        vbits(4'b0110, 4); idle(3, 0);                   // match
        vbits(4'b0110, 4); vbit(1); vbit(1); idle(2, 0); // second one would need the shared 0 -> no match
        vbits(4'b0110, 4); idle(1, 1); vbits(4'b0110, 4); idle(2, 1);   // restart from scratch after idle in accept
        vbits(5'b01101, 5); vbits(4'b10, 2); idle(3, 0);                 // 0110 1 10 -> only the first
        vbits(4'b0100, 4); vbits(4'b0111, 4); vbits(4'b1110, 4); vbits(4'b0010, 4); idle(2, 0);
        vbits(5'b00110, 5); idle(2, 0);                  // 0 0110 -> match (restart on the second 0)
        vbits(8'b01010110, 8); idle(2, 0);               // 0 1 0 1 0 1 1 0
        vbits(4'b0111, 4); vbits(4'b0110, 4); idle(2, 0);
        // invalid cycles in between are ignored (data value arbitrary)
        for (i = 0; i < 4; i = i + 1) begin
            vbit(0); put(1'b1, 1'b0); put(1'b0, 1'b0); vbit(1); put(1'b0, 1'b0); put(1'b1, 1'b0);
            vbit(1); put(1'b1, 1'b0); put(1'b1, 1'b0); vbit(0); idle(3, 1);
        end
        for (i = 0; i < 4; i = i + 1) begin
            vbit(0); idle(i + 1, 1); vbit(1); idle(i + 1, 1); vbit(1); idle(i + 1, 1); vbit(0); idle(3, 1);
        end
        // all 4-bit valid windows, with invalid junk cycles between
        for (i = 0; i < 256; i = i + 1) begin
            vbits(i[7:0], 8); idle(i % 3, 1);
        end
        // reset in the middle / at accept
        vbits(3'b011, 3); do_reset(1); vbit(0); idle(2, 0);
        vbits(3'b011, 3); do_reset(1); vbits(4'b0110, 4); idle(2, 0);
        vbits(4'b0110, 4); do_reset(1); vbit(1); vbit(1); idle(2, 0);
        vbits(3'b011, 3); do_reset(2); vbit(0); vbit(1); vbit(1); vbit(0); idle(2, 0);
        vbits(2'b01, 2); do_reset(3); vbits(2'b10, 2); idle(2, 0);

        // ---- random ----
        for (i = 0; i < 8000; i = i + 1) begin
            r = rnd(0);
            case (r[3:0])
                0, 1, 2:  vbits(4'b0110, 4);
                3:        begin vbit(0); idle(1 + r[9:8], r[10]); vbit(1); idle(r[12:11], r[13]); vbit(1); idle(r[15:14], r[16]); vbit(0); end
                4:        idle(1 + r[9:8], r[10]);
                5:        begin vbits(4'b0110, 4); idle(1, r[10]); end
                6:        if (r[15:12] < 3) do_reset(1 + r[17:16]);
                7:        begin vbits(4'b011, 3); if (r[15:12] < 4) do_reset(1); end
                8, 9:     begin for (j = 0; j < 8; j = j + 1) put(rnd(0) >> 7, 1'b1); end
                10, 11:   begin for (j = 0; j < 6; j = j + 1) put(rnd(0) >> 7, (rnd(0) >> 9) & 1); end
                default:  put(r[10], r[11] | r[12]);
            endcase
        end
        idle(4, 0);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
