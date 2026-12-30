`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, valid_a, data_a;
    wire ready_a_ref, valid_b_ref, ready_a_dut, valid_b_dut;
    wire [5:0] data_b_ref, data_b_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
        .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
        .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (ready_a_ref !== ready_a_dut) errors = errors + 1;
            if (valid_b_ref !== valid_b_dut) errors = errors + 1;
            if (data_b_ref !== data_b_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; valid_a = 1'b0; data_a = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        for (i = 0; i < 1200; i = i + 1) begin
            @(negedge clk);
            valid_a = $urandom;
            data_a = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (30) begin
            @(negedge clk);
            valid_a = $urandom;
            data_a = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
