`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [7:0] in_A, in_B;
    reg [1:0] in_operation;
    wire [7:0] out_c_ref, out_c_dut;
    integer errors = 0, samples = 0, i, j;
    reg [7:0] bvals [0:7];

    RefModule r(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule d(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (out_c_ref !== out_c_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        bvals[0] = 8'h00; bvals[1] = 8'h01; bvals[2] = 8'h02; bvals[3] = 8'h55;
        bvals[4] = 8'hAA; bvals[5] = 8'hFF; bvals[6] = 8'h7F; bvals[7] = 8'h80;
        in_A = 0; in_B = 0; in_operation = 0;
        for (i = 0; i < 256; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                @(negedge clk);
                in_A = i[7:0];
                in_B = bvals[j];
                in_operation = 0;
                @(negedge clk) in_operation = 1;
                @(negedge clk) in_operation = 2;
                @(negedge clk) in_operation = 3;
            end
        end
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk);
            in_A = $urandom;
            in_B = $urandom;
            in_operation = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
