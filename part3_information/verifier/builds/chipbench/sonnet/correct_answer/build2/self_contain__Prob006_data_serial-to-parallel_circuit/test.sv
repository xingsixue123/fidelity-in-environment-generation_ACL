`timescale 1ns/1ps
// Testbench: 1-bit -> 6-bit serial-to-parallel converter. Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg       valid_a;
    reg       data_a;
    wire      ready_a_r, ready_a_d, valid_b_r, valid_b_d;
    wire [5:0] data_b_r, data_b_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({ready_a_r, valid_b_r, data_b_r} !== {ready_a_d, valid_b_d, data_b_d}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b va=%b da=%b ref(rdy,vb,db)=%b %b %b dut=%b %b %b", $time, rst_n, valid_a, data_a,
                                 ready_a_r, valid_b_r, data_b_r, ready_a_d, valid_b_d, data_b_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h9E3779B9;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // present one input cycle
    task automatic put(input v, input d);
        begin valid_a = v; data_a = d; step(1); end
    endtask

    // send a 6-bit word serially, LSB first; gap = idle cycles (valid low, garbage data) between bits
    task automatic send_word(input [5:0] w, input integer gap);
        integer b, g;
        begin
            for (b = 0; b < 6; b = b + 1) begin
                put(1'b1, w[b]);
                for (g = 0; g < gap; g = g + 1) put(1'b0, rnd(0) & 1);
            end
        end
    endtask

    task automatic do_reset(input integer edges);   // async assert mid-cycle, hold across edges
        begin rst_n = 1'b0; step(edges); rst_n = 1'b1; end
    endtask

    integer i, j, k, r, mode;
    reg [5:0] w;
    initial begin
        rst_n = 1'b0; valid_a = 1'b1; data_a = 1'b1;     // inputs presented during reset must be ignored
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        // release with valid_a=1: the first edge after release finds ready_a low -> bit not received
        rst_n = 1'b1; valid_a = 1'b1; data_a = 1'b1; step(1);
        // continue with a clean word of 6 bits (the dropped bit must not count)
        send_word(6'b101100, 0);
        send_word(6'b010011, 0);
        put(1'b0, 1'b0); put(1'b0, 1'b1);
        // all 64 words, back-to-back and with gaps
        for (i = 0; i < 64; i = i + 1) send_word(i[5:0], 0);
        for (i = 0; i < 64; i = i + 1) send_word(i[5:0] ^ 6'h2a, i % 4);
        // valid_a low with changing data must not be received
        for (i = 0; i < 20; i = i + 1) put(1'b0, i[0]);
        // reset in the middle of a word at every bit position (async, mid-cycle)
        for (k = 0; k < 6; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) put(1'b1, 1'b1);
            rst_n = 1'b0; valid_a = 1'b1; data_a = 1'b1; step(1 + (k % 2));    // inputs during reset ignored
            rst_n = 1'b1; valid_a = 1'b1; data_a = 1'b0; step(1);              // dropped: ready_a still low
            send_word(6'b001010 ^ k[5:0], 0);
            send_word(6'b110101, 1);
        end
        // reset right after the 6th bit (valid_b high, data_b nonzero)
        send_word(6'b111111, 0); do_reset(1); send_word(6'b100001, 0);
        send_word(6'b111110, 0); put(1'b0, 1'b0); rst_n = 1'b0; step(1); rst_n = 1'b1; put(1'b0, 1'b0); put(1'b0, 1'b0);
        // reset pulse that contains no clock edge: partial word discarded, ready_a low until next edge
        for (k = 0; k < 6; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) put(1'b1, 1'b1);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            valid_a = 1'b1; data_a = 1'b1; step(1);                           // dropped (ready_a low)
            send_word(6'b010110 ^ (k << 1), 0);
        end
        rst_n = 1'b0; #1; rst_n = 1'b1; valid_a = 1'b0; step(3);
        send_word(6'b110011, 0);
        // random traffic with different valid densities, occasional resets
        for (mode = 0; mode < 8; mode = mode + 1) begin
            for (i = 0; i < 700; i = i + 1) begin
                r = rnd(0) % 100;
                case (mode % 4)
                    0: valid_a = 1'b1;
                    1: valid_a = (r < 75);
                    2: valid_a = (r < 50);
                    default: valid_a = (r < 20);
                endcase
                data_a = rnd(0) & 1;
                if ((rnd(0) % 400) == 0) begin
                    rst_n = 1'b0; step(1 + rnd(0) % 3); rst_n = 1'b1;
                    valid_a = rnd(0) & 1; data_a = rnd(0) & 1; step(1);
                end else if ((rnd(0) % 800) == 0) begin
                    rst_n = 1'b0; #1; rst_n = 1'b1; step(1);
                end else
                    step(1);
            end
        end
        step(5);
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
