`timescale 1ns/1ps
// Testbench: 3-input minimum with two cycles of latency, asynchronous active-low reset.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n = 1'b0;
    reg [7:0] a = 8'd0, b = 8'd0, c = 8'd0;
    wire [7:0] d_ref, d_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    integer errors  = 0;
    integer samples = 0;
    integer edges   = 0;
    always @(posedge clk) edges <= edges + 1;

    task automatic check;
        begin
            if (edges >= 1) begin
                samples = samples + 1;
                if (d_ref !== d_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d c=%0d ref d=%0d dut d=%0d", $time, rst_n, a, b, c, d_ref, d_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h510E527F;
    function automatic [31:0] rnd();
        begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic drive(input r, input [7:0] va, input [7:0] vb, input [7:0] vc);
        begin
            @(posedge clk); #3;
            rst_n = r; a = va; b = vb; c = vc;
        end
    endtask

    integer i, j, k;
    reg [31:0] x;
    initial begin
        // reset with changing inputs (must be ignored)
        drive(0, 8'd10, 8'd20, 8'd30);
        drive(0, 8'd1, 8'd2, 8'd3);
        drive(0, 8'd9, 8'd8, 8'd7);
        // release between edges; two-cycle latency visible with distinct values every cycle
        drive(1, 8'd50, 8'd60, 8'd70);
        drive(1, 8'd91, 8'd45, 8'd88);
        drive(1, 8'd33, 8'd77, 8'd22);
        drive(1, 8'd200, 8'd201, 8'd199);
        drive(1, 8'd5, 8'd255, 8'd255);
        drive(1, 8'd255, 8'd4, 8'd255);
        drive(1, 8'd255, 8'd255, 8'd3);
        drive(1, 8'd0, 8'd0, 8'd0);
        drive(1, 8'd255, 8'd255, 8'd255);
        drive(1, 8'd128, 8'd127, 8'd129);
        drive(1, 8'd127, 8'd128, 8'd0);
        // each position of the minimum, equal values, constant values
        for (i = 0; i < 3; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin
                x = rnd();
                drive(1, (i == 0) ? x[7:0] % 100 : 8'd100 + x[15:8] % 100, (i == 1) ? x[23:16] % 100 : 8'd100 + x[31:24] % 100,
                      (i == 2) ? x[7:0] % 100 : 8'd100 + x[15:8] % 100);
            end
        for (j = 0; j < 8; j = j + 1) drive(1, 8'd77, 8'd77, 8'd77);
        // asynchronous reset in the middle of the cycle, held over one or more edges
        for (k = 1; k <= 4; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) begin x = rnd(); drive(1, x[7:0], x[15:8], x[23:16]); end
            x = rnd(); drive(0, x[7:0] | 8'h80, x[15:8] | 8'h80, x[23:16] | 8'h80);
            for (j = 1; j < k; j = j + 1) begin x = rnd(); drive(0, x[7:0], x[15:8], x[23:16]); end
            x = rnd(); drive(1, 8'd9 + x[2:0], 8'd40 + x[5:3], 8'd90 + x[7:6]);
            for (j = 0; j < 5; j = j + 1) begin x = rnd(); drive(1, x[7:0], x[15:8], x[23:16]); end
        end
        // short reset pulses without any clock edge inside (asynchronous reset must still clear the pipeline)
        for (k = 0; k < 6; k = k + 1) begin
            for (j = 0; j < 3; j = j + 1) begin x = rnd(); drive(1, 8'd1 + x[2:0], 8'd2 + x[5:3], 8'd3 + x[7:6]); end
            rst_n = 1'b0; #1; rst_n = 1'b1;
            for (j = 0; j < 4; j = j + 1) begin x = rnd(); drive(1, 8'd10 + x[7:0] % 100, 8'd20 + x[15:8] % 100, 8'd30 + x[23:16] % 100); end
        end
        // reset asserted after the clock edge of a cycle (so the pipeline holds data), released before the next edge
        for (k = 0; k < 4; k = k + 1) begin
            x = rnd(); drive(1, 8'd10 + x[7:0] % 100, 8'd20 + x[15:8] % 100, 8'd30 + x[23:16] % 100);
            x = rnd(); drive(1, 8'd10 + x[7:0] % 100, 8'd20 + x[15:8] % 100, 8'd30 + x[23:16] % 100);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            x = rnd(); drive(1, 8'd10 + x[7:0] % 100, 8'd20 + x[15:8] % 100, 8'd30 + x[23:16] % 100);
            x = rnd(); drive(1, 8'd10 + x[7:0] % 100, 8'd20 + x[15:8] % 100, 8'd30 + x[23:16] % 100);
            drive(1, 8'd1, 8'd2, 8'd3);
        end
        // random
        for (i = 0; i < 3000; i = i + 1) begin
            x = rnd();
            drive((x[31:27] != 5'd0), rnd(), rnd(), rnd());
        end
        for (i = 0; i < 2000; i = i + 1) begin
            x = rnd();
            drive(1, x[7:0], x[15:8], x[23:16]);
        end
        drive(1, 8'd1, 8'd2, 8'd3);
        drive(1, 8'd1, 8'd2, 8'd3);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
