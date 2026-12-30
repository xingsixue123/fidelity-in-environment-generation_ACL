`timescale 1ns/1ps
// Testbench: combinational 8-bit ALU. The arithmetic operations are applied exhaustively (256 x 256 each), the logic ones with structured operands, followed by a random
// sequence with changing operation (to check settling after every kind of transition).
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg [7:0] in_A, in_B;
    reg [1:0] in_operation;
    wire [7:0] y_ref, y_dut;

    RefModule ref_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(y_ref));
    TopModule dut_i (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(y_dut));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if (y_ref !== y_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t op=%b A=%0d B=%0d ref=%0d dut=%0d", $time, in_operation, in_A, in_B, y_ref, y_dut);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic apply(input [1:0] op, input [7:0] a, input [7:0] b);
        begin
            @(posedge clk); #3;
            in_operation = op; in_A = a; in_B = b;
        end
    endtask

    integer i, a, b, op;
    reg [31:0] rs = 32'h923F82A4;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; in_A = 8'd0; in_B = 8'd0; in_operation = 2'd0;
        // arithmetic operations (add, A+~B): exhaustive over every A x every B
        for (op = 2; op < 4; op = op + 1)
            for (a = 0; a < 256; a = a + 1)
                for (b = 0; b < 256; b = b + 1)
                    apply(op[1:0], a[7:0], b[7:0]);
        // logic operations (bitwise, so per-bit coverage is what matters): every A against a set of structured B values
        for (op = 0; op < 2; op = op + 1)
            for (a = 0; a < 256; a = a + 1) begin
                for (b = 0; b < 8; b = b + 1) apply(op[1:0], a[7:0], 8'd1 << b);
                apply(op[1:0], a[7:0], 8'h00); apply(op[1:0], a[7:0], 8'hFF); apply(op[1:0], a[7:0], 8'h55);
                apply(op[1:0], a[7:0], 8'hAA); apply(op[1:0], a[7:0], 8'h0F); apply(op[1:0], a[7:0], 8'hF0);
                apply(op[1:0], a[7:0], 8'h33); apply(op[1:0], a[7:0], 8'hCC); apply(op[1:0], a[7:0], a[7:0]);
                apply(op[1:0], a[7:0], ~a[7:0]);
            end
        // fixed operands, cycling through all four operations (and back, in all orders)
        for (i = 0; i < 24; i = i + 1) begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            for (op = 0; op < 4; op = op + 1) apply(op[1:0], rs[7:0], rs[15:8]);
            for (op = 3; op >= 0; op = op - 1) apply(op[1:0], rs[7:0], rs[15:8]);
            apply(2'd2, rs[7:0], rs[15:8]); apply(2'd1, rs[7:0], rs[15:8]); apply(2'd3, rs[7:0], rs[15:8]); apply(2'd0, rs[7:0], rs[15:8]);
        end
        // random everything
        for (i = 0; i < 4000; i = i + 1) begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            apply(rs[17:16], rs[7:0], rs[15:8]);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
