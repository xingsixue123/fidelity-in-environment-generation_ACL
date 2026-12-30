`timescale 1ns/1ps
// Clock period 20 ns, posedge at 10, 30, ...  Inputs change at integer offsets after a
// posedge (valid_a/data_in at +6, ready_b at a varying offset, reset at a chosen offset);
// outputs are sampled at +1.5, +5.5, +8.5, +12.5, +15.5 and +19.5 after each posedge.
//
// Open points of the spec and how they are handled:
//  * reset style is not specified: reset assertions always span at least one clock edge and
//    nothing is compared between the assertion and the first clock edge that sees it;
//  * during reset only valid_b (must be 0) is compared; ready_a is not (its reset value is not
//    specified), data_out is compared only once an input has been accepted after the reset
//    (the reset value of the running sum is not specified).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg       rst_n, valid_a, ready_b;
    reg [7:0] data_in;
    wire       ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [9:0] data_out_r, data_out_d;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(data_out_r));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(data_out_d));

    integer errors  = 0;
    integer samples = 0;
    integer nprint  = 0;
    integer seed    = 32'h7acc7007;
    integer rprob   = 0;
    integer hold_left = 0;
    reg     known   = 1'b0;
    reg     edge_since_low = 1'b0;
    reg     dvalid  = 1'b0;      // an input has been accepted since the last reset

    always @(negedge rst_n) begin
        edge_since_low <= 1'b0;
        dvalid = 1'b0;
    end
    always @(posedge clk) begin
        if (rst_n === 1'b0) edge_since_low <= 1'b1;
        else if (valid_a === 1'b1 && ready_a_r === 1'b1) dvalid = 1'b1;   // pre-edge values (NBAs not yet applied)
    end

    function integer rnd(input integer n);
        begin
            rnd = {$random(seed)} % n;
        end
    endfunction

    reg bad;
    task chk;
        begin
            if (known && !(rst_n === 1'b0 && !edge_since_low)) begin
                samples = samples + 1;
                bad = (valid_b_r !== valid_b_d);
                if (rst_n === 1'b1) begin
                    if (ready_a_r !== ready_a_d) bad = 1'b1;
                    if (dvalid && (data_out_r !== data_out_d)) bad = 1'b1;
                end
                if (bad) begin
                    errors = errors + 1;
                    if (nprint < 10) begin
                        nprint = nprint + 1;
                        $display("MISMATCH t=%0t rst_n=%b va=%b rb=%b din=%0d ref(ra,vb,do)=%b %b %0d dut=%b %b %0d", $time, rst_n, valid_a, ready_b, data_in,
                                 ready_a_r, valid_b_r, data_out_r, ready_a_d, valid_b_d, data_out_d);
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
    task cyc(input v, input [7:0] d, input rb, input [1:0] rm, input integer roff);
        integer t, tr;
        begin
            case (rnd(7))
                0: tr = 2;
                1: tr = 9;
                2: tr = 13;
                3: tr = 17;
                default: tr = 6;
            endcase
            for (t = 1; t <= 19; t = t + 1) begin
                #1;
                if (t == 6) begin valid_a = v; data_in = d; end
                if (t == tr) ready_b = rb;
                if (rm == 1 && t == roff) rst_n = 1'b0;
                if (rm == 2 && t == roff) rst_n = 1'b1;
            end
            @(posedge clk);
        end
    endtask

    function [7:0] rdata(input integer dummy);
        integer q;
        begin
            q = rnd(8);
            if (q == 0) rdata = 8'hff;
            else if (q == 1) rdata = 8'h00;
            else if (q == 2) rdata = 8'h80 + rnd(2);
            else if (q == 3) rdata = rnd(4);
            else rdata = rnd(256);
        end
    endfunction

    task rcyc(input v, input [7:0] d, input rb);
        integer ro;
        begin
            ro = 1 + rnd(18);
            if (rst_n === 1'b0) begin
                if (hold_left > 0) begin hold_left = hold_left - 1; cyc(v, d, rb, 0, 0); end
                else cyc(v, d, rb, 2, ro);
            end else if (rnd(1000) < rprob) begin
                hold_left = rnd(3);
                cyc(v, d, rb, 1, ro);
            end else cyc(v, d, rb, 0, 0);
        end
    endtask

    // reset spanning n clock edges; (v,d,rb) of the releasing cycle are the first inputs seen
    task do_reset(input integer n, input v, input [7:0] d, input rb);
        integer i;
        begin
            cyc(rnd(2), rdata(0), rnd(2), 1, 3);
            for (i = 1; i < n; i = i + 1) cyc(rnd(2), rdata(0), rnd(2), 0, 0);
            cyc(v, d, rb, 2, 4);
        end
    endtask

    // n cycles, valid_a=1 with data from a counter, ready_b fixed
    task stream(input integer n, input rb, input [7:0] d0, input [7:0] step);
        integer i;
        reg [7:0] dd;
        begin
            dd = d0;
            for (i = 0; i < n; i = i + 1) begin
                cyc(1'b1, dd, rb, 0, 0);
                dd = dd + step;
            end
        end
    endtask

    task gap(input integer n, input rb);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cyc(1'b0, rdata(0), rb, 0, 0);
        end
    endtask

    integer k, it, r, j, vp, bp, m;

    initial begin
        rst_n = 1'b0; valid_a = 1'b0; ready_b = 1'b0; data_in = 8'd0;
        @(posedge clk);
        cyc(1'b1, 8'd7, 1'b0, 0, 0);
        cyc(1'b1, 8'd9, 1'b1, 0, 0);
        cyc(1'b0, 8'd1, 1'b0, 0, 0);
        cyc(1'b1, 8'd5, 1'b1, 2, 3);                        // release
        // 1) full speed: valid_a and ready_b high all the time (no bubbles), sum of 4 values per pulse
        stream(40, 1'b1, 8'd1, 8'd1);
        stream(24, 1'b1, 8'd250, 8'd1);                     // wrap of the 8-bit data values
        stream(16, 1'b1, 8'hff, 8'd0);                      // 4 * 255 = 1020 (10-bit result)
        stream(12, 1'b1, 8'h00, 8'd0);
        stream(16, 1'b1, 8'h80, 8'd0);
        gap(3, 1'b1);
        // 2) consumer never ready: one group is accepted, then everything stalls; data_out frozen
        stream(12, 1'b0, 8'd10, 8'd3);
        cyc(1'b1, 8'd99, 1'b1, 0, 0);                       // consumer takes the result; this input is accepted at the same edge
        stream(3, 1'b0, 8'd20, 8'd1);                       // second group completes
        stream(5, 1'b0, 8'd30, 8'd1);                       // stalled again
        cyc(1'b0, 8'd0, 1'b1, 0, 0);                        // transfer without input
        gap(2, 1'b0);
        stream(4, 1'b0, 8'd40, 8'd1);
        gap(3, 1'b1);
        // 3) ready_b toggling every cycle with valid_a=1 / and with valid_a=0
        for (k = 0; k < 40; k = k + 1) cyc(1'b1, 8'd3 * k[7:0] + 8'd1, k[0], 0, 0);
        for (k = 0; k < 40; k = k + 1) cyc(1'b1, 8'd5 * k[7:0] + 8'd2, ~k[0], 0, 0);
        for (k = 0; k < 24; k = k + 1) cyc(k[0], 8'd7 * k[7:0] + 8'd2, k[1], 0, 0);
        gap(3, 1'b1);
        // 4) groups with idle gaps in valid_a; invalid cycles carry garbage data
        for (k = 0; k < 30; k = k + 1) begin
            cyc(1'b1, rdata(0), 1'b1, 0, 0); gap(k % 3, 1'b1);
            cyc(1'b1, rdata(0), 1'b1, 0, 0); gap(k % 4, 1'b0);
            cyc(1'b1, rdata(0), 1'b0, 0, 0); gap(k % 2, 1'b1);
            cyc(1'b1, rdata(0), 1'b1, 0, 0); gap(k % 5, k[0]);
        end
        // 5) consumer delay of 1..8 cycles after valid_b rises
        for (k = 1; k <= 8; k = k + 1) begin
            stream(4, 1'b0, 8'd100 + k[7:0], 8'd1);
            stream(k, 1'b0, 8'd1, 8'd1);                    // inputs offered while stalled (ignored)
            cyc(1'b1, 8'd200, 1'b1, 0, 0);                  // release + first input of the next group
            stream(3, 1'b1, 8'd33, 8'd1);
            gap(1, 1'b1);
        end
        // 6) resets: mid-group, with an output pending, right after a group, with full-speed streams
        for (k = 0; k <= 4; k = k + 1) begin
            for (m = 0; m < 3; m = m + 1) begin
                stream(4, 1'b1, 8'd1, 8'd1);
                stream(k, 1'b1, 8'd50, 8'd1);                                  // k inputs of the next group
                if (m == 0) do_reset(1, 1'b1, 8'd60, 1'b1);
                else if (m == 1) do_reset(2, 1'b1, 8'd60, 1'b0);
                else do_reset(3, 1'b0, 8'd60, 1'b1);
                stream(10, 1'b1, 8'd70, 8'd1);                                 // groups restart from zero after the reset
                gap(2, 1'b1);
            end
        end
        for (k = 1; k <= 17; k = k + 2) begin
            stream(4, 1'b0, 8'd5, 8'd5);                                       // output pending (ready_b=0)
            cyc(1'b1, 8'd8, 1'b0, 1, k); cyc(1'b1, 8'd9, 1'b0, 2, 8);         // reset with output pending
            stream(8, 1'b1, 8'd11, 8'd11);
            stream(2, 1'b1, 8'd1, 8'd1); cyc(1'b1, 8'd2, 1'b1, 1, k); cyc(1'b0, 8'd2, 1'b1, 0, 0); cyc(1'b1, 8'd1, 1'b1, 2, 5);
            stream(9, 1'b1, 8'd13, 8'd1);
        end
        //   inputs offered while in reset must not count
        do_reset(6, 1'b1, 8'd3, 1'b1);
        stream(8, 1'b1, 8'd3, 8'd1);
        // 7) random phases
        for (it = 0; it < 10; it = it + 1) begin
            case (it)
                0: begin vp = 1000; bp = 1000; rprob = 0;  end
                1: begin vp = 1000; bp = 500;  rprob = 0;  end
                2: begin vp = 700;  bp = 700;  rprob = 6;  end
                3: begin vp = 500;  bp = 300;  rprob = 0;  end
                4: begin vp = 900;  bp = 100;  rprob = 15; end
                5: begin vp = 250;  bp = 800;  rprob = 0;  end
                6: begin vp = 1000; bp = 900;  rprob = 40; end
                7: begin vp = 800;  bp = 50;   rprob = 0;  end
                8: begin vp = 600;  bp = 600;  rprob = 5;  end
                default: begin vp = 1000; bp = 1000; rprob = 3; end
            endcase
            for (k = 0; k < 1100; k = k + 1) rcyc(rnd(1000) < vp, rdata(0), rnd(1000) < bp);
            rprob = 0;
            if (rst_n === 1'b0) cyc(1'b0, 8'd0, 1'b1, 2, 5);
            gap(2, 1'b1);
            stream(8, 1'b1, 8'd1, 8'd1);
        end
        gap(3, 1'b1);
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
