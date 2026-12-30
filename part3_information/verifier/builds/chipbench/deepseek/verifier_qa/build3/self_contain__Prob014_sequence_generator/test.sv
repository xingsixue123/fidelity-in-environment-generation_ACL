`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    wire data_ref, data_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (data_ref !== data_dut) errors = errors + 1;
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
        for (i = 0; i < 100; i = i + 1) @(negedge clk);
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (30) @(negedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
