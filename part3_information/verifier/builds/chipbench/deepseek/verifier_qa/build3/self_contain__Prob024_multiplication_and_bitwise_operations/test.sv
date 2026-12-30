`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [7:0] A;
    wire [15:0] B_ref, B_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.A(A), .B(B_ref));
    TopModule d(.A(A), .B(B_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (B_ref !== B_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        A = 8'd0;
        for (i = 0; i < 256; i = i + 1) begin
            @(negedge clk) A = i[7:0];
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
