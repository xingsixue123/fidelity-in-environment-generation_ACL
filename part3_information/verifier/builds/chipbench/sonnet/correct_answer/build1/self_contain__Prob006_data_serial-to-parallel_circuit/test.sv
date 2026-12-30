`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (valid_a/data_a at +6, reset at a chosen offset); outputs are sampled at +1.5,
// +5.5, +8.5, +12.5, +15.5 and +19.5 after each posedge.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg rst_n, valid_a, data_a;
    wire       ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [5:0] data_b_r, data_b_d;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h6d0c0de6;
    integer rprob   = 0;
    integer vprob   = 1000;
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
                if ({ready_a_r, valid_b_r, data_b_r} !== {ready_a_d, valid_b_d, data_b_d}) begin
                    errors = errors + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH t=%0t rst_n=%b va=%b da=%b ref(ra,vb,db)=%b %b %b dut=%b %b %b", $time, rst_n, valid_a, data_a,
                                 ready_a_r, valid_b_r, data_b_r, ready_a_d, valid_b_d, data_b_d);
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

    task cyc(input v, input d, input [1:0] rm, input integer roff);
        integer t;
        begin
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) begin valid_a = v; data_a = d; end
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

    task rcyc(input v, input d);
        integer ro;
        begin
            ro = 1 + rnd(16);
            if (rst_n === 1'b0) begin
                if (rnd(2) == 0) cyc(v, d, 2, ro); else cyc(v, d, 0, 0);
            end else if (rnd(1000) < rprob) begin
                if (rnd(2) == 0) cyc(v, d, 1, ro); else cyc(v, d, 3, ro);
            end else cyc(v, d, 0, 0);
        end
    endtask

    // reset across n clock edges; (v,d) of the releasing cycle are the inputs of the first edge with rst_n=1
    task do_reset(input integer n, input v, input d);
        integer i;
        begin
            cyc(rnd(2), rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), rnd(2), 0, 0);
            cyc(v, d, 2, 4);
        end
    endtask

    task idle(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(1'b0, rnd(2), 0, 0);
        end
    endtask

    // 6 valid bits of w, LSB first, no gaps
    task word(input [5:0] w);
        integer i;
        begin
            for (i = 0; i < 6; i = i + 1) cyc(1'b1, w[i], 0, 0);
        end
    endtask

    // 6 valid bits of w, LSB first, random invalid cycles (random data) in between
    task wordg(input [5:0] w, input integer mg);
        integer i, g;
        begin
            for (i = 0; i < 6; i = i + 1) begin
                g = rnd(mg + 1);
                while (g > 0) begin cyc(1'b0, rnd(2), 0, 0); g = g - 1; end
                cyc(1'b1, w[i], 0, 0);
            end
        end
    endtask

    // n valid bits from a stream value, LSB first
    task bits(input [31:0] v, input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(1'b1, v[i], 0, 0);
        end
    endtask

    integer k, it, r, j, g, m, nb;
    reg [5:0] ww;
    reg [5:0] perm [0:63];
    reg [5:0] tmp;

    initial begin
        rst_n = 1'b0; valid_a = 1'b0; data_a = 1'b0;
        @(posedge clk);
        cyc(1'b1, 1'b1, 0, 0);                    // valid data while in reset: not received
        cyc(1'b1, 1'b0, 0, 0);
        cyc(1'b0, 1'b0, 0, 0);
        cyc(1'b1, 1'b1, 2, 3);                    // release, valid_a=1 at the first edge: ready_a still 0 -> not received
        // then a full word 6'b000101 (bits 1,0,1,0,0,0 LSB first)
        word(6'b000101);
        word(6'b111111); word(6'b000000); word(6'b100000); word(6'b000001); word(6'b101010); word(6'b010101);
        idle(3);
        // 1) every word value, back-to-back and with idle gaps
        for (g = 0; g < 64; g = g + 1) word(g[5:0]);
        idle(2);
        for (g = 63; g >= 0; g = g - 1) word(g[5:0]);
        for (g = 0; g < 64; g = g + 1) perm[g] = g[5:0];
        for (g = 63; g > 0; g = g - 1) begin
            j = rnd(g + 1);
            tmp = perm[g]; perm[g] = perm[j]; perm[j] = tmp;
        end
        for (g = 0; g < 64; g = g + 1) wordg(perm[g], 3);
        for (g = 0; g < 64; g = g + 1) wordg(perm[g], 0);
        // 2) valid_a low cycles with data toggling are ignored
        for (k = 0; k < 20; k = k + 1) begin
            wordg(6'b110010 ^ k[5:0], 5);
            idle(1 + (k % 4));
        end
        // 3) reset in the middle of a word (held / pulse), the partial word is discarded
        for (k = 0; k <= 6; k = k + 1) begin
            for (m = 0; m < 4; m = m + 1) begin
                word(6'b101101);                                            // a clean completed word first
                for (j = 0; j < k; j = j + 1) cyc(1'b1, 1'b1, 0, 0);        // k ones of the next word
                if (m == 0) do_reset(1, 1'b1, 1'b0);
                else if (m == 1) do_reset(3, 1'b0, 1'b1);
                else if (m == 2) cyc(1'b1, 1'b1, 3, 3);
                else cyc(1'b0, 1'b1, 3, 11);
                // after the reset: continuous valid data; the first bit seen at the first edge after release is not received
                // for the pulse variants the first edge after the pulse sees ready_a=0 as well
                for (j = 0; j < 14; j = j + 1) cyc(1'b1, j[0] ^ j[1], 0, 0);
                idle(2);
            end
        end
        // 4) reset while valid_b is high (immediate clear), at several offsets
        for (k = 1; k <= 17; k = k + 2) begin
            word(6'b011011); cyc(1'b0, 1'b0, 0, 0); cyc(1'b0, 1'b1, 3, k); idle(3); word(6'b110000);
            word(6'b011011); cyc(1'b0, 1'b0, 1, k); cyc(1'b0, 1'b1, 2, 7); idle(3); word(6'b110000);
        end
        // reset active at the edge of the sixth bit: that word never completes
        for (k = 0; k < 4; k = k + 1) begin
            for (j = 0; j < 5; j = j + 1) cyc(1'b1, 1'b1, 0, 0);
            cyc(1'b1, 1'b1, 1, 3 + k); cyc(1'b1, 1'b0, 2, 5); idle(2); word(6'b001100);
        end
        // reset released with valid_a high all the time; the word boundary is measured from the 2nd edge
        for (k = 0; k < 6; k = k + 1) begin
            do_reset(1 + (k % 3), 1'b1, k[0]);
            for (j = 0; j < 20; j = j + 1) cyc(1'b1, (j % 5 == 0), 0, 0);
            idle(2);
        end
        // short reset pulses between edges (no edge in the pulse): ready_a falls at once, comes back at the next edge
        for (k = 1; k <= 15; k = k + 2) begin
            word(6'b110011);
            cyc(1'b1, 1'b1, 0, 0); cyc(1'b1, 1'b1, 3, k); cyc(1'b1, 1'b0, 0, 0); cyc(1'b1, 1'b1, 0, 0);
            word(6'b010110); idle(2);
        end
        // 5) random phases
        for (it = 0; it < 8; it = it + 1) begin
            if (it == 0)      begin rprob = 0;  vprob = 1000; end
            else if (it == 1) begin rprob = 4;  vprob = 1000; end
            else if (it == 2) begin rprob = 10; vprob = 700;  end
            else if (it == 3) begin rprob = 0;  vprob = 400;  end
            else if (it == 4) begin rprob = 30; vprob = 800;  end
            else if (it == 5) begin rprob = 0;  vprob = 120;  end
            else if (it == 6) begin rprob = 80; vprob = 900;  end
            else              begin rprob = 6;  vprob = 550;  end
            for (k = 0; k < 1500; k = k + 1) rcyc(rnd(1000) < vprob, rnd(2));
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 1'b0, 2, 5);
            idle(3);
        end
        word(6'b100101);
        idle(3);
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
