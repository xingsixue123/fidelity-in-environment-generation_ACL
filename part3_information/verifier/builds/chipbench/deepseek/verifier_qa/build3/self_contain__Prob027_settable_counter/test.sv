`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, set;
    reg [3:0] set_num;
    wire zero_ref, zero_dut;
    wire [3:0] number_ref, number_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (zero_ref !== zero_dut) errors = errors + 1;
            if (number_ref !== number_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (40) @(negedge clk);
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk);
            set = ($urandom % 4) == 0;
            set_num = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (40) begin
            @(negedge clk);
            set = $urandom;
            set_num = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
