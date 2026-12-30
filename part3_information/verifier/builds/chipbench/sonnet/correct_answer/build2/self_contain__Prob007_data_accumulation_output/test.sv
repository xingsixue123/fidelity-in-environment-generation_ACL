`timescale 1ns/1ps
// Testbench: 4-input accumulator with valid/ready on both sides. Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B.
// The prompt does not say whether rst_n is synchronous or asynchronous and does not give the value of data_out after reset:
//  - sample B of a cycle in which reset is asserted is not compared (a synchronous design reacts only at the next edge),
//  - reset pulses always span at least one clock edge,
//  - data_out is compared only after the first input accepted since the last reset (before that it is don't care).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [7:0] data_in;
    reg        valid_a, ready_b;
    wire       ready_a_r, ready_a_d, valid_b_r, valid_b_d;
    wire [9:0] data_out_r, data_out_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(data_out_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(data_out_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    reg     mask_b  = 1'b0;      // reset asserted in this cycle -> skip sample B
    reg     dk      = 1'b0;      // data_out defined (an input was accepted since reset)

    // dk bookkeeping at every clock edge (pre-edge values are seen here)
    always @(posedge clk) begin
        if (!rst_n) dk = 1'b0;
        else if (valid_a && ready_a_r) dk = 1'b1;
    end

    task automatic check(input isb);
        begin
            if (chk_en && !(isb && mask_b)) begin
                samples = samples + 1;
                if ({ready_a_r, valid_b_r, (dk ? data_out_r : 10'd0)} !== {ready_a_d, valid_b_d, (dk ? data_out_d : 10'd0)}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b va=%b rb=%b din=%0d ref(ra,vb,do)=%b %b %0d dut=%b %b %0d", $time, rst_n, valid_a, ready_b, data_in,
                                 ready_a_r, valid_b_r, data_out_r, ready_a_d, valid_b_d, data_out_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check(1'b0); end
    always @(negedge clk) begin #2; check(1'b1); end

    reg [31:0] rs = 32'hC0FFEE11;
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

    task automatic cyc(input va, input rb, input [7:0] d);
        begin valid_a = va; ready_b = rb; data_in = d; step(1); end
    endtask

    task automatic do_reset(input integer edges);
        begin
            mask_b = 1'b1; dk = 1'b0;
            rst_n = 1'b0;
            step(edges);
            rst_n = 1'b1;
        end
    endtask

    integer i, j, k, pv, pr, r;
    reg [7:0] d;
    initial begin
        rst_n = 1'b0; valid_a = 1'b1; ready_b = 1'b1; data_in = 8'hAA;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);                                  // inputs during reset are ignored
        rst_n = 1'b1;
        // full speed, downstream always ready
        for (i = 0; i < 20; i = i + 1) cyc(1'b1, 1'b1, 8'hFF);
        for (i = 0; i < 20; i = i + 1) cyc(1'b1, 1'b1, i * 13 + 5);
        for (i = 0; i < 8;  i = i + 1) cyc(1'b1, 1'b1, 8'h00);
        // downstream blocked after the first group: inputs must not be accepted while valid_b && !ready_b
        for (i = 0; i < 4;  i = i + 1) cyc(1'b1, 1'b0, 8'h80 + i);
        for (i = 0; i < 12; i = i + 1) cyc(1'b1, 1'b0, 8'hF0 + i);         // blocked, data changing
        cyc(1'b0, 1'b1, 8'h11);                                            // consume with valid_a low
        for (i = 0; i < 4;  i = i + 1) cyc(1'b1, 1'b1, 8'h40 + i);        // next group at full speed
        // ready_b rises at the same edge as the first input of the next group
        for (i = 0; i < 4;  i = i + 1) cyc(1'b1, 1'b0, 8'h20 + i);
        cyc(1'b0, 1'b0, 8'h00); cyc(1'b0, 1'b0, 8'h00);
        cyc(1'b1, 1'b1, 8'hC3);
        for (i = 0; i < 7;  i = i + 1) cyc(1'b1, 1'b1, 8'h01 + i);
        // ready_b high while valid_b is low: no effect; valid_a gaps
        for (i = 0; i < 12; i = i + 1) cyc(i[0], 1'b1, 8'h55 + i);
        // reset in the middle of a group, at every position, also while the output is pending
        for (k = 0; k < 4; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1'b1, 1'b1, 8'hF0 + j);
            do_reset(1 + (k % 2));
            for (j = 0; j < 9; j = j + 1) cyc(1'b1, 1'b1, 8'h31 * (j + 1));
        end
        for (j = 0; j < 4; j = j + 1) cyc(1'b1, 1'b0, 8'hEE);              // valid_b pending, ready_b low
        valid_a = 1'b1; ready_b = 1'b0; do_reset(1);
        for (j = 0; j < 9; j = j + 1) cyc(1'b1, 1'b1, 8'h12 + j);
        for (j = 0; j < 4; j = j + 1) cyc(1'b1, 1'b0, 8'hEE);
        valid_a = 1'b0; ready_b = 1'b1; do_reset(2);
        for (j = 0; j < 9; j = j + 1) cyc(1'b1, 1'b1, 8'h12 + j);
        // random traffic: all combinations of valid_a / ready_b densities, occasional resets
        for (pv = 0; pv < 4; pv = pv + 1) begin
            for (pr = 0; pr < 4; pr = pr + 1) begin
                for (i = 0; i < 450; i = i + 1) begin
                    r = rnd(0) % 100;
                    case (pv) 0: valid_a = 1'b1; 1: valid_a = (r < 80); 2: valid_a = (r < 45); default: valid_a = (r < 15); endcase
                    r = rnd(0) % 100;
                    case (pr) 0: ready_b = 1'b1; 1: ready_b = (r < 75); 2: ready_b = (r < 35); default: ready_b = (r < 10); endcase
                    d = rnd(0);
                    if ((rnd(0) % 5) == 0) d = (rnd(0) & 1) ? 8'hFF : 8'h00;
                    data_in = d;
                    if ((rnd(0) % 350) == 0) do_reset(1 + rnd(0) % 3);
                    else step(1);
                end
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
