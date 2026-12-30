`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (data at +6, reset at a chosen offset); outputs are sampled at +1.5, +5.5, +8.5,
// +12.5, +15.5 and +19.5 after each posedge (never coincident with a stimulus change).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg rst_n, data;
    wire match_ref, nmatch_ref, match_dut, nmatch_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(nmatch_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(nmatch_dut));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h3a11ce03;
    integer rprob   = 0;
    reg     known   = 1'b0;

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            if (known) begin
                samples = samples + 1;
                if ({match_ref, nmatch_ref} !== {match_dut, nmatch_dut}) begin
                    errors = errors + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH t=%0t rst_n=%b data=%b ref(m,nm)=%b%b dut=%b%b", $time, rst_n, data,
                                 match_ref, nmatch_ref, match_dut, nmatch_dut);
                    end
                end
            end
        end
    endtask

    always @(posedge clk) begin
        if (rst_n === 1'b0) known = 1'b1;
        #1.5 chk;
        #4   chk;
        #3   chk;
        #4   chk;
        #3   chk;
        #4   chk;
    end

    task cyc(input av, input [1:0] rm, input integer roff);
        integer t;
        begin
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) data = av;
                if (rm == 1 && t == roff) rst_n = 1'b0;
                if (rm == 2 && t == roff) rst_n = 1'b1;
                if (rm == 3) begin
                    if (t == roff)     rst_n = 1'b0;
                    if (t == roff + 2) rst_n = 1'b1;
                end
            end
            @(posedge clk);
        end
    endtask

    task rcyc(input av);
        integer ro;
        begin
            ro = 1 + rnd(16);
            if (rst_n === 1'b0) begin
                if (rnd(2) == 0) cyc(av, 2, ro); else cyc(av, 0, 0);
            end else if (rnd(1000) < rprob) begin
                if (rnd(2) == 0) cyc(av, 1, ro); else cyc(av, 3, ro);
            end else cyc(av, 0, 0);
        end
    endtask

    // reset held across n clock edges; fb is the first data bit seen with rst_n=1
    task do_reset(input integer n, input fb);
        integer i;
        begin
            cyc(rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), 0, 0);
            cyc(fb, 2, 4);
        end
    endtask

    task sbits(input [31:0] v, input integer n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) cyc(v[i], 0, 0);
        end
    endtask

    task rbits(input [31:0] v, input integer n);   // same but through the random-reset path
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) rcyc(v[i]);
        end
    endtask

    localparam [5:0] PAT = 6'b011100;

    integer k, it, r, j, g, pos, md;
    reg [5:0] w;
    reg [5:0] perm [0:63];
    reg [5:0] tmp;

    initial begin
        rst_n = 1'b0; data = 1'b0;
        @(posedge clk);
        cyc(1'b0, 0, 0);
        cyc(1'b1, 0, 0);
        cyc(1'b0, 0, 0);
        cyc(PAT[5], 2, 3);                     // release; first group bit seen with rst_n=1
        sbits(PAT[4:0], 5);                    // finish the first group (match)

        // 1) all 64 groups in order, in reverse order, and in a random order
        for (g = 0; g < 64; g = g + 1) sbits(g[5:0], 6);
        for (g = 63; g >= 0; g = g - 1) sbits(g[5:0], 6);
        for (g = 0; g < 64; g = g + 1) perm[g] = g[5:0];
        for (g = 63; g > 0; g = g - 1) begin
            j = rnd(g + 1);
            tmp = perm[g]; perm[g] = perm[j]; perm[j] = tmp;
        end
        for (g = 0; g < 64; g = g + 1) sbits(perm[g], 6);
        // 2) consecutive matches, and a match between mismatches
        for (g = 0; g < 4; g = g + 1) sbits(PAT, 6);
        sbits(6'b111111, 6); sbits(PAT, 6); sbits(6'b000000, 6); sbits(PAT, 6); sbits(PAT, 6); sbits(6'b011101, 6);
        // 3) a stream of pattern copies read out of alignment (only alignment 0 is a group start)
        for (k = 1; k <= 5; k = k + 1) begin
            do_reset(1 + (k % 3), (k % 2 == 0));
            // the releasing cycle supplied one junk bit; add k-1 more
            for (j = 1; j < k; j = j + 1) cyc((j % 2) == 0, 0, 0);
            for (g = 0; g < 5; g = g + 1) sbits(PAT, 6);
        end
        for (k = 1; k <= 5; k = k + 1) begin
            do_reset(1, 1'b0);
            for (j = 1; j < k; j = j + 1) cyc(1'b0, 0, 0);
            for (g = 0; g < 5; g = g + 1) sbits(~PAT, 6);
            for (g = 0; g < 3; g = g + 1) sbits(PAT, 6);
        end
        // 4) reset at every position inside a group; hold over edges or pulse between edges
        for (pos = 0; pos <= 6; pos = pos + 1) begin
            for (md = 0; md < 4; md = md + 1) begin
                sbits(PAT, 6);                                  // clean start (a match just happened)
                for (j = 0; j < pos; j = j + 1) cyc(PAT[5 - j], 0, 0);
                if (md == 0) begin do_reset(1, PAT[5]); sbits(PAT[4:0], 5); end          // hold over one edge
                else if (md == 1) begin do_reset(3, PAT[5]); sbits(PAT[4:0], 5); end     // hold over three edges
                else if (md == 2) begin cyc(PAT[5], 3, 3); sbits(PAT[4:0], 5); end       // pulse inside the cycle
                else begin cyc(PAT[5], 3, 12); sbits(PAT[4:0], 5); end
                sbits(PAT, 6);
                sbits(6'b110011, 6);
                sbits(PAT, 6);
            end
        end
        // 5) reset right when the group completed (outputs high) at many offsets: outputs must fall at once
        for (k = 1; k <= 17; k = k + 2) begin
            sbits(PAT, 5); cyc(PAT[0], 0, 0);               // the sixth bit; outputs high in the next cycle
            cyc(1'b1, 3, k);
            sbits(PAT, 6);
            sbits(6'b100000, 5); cyc(1'b1, 0, 0);
            cyc(1'b0, 1, k); cyc(1'b0, 2, 8);
            sbits(PAT, 6);
        end
        // 6) data held through a long reset
        do_reset(8, 1'b0);
        sbits(PAT, 6); sbits(PAT, 6);
        // reset asserted but the clock keeps running with data = pattern
        cyc(1'b0, 1, 3); sbits(PAT, 6); sbits(PAT, 6); sbits(PAT, 6); cyc(1'b0, 2, 4); sbits(PAT[4:0], 5);
        sbits(PAT, 6); sbits(PAT, 6);

        // 7) random phases (group structured data with injected matches / near misses, resets)
        for (it = 0; it < 6; it = it + 1) begin
            if (it == 0) rprob = 0; else if (it == 1) rprob = 4; else if (it == 2) rprob = 20;
            else if (it == 3) rprob = 50; else if (it == 4) rprob = 8; else rprob = 100;
            for (k = 0; k < 900; k = k + 1) begin
                r = rnd(10);
                if (r < 3) begin
                    rbits(PAT, 6);
                end else if (r < 6) begin
                    w = PAT ^ (6'd1 << rnd(6));
                    rbits(w, 6);
                end else if (r < 8) begin
                    rbits(rnd(64), 6);
                end else begin
                    j = 1 + rnd(5);
                    for (g = 0; g < j; g = g + 1) rcyc(rnd(2));
                end
            end
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 2, 5);
            sbits(PAT, 6);
        end
        sbits(6'b0, 6);
        @(posedge clk);
        #25;
        $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
