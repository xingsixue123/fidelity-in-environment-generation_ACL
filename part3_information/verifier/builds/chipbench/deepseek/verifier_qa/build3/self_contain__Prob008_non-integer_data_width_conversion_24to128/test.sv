`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, valid_in;
    reg [23:0] data_in;
    wire valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref, data_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
        .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
        .valid_out(valid_out_dut), .data_out(data_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (valid_out_ref !== valid_out_dut) errors = errors + 1;
            if (data_out_ref !== data_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; valid_in = 1'b0; data_in = 24'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        for (i = 0; i < 1200; i = i + 1) begin
            @(negedge clk);
            valid_in = ($urandom % 4) != 0;
            data_in = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (40) begin
            @(negedge clk);
            valid_in = $urandom;
            data_in = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
