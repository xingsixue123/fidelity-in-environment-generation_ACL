`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (d_ref !== d_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; a = 8'd9; b = 8'd4; c = 8'd7;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        @(posedge clk); #1 check;
        @(posedge clk); #1 check;
        for (i = 0; i < 300; i = i + 1) begin
            @(negedge clk);
            a = $urandom;
            b = $urandom;
            c = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        @(posedge clk); #1 check;
        @(posedge clk); #1 check;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
