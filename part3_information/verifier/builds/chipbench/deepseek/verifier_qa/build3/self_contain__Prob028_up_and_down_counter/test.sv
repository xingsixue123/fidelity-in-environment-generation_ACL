`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, mode;
    wire [3:0] number_ref, number_dut;
    wire zero_ref, zero_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (number_ref !== number_dut) errors = errors + 1;
            if (zero_ref !== zero_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; mode = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (15) @(negedge clk) mode = 1'b1;
        repeat (15) @(negedge clk) mode = 1'b0;
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk) mode = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (40) @(negedge clk) mode = $urandom;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
