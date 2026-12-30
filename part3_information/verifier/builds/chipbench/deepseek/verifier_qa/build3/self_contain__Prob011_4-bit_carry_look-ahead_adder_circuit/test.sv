`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [3:0] A_in, B_in;
    reg C_1;
    wire [3:0] S_ref, S_dut;
    wire CO_ref, CO_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule d(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (S_ref !== S_dut) errors = errors + 1;
            if (CO_ref !== CO_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        for (i = 0; i < 512; i = i + 1) begin
            @(negedge clk);
            {A_in, B_in, C_1} = i[8:0];
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
