`timescale 1ns/1ps
// Testbench for the non-overlapping 011100 group detector (Moore outputs, async active-low reset).
// Per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    reg  data;
    wire match_ref, nmatch_ref, match_dut, nmatch_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(nmatch_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(nmatch_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({match_ref, nmatch_ref} !== {match_dut, nmatch_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b data=%b ref(m,nm)=%b%b dut=%b%b", $time, rst_n, data,
                                 match_ref, nmatch_ref, match_dut, nmatch_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end
    // outputs are combinational in rst_n: also look right after reset changes
    always @(rst_n or data) begin #1; check; end

    function automatic [31:0] xs32(input [31:0] s);
        reg [31:0] x;
        begin
            x = s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5);
            xs32 = x;
        end
    endfunction
    reg [31:0] seed = 32'h0BADF00D;

    task automatic put(input b);
        begin data = b; @(posedge clk); #3; end
    endtask
    task automatic send(input [31:0] v, input integer n);   // MSB first
        integer k;
        begin for (k = n - 1; k >= 0; k = k - 1) put(v[k]); end
    endtask
    task automatic do_reset(input integer n);
        begin rst_n = 1'b0; repeat (n) begin @(posedge clk); #3; end rst_n = 1'b1; end
    endtask
    task automatic glitch_reset;
        begin rst_n = 1'b0; #1.5; rst_n = 1'b1; end
    endtask

    localparam [5:0] G = 6'b011100;
    integer i, j, k;
    reg [31:0] r;
    reg [5:0] g;

    initial begin
        rst_n = 1'b0; data = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        data = 1'b1; @(posedge clk); #3;     // data ignored during reset
        data = 1'b0; @(posedge clk); #3;
        rst_n = 1'b1;
        // ---- directed groups (aligned to reset release) ----
        send(G, 6); send(G, 6); send(G, 6);               // three matches in a row
        send(6'b000000, 6); send(6'b111111, 6);
        send(G, 6);
        // all 64 possible groups, once each (gray-ish order), group boundaries stay aligned
        for (i = 0; i < 64; i = i + 1) send(i[5:0], 6);
        // all 64 groups in reverse order
        for (i = 63; i >= 0; i = i - 1) send(i[5:0], 6);
        // each single bit flip of the pattern, each followed by a good group
        for (i = 0; i < 6; i = i + 1) begin
            g = G ^ (6'b1 << i);
            send(g, 6); send(G, 6);
        end
        // the pattern misaligned by 1..5 bits (must NOT be detected: groups are fixed)
        for (i = 1; i < 6; i = i + 1) begin
            send(32'b0, i); send(G, 6); send(32'b0, 6 - i); send(G, 6);
        end
        // the pattern split over two groups
        send(6'b010111, 6); send(6'b000011, 6);
        // first bit wrong => whole group skipped even though the rest looks like a pattern
        send(6'b111100, 6); send(6'b101110, 6); send(G, 6);
        // ---- asynchronous reset behaviour ----
        // reset in the middle of every group position, then a full pattern must be detected from the new alignment
        for (k = 0; k < 7; k = k + 1) begin
            send(6'b101010, 6);
            send(G >> (6 - k), k);                         // k bits of a group (k = 0 .. 6)
            do_reset(1 + (k % 3));
            send(G, 6); send(6'b110011, 6); send(G, 6);
        end
        // assert reset in the cycle where match / not_match is high (outputs must drop at once)
        for (k = 0; k < 4; k = k + 1) begin
            send(6'b110011, 6);
            send((k % 2) ? G : 6'b011101, 6);              // now match (k odd) or not_match (k even) is 1
            rst_n = 1'b0; @(posedge clk); #3;
            if (k >= 2) begin @(posedge clk); #3; end
            rst_n = 1'b1;
            send(G, 6); send(6'b011101, 6);
        end
        // glitch resets (no clock edge inside), at various phases
        for (k = 0; k < 7; k = k + 1) begin
            send(G, 6);
            send(G >> (6 - k), k);
            glitch_reset;
            send(G, 6); send(6'b000100, 6); send(G, 6);
        end
        send(G, 6); glitch_reset; send(G, 6);
        send(6'b011101, 6); glitch_reset; send(G, 6);
        // ---- random ----
        for (i = 0; i < 300; i = i + 1) begin
            seed = xs32(seed);
            r = seed;
            case (r[2:0])
                0, 1: send(G, 6);
                2: begin g = G ^ (6'b1 << (r[10:8] % 6)); send(g, 6); end
                3: begin g = G ^ (6'b1 << (r[10:8] % 6)) ^ (6'b1 << (r[14:12] % 6)); send(g, 6); end
                4: begin send(r[27:22], 6); end
                5: begin
                       if (r[6:3] == 0) do_reset(1 + r[8:7]);
                       else if (r[6:3] == 1) glitch_reset;
                       else if (r[6:3] < 4) begin send(r[21:16], 1 + (r[31:29] % 5)); do_reset(1 + r[8:7]); end
                       send(G, 6);
                   end
                default: send(r[27:22], 6);
            endcase
        end
        for (i = 0; i < 2400; i = i + 1) begin
            seed = xs32(seed);
            if (seed[9:0] == 10'd9) do_reset(1 + seed[11:10]);
            put(seed[16]);
        end
        send(6'b000000, 6);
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
