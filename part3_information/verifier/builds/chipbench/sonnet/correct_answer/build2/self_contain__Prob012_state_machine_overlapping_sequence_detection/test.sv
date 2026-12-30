`timescale 1ns/1ps
// Testbench: overlapping "1011" detector. Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B.
// Choices (see DECISIONS): the reset kind is not stated ("reset is active low") -> sample B is skipped in the cycle where
// reset is asserted, reset always spans >= 1 clock edge, no pulse without a clock edge.
// The bit that immediately follows a completed 1011 is never '1' (a '1' there would test the corner "1011 followed by
// another 1": true overlapping detectors and "go back to '10'" detectors differ there and the prompt only demonstrates
// overlap with 10110111); everything else, including overlapped matches such as 10110111, is applied and checked.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    reg  data;
    wire flag_r, flag_d;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    reg     mask_b  = 1'b0;
    integer nmatch  = 0;

    task automatic check(input isb);
        begin
            if (chk_en && !(isb && mask_b)) begin
                samples = samples + 1;
                if (flag_r !== flag_d) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b data=%b ref_flag=%b dut_flag=%b", $time, rst, data, flag_r, flag_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check(1'b0); end
    always @(negedge clk) begin #2; check(1'b1); end
    always @(posedge clk) if (chk_en && flag_r === 1'b1) nmatch = nmatch + 1;

    reg [31:0] rs = 32'h7A11DA7A;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; mask_b = 1'b0; end
    endtask

    reg [3:0] hist = 4'b0000;      // last 4 bits sampled outside reset
    // apply one data bit for the next clock edge (never a '1' right after a completed 1011)
    task automatic put(input b);
        reg bb;
        begin
            bb = b;
            if (hist == 4'b1011 && bb) bb = 1'b0;
            data = bb;
            step(1);
            hist = {hist[2:0], bb};
        end
    endtask

    // send 'len' bits of 'bits', MSB first
    task automatic send(input [63:0] bits, input integer len);
        integer q;
        begin
            for (q = len - 1; q >= 0; q = q - 1) put(bits[q]);
        end
    endtask

    task automatic do_reset(input integer edges);
        begin
            mask_b = 1'b1;
            rst = 1'b0;
            data = rnd(0) & 1;                    // data during reset is ignored
            step(edges);
            hist = 4'b0000;
            rst = 1'b1;
        end
    endtask

    integer i, k, r, bias;
    initial begin
        rst = 1'b0; data = 1'b1;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst = 1'b1;
        // directed patterns
        send(64'b1011, 4);           send(64'b0000, 4);
        send(64'b10110111, 8);       send(64'b0000, 4);        // the example: detected twice
        send(64'b1011011011, 10);    send(64'b000, 3);         // chain of overlapped matches
        send(64'b101011, 6);         send(64'b0, 2);
        send(64'b10110110, 8);       send(64'b00, 2);
        send(64'b0101011, 7);        send(64'b0, 2);
        send(64'b1010110, 7);        send(64'b0, 2);
        send(64'b1001, 4); send(64'b1010, 4); send(64'b0011, 4); send(64'b1101, 4); send(64'b0111, 4); send(64'b1111, 4);
        send(64'b10111, 5); send(64'b0, 1); send(64'b1011, 4); send(64'b1011, 4); send(64'b10, 2);   // 1 after accept is forced to 0
        send(64'b1011, 4); send(64'b0, 1); send(64'b1011, 4); send(64'b0, 1);
        send(64'b1100110, 7); send(64'b1011, 4);
        // all 8-bit words back to back
        for (i = 0; i < 256; i = i + 1) send(i, 8);
        // all 6-bit words separated by a '0' filler, reversed order
        for (i = 63; i >= 0; i = i - 1) begin send(i, 6); put(1'b0); end
        // reset at every FSM position (prefixes of 1011) and just after the pattern completed, then a pattern straight afterwards
        for (k = 0; k < 6; k = k + 1) begin
            case (k)
                0: send(64'b1, 1);
                1: send(64'b10, 2);
                2: send(64'b101, 3);
                3: send(64'b1011, 4);       // accept state just entered, flag about to rise
                4: send(64'b10110, 5);      // flag high now
                default: send(64'b101, 3);
            endcase
            do_reset(1 + (k % 3));
            send(64'b1, 1);                 // history before reset must not complete a pattern
            send(64'b0, 1);
            send(64'b1011, 4);              // real match starting at the (post-reset) 1
            send(64'b0, 2);
        end
        // history cleared by reset: 101 | reset | 1 0 0 0 -> no flag ; 1 | reset | 011 -> no flag
        send(64'b101, 3); do_reset(1); send(64'b1000, 4); send(64'b0, 2);
        send(64'b10, 2);  do_reset(2); send(64'b1100, 4); send(64'b0, 2);
        send(64'b1, 1);   do_reset(1); send(64'b0110, 4); send(64'b0, 2);
        send(64'b10, 2);  do_reset(1); send(64'b1100, 4); send(64'b1, 1); send(64'b0, 3);
        // random bit streams with different densities; occasional resets
        for (bias = 0; bias < 6; bias = bias + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                r = rnd(0) % 100;
                case (bias)
                    0: put(r < 50);
                    1: put(r < 65);
                    2: put(r < 35);
                    3: put(r < 80);
                    4: put(r < 50);
                    default: put(r < 58);
                endcase
                if ((rnd(0) % 300) == 0) do_reset(1 + rnd(0) % 3);
            end
        end
        step(5);
        if (nmatch < 50) $display("NOTE: only %0d matches seen", nmatch);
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
