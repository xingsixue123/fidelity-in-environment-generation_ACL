`timescale 1ns/1ps

module tb;
    reg clk_in = 0;
    always #5 clk_in = ~clk_in;

    reg rst;
    wire clk_out7_ref, clk_out7_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
    TopModule d(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (clk_out7_ref !== clk_out7_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk_in) begin
        #1;
        check;
    end
    always @(negedge clk_in) begin
        #1;
        check;
    end

    initial begin
        rst = 1'b0;
        #1 check;
        @(negedge clk_in) rst = 1'b1;
        repeat (100) @(negedge clk_in);
        @(negedge clk_in) rst = 1'b0;
        #1 check;
        @(negedge clk_in) rst = 1'b1;
        repeat (50) @(negedge clk_in);
        @(negedge clk_in);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
