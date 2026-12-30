`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst, data;
    wire flag_ref, flag_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule d(.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (flag_ref !== flag_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst = 1'b0; data = 1'b0;
        #1 check;
        @(negedge clk) rst = 1'b1;
        repeat (6) @(negedge clk) data = 1'b1;
        repeat (3) @(negedge clk) data = 1'b0;
        repeat (5) @(negedge clk) data = 1'b1;
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk) data = $urandom;
        end
        @(negedge clk) rst = 1'b0;
        #1 check;
        @(negedge clk) rst = 1'b1;
        repeat (30) @(negedge clk) data = $urandom;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
