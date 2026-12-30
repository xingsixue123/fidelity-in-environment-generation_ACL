`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (data/data_valid at +6, reset at a chosen offset); outputs are sampled at +1.5,
// +5.5, +8.5, +12.5, +15.5 and +19.5 after each posedge.
//
// The spec does not say whether the reset is synchronous or asynchronous.  Reset assertions
// therefore always span at least one clock edge, and match is not compared between the
// assertion of rst_n and the first clock edge that sees it low (a synchronous reset may
// still show the old state there).  From that edge on match must be 0 while rst_n is low.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg rst_n, data, data_valid;
    wire match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h0d1ceb04;
    integer rprob   = 0;
    integer vprob   = 1000;     // per-mille probability that a random cycle has data_valid=1
    integer hold_left = 0;
    reg     known   = 1'b0;
    reg     edge_since_low = 1'b0;

    always @(negedge rst_n) edge_since_low <= 1'b0;
    always @(posedge clk) if (rst_n === 1'b0) edge_since_low <= 1'b1;

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    task chk;
        begin
            if (known && !(rst_n === 1'b0 && !edge_since_low)) begin
                samples = samples + 1;
                if (match_ref !== match_dut) begin
                    errors = errors + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b ref=%b dut=%b", $time, rst_n, data, data_valid,
                                 match_ref, match_dut);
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

    // rm: 0 = rst_n unchanged, 1 = assert at +roff, 2 = release at +roff
    task cyc(input d, input v, input [1:0] rm, input integer roff);
        integer t;
        begin
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) begin data = d; data_valid = v; end
                if (rm == 1 && t == roff) rst_n = 1'b0;
                if (rm == 2 && t == roff) rst_n = 1'b1;
            end
            @(posedge clk);
        end
    endtask

    // random-reset cycle: a reset lasts at least one edge; random duration
    task rcyc(input d, input v);
        integer ro;
        begin
            ro = 1 + rnd(18);
            if (rst_n === 1'b0) begin
                if (hold_left > 0) begin hold_left = hold_left - 1; cyc(d, v, 0, 0); end
                else cyc(d, v, 2, ro);
            end else if (rnd(1000) < rprob) begin
                hold_left = rnd(3);
                cyc(d, v, 1, ro);
            end else cyc(d, v, 0, 0);
        end
    endtask

    // reset spanning n clock edges, released at +4; (d,v) of the releasing cycle are the first inputs seen
    task do_reset(input integer n, input d, input v);
        integer i;
        begin
            cyc(rnd(2), rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), rnd(2), 0, 0);
            cyc(d, v, 2, 4);
        end
    endtask

    // n valid bits of vec, MSB first
    task vb(input [63:0] vec, input integer n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) cyc(vec[i], 1'b1, 0, 0);
        end
    endtask

    // n valid bits, each preceded by 0..mg invalid cycles carrying random data
    task vbg(input [63:0] vec, input integer n, input integer mg);
        integer i, g;
        begin
            for (i = n - 1; i >= 0; i = i - 1) begin
                g = rnd(mg + 1);
                while (g > 0) begin cyc(rnd(2), 1'b0, 0, 0); g = g - 1; end
                cyc(vec[i], 1'b1, 0, 0);
            end
        end
    endtask

    task inv(input integer n, input d);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(d, 1'b0, 0, 0);
        end
    endtask

    integer k, it, r, j, nb, m;
    reg [31:0] w;

    initial begin
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
        @(posedge clk);
        cyc(1'b0, 1'b1, 0, 0);
        cyc(1'b1, 1'b1, 0, 0);
        cyc(1'b0, 1'b0, 0, 0);
        cyc(1'b1, 1'b1, 2, 3);                    // release; first valid bit seen = 1
        vb(5'b1_0110, 5);                         // junk 1, then 0110 -> match
        vb(16'b1111_1111_1111_1111, 4);

        // 1) plain detections, back-to-back and overlapped forms
        vb(4'b0110, 4); inv(0, 0); vb(4'b1111, 4);
        vb(12'b0110_0110_0110, 12); vb(4'b1111, 4);
        vb(7'b0110110, 7); vb(4'b1111, 4);                 // second would need the shared last 0: none
        vb(8'b0110_0110, 8); vb(4'b1111, 4);               // second starts right after the first
        vb(9'b0110_0_0110, 9); vb(4'b1111, 4);
        vb(11'b0110_1_1_0110, 11); vb(4'b1111, 4);
        // 2) prefix / failure transitions
        vb(7'b0100110, 7); vb(7'b0010110, 7); vb(9'b001011110, 9); vb(8'b01010110, 8);
        vb(6'b011110, 6); vb(8'b01110110, 8); vb(9'b011101110, 9); vb(5'b01111, 5);
        vb(8'b00110000, 8); vb(8'b01100110, 8); vb(4'b1111, 4);
        // 3) data_valid low: ignored cycles (garbage data) anywhere inside and around the sequence
        for (m = 0; m < 16; m = m + 1) begin
            vbg(4'b0110, 4, 3); inv(2, m[0]); vb(4'b1111, 4);
        end
        for (k = 0; k < 4; k = k + 1) begin
            // gaps with fixed data values: all four sequences invalid in the middle
            cyc(1'b0, 1'b1, 0, 0); inv(1 + k, 1'b0); cyc(1'b1, 1'b1, 0, 0); inv(1 + k, 1'b1);
            cyc(1'b1, 1'b1, 0, 0); inv(1 + k, 1'b0); cyc(1'b0, 1'b1, 0, 0);       // 0 1 1 0 with gaps -> match
            inv(1, 1'b0); vb(4'b1110, 4);                                           // restart: no second match
        end
        // 4) the accept cycle: invalid -> restart from scratch ("0110 x 110" must not match again)
        vb(4'b0110, 4); inv(1, 1'b0); vb(3'b110, 3); vb(4'b1111, 4);
        vb(4'b0110, 4); inv(1, 1'b1); vb(3'b110, 3); vb(4'b1111, 4);
        vb(4'b0110, 4); inv(3, 1'b0); vb(3'b110, 3); vb(4'b1111, 4);
        //    valid 0 in the accept cycle starts a new sequence: 0110 0110 and 0110 0 110
        vb(8'b0110_0110, 8); vb(4'b1111, 4);
        vb(4'b0110, 4); vb(4'b0, 1); inv(2, 1'b1); vb(3'b110, 3); vb(4'b1111, 4);
        vb(4'b0110, 4); vb(4'b1, 1); vb(4'b0110, 4); vb(4'b1111, 4);                  // valid 1 in accept cycle
        // 5) all 10-bit valid strings through a window (LFSR over 9 bits, period 511)
        w = 9'h0b5;
        for (k = 0; k < 1100; k = k + 1) begin
            r = w[8] ^ w[4];
            w = {w[7:0], r[0]};
            cyc(r[0], 1'b1, 0, 0);
        end
        // 6) resets: partial sequences, accept state, with/without valid data around
        vb(3'b011, 3); do_reset(1, 1'b0, 1'b1); vb(3'b110, 3); vb(4'b1111, 4);      // 011 | rst | 0 110 ... -> 0110 after reset: yes at the end
        vb(3'b011, 3); do_reset(2, 1'b1, 1'b1); vb(4'b0, 1); vb(4'b1111, 4);        // 011 | rst | 1 0 : no
        vb(3'b011, 3); do_reset(1, 1'b1, 1'b0); vb(2'b10, 2); vb(4'b1111, 4);
        vb(4'b0110, 4); do_reset(1, 1'b1, 1'b1); vb(4'b1111, 4);                      // reset in the accept state
        vb(4'b0110, 4); cyc(1'b1, 1'b1, 0, 0); do_reset(2, 1'b0, 1'b1); vb(3'b110, 3); vb(4'b1111, 4);
        for (k = 1; k <= 17; k = k + 4) begin
            vb(4'b0110, 4); cyc(1'b0, 1'b1, 1, k); cyc(1'b1, 1'b1, 0, 0); cyc(1'b1, 1'b0, 2, 8); vb(4'b1111, 4);
            vb(3'b011, 3); cyc(1'b0, 1'b1, 1, k); cyc(1'b0, 1'b1, 2, 5); vb(4'b1111, 4);
        end
        //    full sequence while in reset must not be detected
        do_reset(6, 1'b1, 1'b1);
        cyc(1'b0, 1'b1, 1, 3); vb(8'b0110_0110, 8); cyc(1'b0, 1'b1, 2, 4); vb(4'b1111, 4);
        // 7) random phases: different valid densities and reset rates
        for (it = 0; it < 8; it = it + 1) begin
            if (it == 0)      begin rprob = 0;  vprob = 1000; end
            else if (it == 1) begin rprob = 4;  vprob = 1000; end
            else if (it == 2) begin rprob = 10; vprob = 700;  end
            else if (it == 3) begin rprob = 0;  vprob = 500;  end
            else if (it == 4) begin rprob = 30; vprob = 800;  end
            else if (it == 5) begin rprob = 0;  vprob = 250;  end
            else if (it == 6) begin rprob = 60; vprob = 900;  end
            else              begin rprob = 5;  vprob = 600;  end
            for (k = 0; k < 700; k = k + 1) begin
                r = rnd(10);
                if (r < 4) begin
                    // inject the sequence 0110 with random gaps
                    w = 4'b0110;
                    for (nb = 3; nb >= 0; nb = nb - 1) begin
                        while (rnd(1000) >= vprob) rcyc(rnd(2), 1'b0);
                        rcyc(w[nb], 1'b1);
                    end
                end else if (r < 6) begin
                    // near miss: one bit flipped
                    w = 4'b0110 ^ (4'd1 << rnd(4));
                    for (nb = 3; nb >= 0; nb = nb - 1) begin
                        while (rnd(1000) >= vprob) rcyc(rnd(2), 1'b0);
                        rcyc(w[nb], 1'b1);
                    end
                end else begin
                    j = 1 + rnd(8);
                    for (nb = 0; nb < j; nb = nb + 1) rcyc(rnd(2), (rnd(1000) < vprob));
                end
            end
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 1'b1, 2, 5);
            vb(4'b1111, 4);
        end
        vb(4'b1111, 4);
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
