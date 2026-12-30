`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, valid_a, ready_b;
    reg [7:0] data_in;
    wire ready_a_ref, valid_b_ref, ready_a_dut, valid_b_dut;
    wire [9:0] data_out_ref, data_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a),
        .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a),
        .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (ready_a_ref !== ready_a_dut) errors = errors + 1;
            if (valid_b_ref !== valid_b_dut) errors = errors + 1;
            if (data_out_ref !== data_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; valid_a = 1'b0; ready_b = 1'b0; data_in = 8'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        for (i = 0; i < 1400; i = i + 1) begin
            @(negedge clk);
            valid_a = $urandom;
            ready_b = $urandom;
            data_in = $urandom;
        end
        @(negedge clk) begin valid_a = 1'b0; ready_b = 1'b1; end
        repeat (10) @(posedge clk);
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) begin rst_n = 1'b1; valid_a = 1'b0; ready_b = 1'b0; end
        repeat (20) @(posedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
