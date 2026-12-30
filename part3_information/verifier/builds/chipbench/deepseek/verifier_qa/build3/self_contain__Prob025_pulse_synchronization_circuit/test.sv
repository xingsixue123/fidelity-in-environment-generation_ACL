`timescale 1ns/1ps

module tb;
    reg clk_fast = 0;
    reg clk_slow = 0;
    always #1 clk_fast = ~clk_fast;
    always #10 clk_slow = ~clk_slow;

    reg rst_n, data_in;
    wire data_out_ref, data_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule d(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (data_out_ref !== data_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk_slow) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; data_in = 1'b0;
        #1 check;
        @(negedge clk_fast) rst_n = 1'b1;
        repeat (4) begin
            @(negedge clk_fast) data_in = 1'b1;
            @(negedge clk_fast) data_in = 1'b0;
            repeat (80) @(negedge clk_fast);
        end
        repeat (100) @(negedge clk_fast);
        @(negedge clk_fast) rst_n = 1'b0;
        #1 check;
        @(negedge clk_fast) rst_n = 1'b1;
        repeat (5) begin
            @(negedge clk_fast) data_in = 1'b1;
            @(negedge clk_fast) data_in = 1'b0;
            repeat (60) @(negedge clk_fast);
        end
        repeat (100) @(negedge clk_fast);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
