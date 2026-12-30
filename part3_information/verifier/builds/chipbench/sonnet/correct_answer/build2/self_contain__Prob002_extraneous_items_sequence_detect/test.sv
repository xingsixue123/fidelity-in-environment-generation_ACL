`timescale 1ns/1ps
// Testbench for the "011XXX110" detector (match = front & back, two cycles of latency, async active-low reset).
// Per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    reg  a;
    wire match_ref, match_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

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
                        $display("MISMATCH t=%0t rst_n=%b a=%b ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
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
    reg [31:0] seed = 32'h51ED2701;

    task automatic put(input b);
        begin a = b; @(posedge clk); #3; end
    endtask
    task automatic send(input [31:0] v, input integer n);   // MSB first
        integer k;
        begin for (k = n - 1; k >= 0; k = k - 1) put(v[k]); end
    endtask
    task automatic idle(input integer n, input b);
        integer k;
        begin for (k = 0; k < n; k = k + 1) put(b); end
    endtask
    task automatic do_reset(input integer n);
        begin rst_n = 1'b0; repeat (n) begin @(posedge clk); #3; end rst_n = 1'b1; end
    endtask
    task automatic glitch_reset;
        begin rst_n = 1'b0; #1; rst_n = 1'b1; end
    endtask

    integer i, j, k;
    reg [31:0] r;
    reg [8:0] w;

    initial begin
        rst_n = 1'b0; a = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        a = 1'b1; @(posedge clk); #3;     // activity during reset is ignored
        a = 1'b0; rst_n = 1'b1;
        // ---- directed ----
        idle(12, 1'b0);
        // all 8 middle values
        for (i = 0; i < 8; i = i + 1) begin
            send({23'b0, 3'b011, i[2:0], 3'b110}, 9);
            idle(4, 1'b0);
        end
        // back to back and overlapping occurrences
        send({23'b0, 3'b011, 3'b000, 3'b110}, 9); send({23'b0, 3'b011, 3'b111, 3'b110}, 9);
        idle(5, 1'b1);
        // share one bit: the final 0 of an occurrence is the first 0 of the next one (011XXX110 11XXX110)
        send({23'b0, 3'b011, 3'b101, 3'b110}, 9); send({23'b0, 2'b11, 3'b010, 3'b110}, 8);
        idle(5, 1'b0);
        // occurrences with the middle bits containing the pattern itself (011 011 110 / 011 110 110 / 011 011 011 110)
        send({23'b0, 9'b011_011_110}, 9); idle(3, 1'b0);
        send({23'b0, 9'b011_110_110}, 9); idle(3, 1'b0);
        send({23'b0, 12'b011_011_011_110}, 12); idle(3, 1'b0);
        send({23'b0, 9'b011_011_110}, 9); send({23'b0, 6'b011_110}, 6); idle(4, 1'b0);
        // each of the 6 fixed bits flipped, every middle value
        for (i = 0; i < 6; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                w = {3'b011, j[2:0], 3'b110};
                if (i < 3) w[8 - i] = ~w[8 - i]; else w[5 - i] = ~w[5 - i];
                // i = 0..2 flip front bits 8,7,6 ; i = 3..5 flip back bits 2,1,0
                send({23'b0, w}, 9); idle(3 + (j % 3), 1'b0);
            end
        // front half alone, back half alone (separately registered halves must not match unless the window is complete)
        send({23'b0, 3'b011}, 3); idle(9, 1'b0);
        send({23'b0, 3'b110}, 3); idle(9, 1'b0);
        send({23'b0, 3'b011}, 3); idle(5, 1'b0); send({23'b0, 3'b110}, 3); idle(9, 1'b0);
        send({24'b0, 8'b011_000_11}, 8); idle(6, 1'b0);                                  // 8-bit window (one bit short)
        send({23'b0, 10'b011_000_110_0}, 10); idle(4, 1'b0);                             // one bit too many (window slides)
        send({23'b0, 10'b0011_000_110}, 10); idle(4, 1'b0);
        // ---- reset behaviour ----
        // reset in the middle of an occurrence (every prefix length), then the remaining bits
        for (k = 1; k < 9; k = k + 1) begin
            idle(10, 1'b0);
            send({23'b0, 9'b011_101_110} >> (9 - k), k);
            do_reset(1 + (k % 3));
            send({23'b0, 9'b011_101_110} & ((32'b1 << (9 - k)) - 1), 9 - k);
            idle(10, 1'b0);
        end
        // reset while match is 1 and while front/back are pending (second and third cycle after the last bit)
        for (k = 0; k < 4; k = k + 1) begin
            idle(10, 1'b0);
            send({23'b0, 9'b011_010_110}, 9);
            if (k >= 1) put(1'b0);
            if (k >= 2) put(1'b0);
            rst_n = 1'b0;
            @(posedge clk); #3;
            if (k == 3) begin @(posedge clk); #3; end
            rst_n = 1'b1;
            idle(10, 1'b0);
        end
        // glitch resets (no clock edge) at different positions
        for (k = 0; k < 10; k = k + 1) begin
            idle(10, 1'b0);
            send({23'b0, 9'b011_101_110} >> (9 - (k % 9) - 1), (k % 9) + 1);
            glitch_reset;
            send({23'b0, 9'b011_101_110} & ((32'b1 << (8 - (k % 9))) - 1), 8 - (k % 9));
            idle(10, 1'b0);
        end
        send({23'b0, 9'b011_001_110}, 9); glitch_reset; idle(6, 1'b0);
        send({23'b0, 9'b011_001_110}, 9); put(1'b0); glitch_reset; idle(6, 1'b0);
        send({23'b0, 9'b011_001_110}, 9); put(1'b0); put(1'b0); glitch_reset; idle(6, 1'b0);
        // ---- random + dense ----
        repeat (250) begin
            seed = xs32(seed);
            r = seed;
            case (r[3:0])
                0, 1, 2: send({23'b0, 3'b011, r[10:8], 3'b110}, 9);
                3: begin w = {3'b011, r[10:8], 3'b110}; w[r[14:12] % 9] = ~w[r[14:12] % 9]; send({23'b0, w}, 9); end
                4: begin send({23'b0, 3'b011, r[10:8], 3'b110}, 9); send({23'b0, 2'b11, r[14:12], 3'b110}, 8); end
                5: idle(1 + r[9:8], 1'b0);
                6: idle(1 + r[9:8], 1'b1);
                7: begin seed = xs32(seed); if (seed[1:0] == 0) do_reset(1 + seed[3:2]); else if (seed[1:0] == 1) glitch_reset; send({23'b0, 3'b011, seed[10:8], 3'b110}, 9); end
                default: begin seed = xs32(seed); send(seed, 5 + (seed[31:28] & 3'h7)); end
            endcase
        end
        for (i = 0; i < 3000; i = i + 1) begin
            seed = xs32(seed);
            put(seed[16]);
        end
        for (i = 0; i < 1500; i = i + 1) begin
            seed = xs32(seed);
            if (seed[9:0] == 10'd7) do_reset(1 + seed[11:10]);
            // bias to patterns: position-dependent biased bits
            case (i % 9)
                0: put(seed[17] & seed[18]);
                1, 2: put(seed[17] | seed[18]);
                3, 4, 5: put(seed[17]);
                6, 7: put(seed[17] | seed[18]);
                default: put(seed[17] & seed[18]);
            endcase
        end
        idle(12, 1'b0);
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
