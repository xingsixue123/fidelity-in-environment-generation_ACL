`timescale 1ns/1ps
// Testbench: data width converter 24->128 (valid-only handshakes). Group period = 16 valid inputs.
// Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B. rst_n is an explicitly asynchronous active-low reset:
// it is asserted in the middle of a cycle (effect checked at sample B) and also as pulses containing no clock edge.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg              rst_n;
    reg              valid_in;
    reg  [23:0]  data_in;
    wire             valid_out_r, valid_out_d;
    wire [127:0]  data_out_r, data_out_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_r), .data_out(data_out_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_d), .data_out(data_out_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({valid_out_r, data_out_r} !== {valid_out_d, data_out_d}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b vin=%b din=%h ref(v,d)=%b %h dut=%b %h", $time, rst_n, valid_in, data_in,
                                 valid_out_r, data_out_r, valid_out_d, data_out_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'hA5A5F00D;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    reg [31:0] tmp;
    task automatic newdata;
        begin tmp = rnd(0); data_in = tmp[23:0]; end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    // one cycle: valid_in = v, fresh random data (also when v=0)
    task automatic cyc(input v);
        begin valid_in = v; newdata; step(1); end
    endtask

    // exactly n valid inputs, separated by 'gap' idle cycles
    task automatic send(input integer n, input integer gap);
        integer a, g;
        begin
            for (a = 0; a < n; a = a + 1) begin
                cyc(1'b1);
                for (g = 0; g < gap; g = g + 1) cyc(1'b0);
            end
        end
    endtask

    task automatic do_reset(input integer edges);     // asynchronous assertion in the middle of a cycle
        begin rst_n = 1'b0; step(edges); rst_n = 1'b1; end
    endtask

    task automatic glitch;                              // reset pulse without any clock edge
        begin rst_n = 1'b0; #1; rst_n = 1'b1; end
    endtask

    integer i, k, mode, r, dens;
    initial begin
        rst_n = 1'b0; valid_in = 1'b1; data_in = 24'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);                                  // valid inputs during reset are ignored
        rst_n = 1'b1;
        send(16 * 6, 0);
        step(3);
        send(16 * 3 + 1, 0);
        step(2);
        send(16 * 3, 1);
        send(16 * 2, 2);
        for (i = 0; i < 10; i = i + 1) cyc(1'b0);          // valid_in low with changing data
        // all-ones / all-zeros data
        valid_in = 1'b1; data_in = {24{1'b1}}; step(16 * 2 + 1);
        valid_in = 1'b1; data_in = {24{1'b0}}; step(16 * 2 + 1);
        // asynchronous reset after k inputs of a group (k = 0 .. period+1), then a few full groups
        for (k = 0; k <= 16 + 1; k = k + 1) begin
            send(k, 0);
            valid_in = 1'b1; newdata; do_reset(1 + (k % 3));            // valid_in stays high in reset -> ignored
            send(16 * 2 + 1, 0);
            cyc(1'b0);
        end
        // reset while valid_out is high (the input that completes an output, then reset in the following cycle)
        for (k = 0; k < 16; k = k + 1) begin
            send(k + 16, 0);
            valid_in = 1'b0; do_reset(1);
            send(16 + 1, 1);
        end
        // reset pulses that contain no clock edge
        for (k = 0; k <= 16 + 1; k = k + 1) begin
            send(k, 1);
            glitch; step(1);
            send(16 * 2 + 1, 0);
            cyc(1'b0);
        end
        for (k = 0; k < 16; k = k + 1) begin
            send(16 + k, 0);
            glitch; valid_in = 1'b0; step(2);
            send(16 + 1, 0);
        end
        // random valid densities
        for (mode = 0; mode < 8; mode = mode + 1) begin
            case (mode)
                0: dens = 100; 1: dens = 90; 2: dens = 75; 3: dens = 50;
                4: dens = 30;  5: dens = 15; 6: dens = 60; default: dens = 100;
            endcase
            for (i = 0; i < 800; i = i + 1) begin
                r = rnd(0) % 100;
                valid_in = (r < dens);
                newdata;
                if ((rnd(0) % 300) == 0)      begin rst_n = 1'b0; step(1 + rnd(0) % 3); rst_n = 1'b1; valid_in = rnd(0) & 1; newdata; step(1); end
                else if ((rnd(0) % 500) == 0) begin glitch; step(1); end
                else step(1);
            end
        end
        step(5);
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
