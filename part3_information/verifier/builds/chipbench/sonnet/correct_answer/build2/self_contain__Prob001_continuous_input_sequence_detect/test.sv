`timescale 1ns/1ps
// Testbench for the "0111_0001" continuous sequence detector (registered match, async active-low reset).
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
    reg [31:0] seed = 32'h2545F491;

    // apply one input bit for one clock cycle (the bit is sampled by the next posedge)
    task automatic put(input b);
        begin a = b; @(posedge clk); #3; end
    endtask
    // send the n most-significant-first bits of v[n-1:0]
    task automatic send(input [31:0] v, input integer n);
        integer k;
        begin for (k = n - 1; k >= 0; k = k - 1) put(v[k]); end
    endtask
    task automatic idle(input integer n, input b);
        integer k;
        begin for (k = 0; k < n; k = k + 1) put(b); end
    endtask
    // synchronous-looking reset: asserted at +3, held across `n` clock edges, released at +3
    task automatic do_reset(input integer n);
        begin rst_n = 1'b0; repeat (n) begin @(posedge clk); #3; end rst_n = 1'b1; end
    endtask
    // glitch reset: no clock edge inside the pulse
    task automatic glitch_reset;
        begin rst_n = 1'b0; #1; rst_n = 1'b1; end
    endtask

    localparam [7:0] P = 8'b0111_0001;
    integer i, j, k;
    reg [31:0] r;
    reg [7:0] pv;

    initial begin
        rst_n = 1'b0; a = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        a = 1'b1;                      // input activity during reset must be ignored
        @(posedge clk); #3;
        a = 1'b0;
        rst_n = 1'b1;
        // ---- directed ----
        idle(10, 1'b0);
        send(P, 8);                      // single occurrence
        idle(10, 1'b0);
        send(P, 8); send(P, 8);          // back to back
        idle(4, 1'b1);
        send(32'b0111000111_0001, 14);   // overlapped occurrences (last "01" of one is the first "01" of the next)
        idle(4, 1'b0);
        send(32'b01110001_110001, 14);
        idle(6, 1'b1);
        // leading ones / zeros
        send(32'hFFFF_0111, 16); send(32'b0001, 4);
        idle(3, 1'b0);
        // every single-bit near miss, in a context of random bits
        for (i = 0; i < 8; i = i + 1) begin
            pv = P ^ (8'b1 << i);
            seed = xs32(seed); send(seed, 5);
            send({24'b0, pv}, 8);
            seed = xs32(seed); send(seed, 5);
        end
        // every 2-bit near miss
        for (i = 0; i < 8; i = i + 1)
            for (j = i + 1; j < 8; j = j + 1) begin
                pv = P ^ (8'b1 << i) ^ (8'b1 << j);
                send({24'b0, pv}, 8); idle(2, 1'b0);
            end
        // shifted by one cycle windows: pattern with extra bit in the middle or missing bit
        send(32'b0111_0_0001, 9); idle(3, 1'b0);
        send(32'b011_0001, 7); idle(3, 1'b0);
        send(32'b0111_001, 7); idle(3, 1'b0);
        // ---- asynchronous reset behaviour ----
        // reset in the middle of the pattern, for every prefix length
        for (k = 1; k < 8; k = k + 1) begin
            idle(9, 1'b0);
            send({24'b0, P[7:0]} >> (8 - k), k);        // first k bits of the pattern
            do_reset(1 + (k % 3));
            send({24'b0, P} & ((32'b1 << (8 - k)) - 1), 8 - k);   // remaining bits: no match allowed (history cleared)
            idle(10, 1'b0);
        end
        // reset while match is high (assert in the cycle in which match==1)
        for (k = 0; k < 4; k = k + 1) begin
            idle(9, 1'b0);
            send(P, 8);                 // last bit consumed at the edge that ends this stimulus slot
            if (k == 0) begin put(1'b1); end   // match rises after the next edge
            if (k == 1) begin put(1'b0); end
            // we are now in the cycle in which match is 1
            rst_n = 1'b0;               // asynchronous: match must drop at once (sample B)
            @(posedge clk); #3;
            if (k == 2) begin @(posedge clk); #3; end
            rst_n = 1'b1;
            idle(10, 1'b0);
        end
        // glitch resets (no clock edge inside the pulse) at different phases of the pattern
        for (k = 0; k < 8; k = k + 1) begin
            idle(9, 1'b0);
            send({24'b0, P} >> (8 - (k + 1)), k + 1);
            glitch_reset;
            send({24'b0, P} & ((32'b1 << (7 - k)) - 1), 7 - k);
            idle(10, 1'b0);
        end
        // glitch reset exactly while match==1
        send(P, 8); put(1'b0); glitch_reset; idle(5, 1'b0);
        send(P, 8); put(1'b1); glitch_reset; idle(5, 1'b0);
        // ---- long random + pattern-dense section ----
        repeat (150) begin
            seed = xs32(seed);
            r = seed;
            case (r[3:0])
                0, 1, 2: send(P, 8);
                3: begin pv = P ^ (8'b1 << r[10:8]); send({24'b0, pv}, 8); end
                4: send(32'b01110001_110001, 14);
                5: send(32'b0111000111_0001, 14);
                6: begin idle(1 + r[9:8], 1'b0); end
                7: begin idle(1 + r[9:8], 1'b1); end
                8: begin
                       seed = xs32(seed);
                       if (seed[2:0] == 0) do_reset(1 + seed[4:3]);
                       else if (seed[2:0] == 1) glitch_reset;
                       send(P, 8);
                   end
                default: begin seed = xs32(seed); send(seed, 8 + (seed[31:28] & 3'h7)); end
            endcase
        end
        for (i = 0; i < 2500; i = i + 1) begin
            seed = xs32(seed);
            put(seed[16]);
        end
        // random bits with rare resets
        for (i = 0; i < 1000; i = i + 1) begin
            seed = xs32(seed);
            if (seed[9:0] == 10'd5) do_reset(1 + seed[11:10]);
            put((seed[19:16] < 4'd6) ? seed[20] : ((i % 8) == 3 || (i % 8) == 4 || (i % 8) == 5 ? 1'b1 : (i % 8) == 7 ? 1'b1 : 1'b0));
        end
        idle(10, 1'b0);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
