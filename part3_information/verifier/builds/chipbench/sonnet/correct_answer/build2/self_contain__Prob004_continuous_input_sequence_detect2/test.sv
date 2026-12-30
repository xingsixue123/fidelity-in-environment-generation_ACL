`timescale 1ns/1ps
// Testbench for the "0110" detector with data_valid (Moore accept state, non-overlapping).
// Reset kind (sync/async) is not stated in the prompt: reset is only asserted at +3 and held across >= 1 clock edge,
// no reset pulse without a clock edge is applied. The prompt does say match = 0 whenever rst_n = 0, so match is
// checked in every cycle, including the cycle in which reset is asserted while the accept state is active.
// Per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    reg  data, data_valid;
    wire match_ref, match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({match_ref} !== {match_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b ref=%b dut=%b", $time, rst_n, data, data_valid, match_ref, match_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    function automatic [31:0] xs32(input [31:0] s);
        reg [31:0] x;
        begin
            x = s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5);
            xs32 = x;
        end
    endfunction
    reg [31:0] seed = 32'h7A11DA7A;

    // one clock cycle with the given (data, valid)
    task automatic cyc(input d, input v);
        begin data = d; data_valid = v; @(posedge clk); #3; end
    endtask
    // a valid bit
    task automatic vb(input d);
        begin cyc(d, 1'b1); end
    endtask
    // an invalid cycle with a garbage data bit
    task automatic inv(input g);
        begin cyc(g, 1'b0); end
    endtask
    task automatic vbits(input [31:0] v, input integer n);   // n valid bits, MSB first
        integer k;
        begin for (k = n - 1; k >= 0; k = k - 1) vb(v[k]); end
    endtask
    // n valid bits with an invalid cycle (garbage = ~bit and = bit alternately) inserted before each bit
    task automatic vbits_gap(input [31:0] v, input integer n, input integer gap);
        integer k, g;
        begin
            for (k = n - 1; k >= 0; k = k - 1) begin
                for (g = 0; g < gap; g = g + 1) inv((g % 2) ? v[k] : ~v[k]);
                vb(v[k]);
            end
        end
    endtask
    task automatic do_reset(input integer n);
        integer q;
        begin
            rst_n = 1'b0;
            for (q = 0; q < n; q = q + 1) begin
                data = seed[3]; data_valid = seed[4]; seed = xs32(seed);     // inputs during reset are ignored
                @(posedge clk); #3;
            end
            rst_n = 1'b1;
        end
    endtask

    integer i, j, k;
    reg [31:0] r;

    initial begin
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        data = 1'b0; data_valid = 1'b1; @(posedge clk); #3;     // valid zeros while in reset must not count
        data = 1'b1; data_valid = 1'b1; @(posedge clk); #3;
        rst_n = 1'b1;
        // ---- directed ----
        inv(1'b0); inv(1'b1);
        vbits(4'b0110, 4); inv(1'b0); inv(1'b0);             // plain detection, then idle
        vbits(4'b0110, 4); vbits(4'b0110, 4); inv(1'b1);     // two back to back (accept cycle consumes the next bit)
        vbits(8'b0110_0110, 8); inv(1'b0);
        vbits(7'b0110110, 7); inv(1'b0); inv(1'b0);          // would be 2 matches if overlapping were allowed
        vbits(10'b0110110110, 10); inv(1'b0); inv(1'b0);
        vbits(5'b01100, 5); vbits(3'b110, 3); inv(1'b0);     // "0110" then "0" starts a new search: 0 + 110 -> second match
        vbits(5'b01101, 5); inv(1'b0);                        // 01101 : single match
        vbits(5'b00110, 5); inv(1'b0);                        // 0 0110: S1 stays on 0
        vbits(6'b000110, 6); inv(1'b0);
        vbits(6'b010110, 6); inv(1'b0);                       // 01 0110
        vbits(6'b011110, 6); inv(1'b0); vbits(6'b011010, 6); inv(1'b0);
        vbits(4'b0111, 4); vbits(4'b0100, 4); vbits(4'b1110, 4); vbits(4'b1111, 4); inv(1'b0);
        // gaps inside the pattern (invalid cycles with garbage data must be ignored)
        for (i = 1; i <= 3; i = i + 1) begin
            vbits_gap(4'b0110, 4, i); inv(1'b0); inv(1'b1);
        end
        vb(1'b0); inv(1'b1); inv(1'b0); vb(1'b1); inv(1'b0); vb(1'b1); inv(1'b1); inv(1'b1); vb(1'b0); inv(1'b0); inv(1'b0); vb(1'b0);
        // invalid cycle exactly in the accept cycle: detection restarts from scratch
        vbits(4'b0110, 4); inv(1'b0); vbits(3'b110, 3); inv(1'b0);       // accept cycle invalid, then 110 -> no match
        vbits(4'b0110, 4); inv(1'b1); vbits(4'b0110, 4); inv(1'b0);      // accept cycle invalid, then a full new pattern -> match
        vbits(4'b0110, 4); inv(1'b0); inv(1'b0); vbits(3'b110, 3); vb(1'b0); inv(1'b0);
        // accept cycle invalid but garbage data = 0 and then continuing "110": must not be a match (garbage 0 ignored)
        vbits(4'b0110, 4); inv(1'b0); vb(1'b1); vb(1'b1); vb(1'b0); inv(1'b0); inv(1'b0);
        // accept cycle valid with data 1 -> restart with nothing
        vbits(4'b0110, 4); vbits(4'b1_10, 3); vbits(3'b0_11, 3); vb(1'b0); inv(1'b0);
        // all 5-valid-bit windows
        for (i = 0; i < 32; i = i + 1) begin vbits(i[4:0], 5); inv(1'b0); end
        for (i = 0; i < 64; i = i + 1) vbits(i[5:0], 6);
        inv(1'b0);
        // ---- reset behaviour ----
        for (k = 0; k < 5; k = k + 1) begin               // reset after k bits of 0110, then the remaining bits
            inv(1'b0); inv(1'b0);
            vbits(4'b0110 >> (4 - k), k);
            do_reset(1 + (k % 3));
            vbits(4'b0110 & ((1 << (4 - k)) - 1), 4 - k);
            inv(1'b0); inv(1'b0);
        end
        // reset asserted in the accept cycle (match is 1 until the reset is applied; match must be 0 while rst_n is low)
        for (k = 0; k < 4; k = k + 1) begin
            vbits(4'b0110, 4);                             // now in the accept cycle (match = 1)
            rst_n = 1'b0;
            data = k[0]; data_valid = k[1];
            @(posedge clk); #3;
            if (k >= 2) begin @(posedge clk); #3; end
            rst_n = 1'b1;
            vbits(4'b0110, 4); inv(1'b0); inv(1'b0);
        end
        // reset in the cycle after the accept cycle
        vbits(4'b0110, 4); inv(1'b0); do_reset(2); vbits(4'b0110, 4); inv(1'b0);
        // after reset the FSM is in the initial state: "110" must not complete a pattern started before the reset
        vbits(3'b011, 3); do_reset(1); vbits(1'b0, 1); inv(1'b0); vbits(4'b0110, 4); inv(1'b0);
        // ---- random ----
        for (i = 0; i < 4000; i = i + 1) begin
            seed = xs32(seed);
            r = seed;
            if (r[11:0] == 12'd1) do_reset(1 + r[13:12]);
            else cyc(r[16], (r[19:17] != 3'd0));            // 87% valid
        end
        for (i = 0; i < 2000; i = i + 1) begin            // pattern-biased: bit stream follows 0110 with noise
            seed = xs32(seed);
            r = seed;
            if (r[11:0] == 12'd3) do_reset(1 + r[13:12]);
            else case (i % 4)
                0: cyc((r[17:16] == 0) ? 1'b1 : 1'b0, (r[21:19] != 0));
                1: cyc((r[17:16] == 0) ? 1'b0 : 1'b1, (r[21:19] != 0));
                2: cyc((r[17:16] == 0) ? 1'b0 : 1'b1, (r[21:19] != 0));
                3: cyc((r[17:16] == 0) ? 1'b1 : 1'b0, (r[21:19] != 0));
            endcase
        end
        for (i = 0; i < 1500; i = i + 1) begin            // sparse valid
            seed = xs32(seed);
            cyc(seed[16], seed[18] & seed[19]);
        end
        inv(1'b0); inv(1'b0);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #8000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
