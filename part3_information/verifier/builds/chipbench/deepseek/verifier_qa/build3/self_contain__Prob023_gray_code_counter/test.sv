`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [3:0] gray_out_ref, gray_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .gray_out(gray_out_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .gray_out(gray_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (gray_out_ref !== gray_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (100) @(negedge clk);
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (50) @(negedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
